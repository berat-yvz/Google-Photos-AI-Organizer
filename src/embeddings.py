"""Vector utilities, ABTT/CSLS normalization, and pluggable embedding providers."""

from __future__ import annotations

import json
import urllib.request
import warnings
from typing import Any

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.utils.extmath import randomized_svd

from src.config import AppConfig


def normalize_vector(vec: np.ndarray) -> np.ndarray:
    """Return L2-normalized float32 vector."""
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm <= 1e-12:
        return arr
    return (arr / norm).astype(np.float32)


def pack_vector(vec: np.ndarray) -> bytes:
    """Serialize float32 vector to raw bytes for SQLite BLOB storage."""
    return np.asarray(vec, dtype=np.float32).tobytes()


def unpack_vector(blob: bytes) -> np.ndarray:
    """Deserialize float32 vector from SQLite BLOB."""
    return np.frombuffer(blob, dtype=np.float32).copy()


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return (matrix / np.maximum(norms, 1e-12)).astype(np.float32)


def apply_abtt(
    photo_matrix: np.ndarray,
    album_matrix: np.ndarray | None = None,
    *,
    n_components: int = 1,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Apply All-but-the-Top (mean-centering + top-PC removal) over stacked vectors."""
    p_mat = np.asarray(photo_matrix, dtype=np.float32)
    a_mat = np.asarray(album_matrix, dtype=np.float32) if album_matrix is not None else None

    if p_mat.ndim != 2 or p_mat.shape[0] == 0:
        return p_mat, a_mat

    has_albums = a_mat is not None and a_mat.ndim == 2 and a_mat.shape[0] > 0
    all_vecs = np.vstack([p_mat, a_mat]) if has_albums else p_mat

    mu = all_vecs.mean(axis=0, keepdims=True)
    p_centered = p_mat - mu
    a_centered = (a_mat - mu) if has_albums and a_mat is not None else a_mat

    min_dim = min(all_vecs.shape)
    if n_components > 0 and min_dim > 1:
        max_remove = min(int(n_components), min_dim - 1)
        if max_remove > 0:
            centered_all = all_vecs - mu
            if min_dim > 64 and max_remove < (min_dim // 4):
                _, _, vt = randomized_svd(
                    centered_all,
                    n_components=max_remove,
                    n_iter=3,
                    random_state=0,
                )
                u_top = vt.astype(np.float32, copy=False)
            else:
                _, _, vt = np.linalg.svd(centered_all, full_matrices=False)
                u_top = vt[:max_remove]
            p_centered = p_centered - (p_centered @ u_top.T) @ u_top
            if has_albums and a_centered is not None:
                a_centered = a_centered - (a_centered @ u_top.T) @ u_top

    p_out = _l2_normalize_rows(p_centered)
    a_out = _l2_normalize_rows(a_centered) if has_albums and a_centered is not None else a_centered
    return p_out, a_out


def compute_csls(
    sim_matrix: np.ndarray,
    *,
    k_albums: int = 5,
    k_photos: int = 10,
) -> np.ndarray:
    """Compute Cross-Domain Similarity Local Scaling: 2*cos(p, a) - r_A(p) - r_P(a)."""
    sims = np.asarray(sim_matrix, dtype=np.float32)
    if sims.ndim != 2 or sims.shape[0] == 0 or sims.shape[1] == 0:
        return sims
    ka = max(1, min(int(k_albums), sims.shape[1]))
    kp = max(1, min(int(k_photos), sims.shape[0]))
    r_a = np.sort(sims, axis=1)[:, -ka:].mean(axis=1, keepdims=True)
    r_p = np.sort(sims, axis=0)[-kp:, :].mean(axis=0, keepdims=True)
    return (2.0 * sims - r_a - r_p).astype(np.float32)


def resolve_effective_embedding_spec(
    config: AppConfig,
    *,
    embedding_provider: str | None = None,
) -> tuple[str, str, int | None]:
    """Return (provider, canonical_model_tag, expected_output_dim) for cache provenance."""
    provider = (embedding_provider or config.vision.embedding_provider or "gemini").strip().lower()
    if provider == "ollama":
        return "ollama", f"ollama:{config.vision.ollama_embedding_model}", None
    if provider == "local_tfidf":
        return "local_tfidf", "local_tfidf:v1", None
    if provider != "gemini":
        raise ValueError(
            f"Geçersiz embedding sağlayıcısı: '{provider}'. 'gemini', 'ollama' veya 'local_tfidf' kullanın."
        )
    return "gemini", config.vision.embedding_model, config.vision.embedding_output_dim


def embed_texts_ollama(
    texts: list[str],
    *,
    base_url: str = "http://127.0.0.1:11434",
    model: str = "bge-m3",
    batch_size: int = 32,
    timeout_sec: float = 60.0,
) -> list[np.ndarray]:
    """Compute L2-normalized embeddings via a local Ollama server (/api/embed)."""
    if not texts:
        return []
    endpoint = f"{base_url.rstrip('/')}/api/embed"
    vectors: list[np.ndarray] = []
    for idx in range(0, len(texts), max(1, int(batch_size))):
        chunk = texts[idx : idx + max(1, int(batch_size))]
        payload = json.dumps({"model": model, "input": chunk}).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw_embs: list[Any] = body.get("embeddings") or []
        if len(raw_embs) != len(chunk):
            raise RuntimeError(
                f"Ollama /api/embed returned {len(raw_embs)} embeddings for {len(chunk)} inputs."
            )
        for vec in raw_embs:
            vectors.append(normalize_vector(np.asarray(vec, dtype=np.float32)))
    return vectors


def fit_transform_local_tfidf(
    texts: list[str],
    *,
    max_dim: int = 256,
) -> list[np.ndarray]:
    """Compute zero-quota offline semantic embeddings using TF-IDF + TruncatedSVD."""
    if not texts:
        return []
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=4096,
        sublinear_tf=True,
        lowercase=True,
    )
    tfidf = vectorizer.fit_transform(texts)
    n_samples, n_features = tfidf.shape
    target_dim = min(int(max_dim), max(1, n_samples - 1), max(1, n_features - 1))
    if n_samples >= 4 and n_features >= 4 and target_dim >= 2:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            svd = TruncatedSVD(n_components=target_dim, random_state=42)
            dense = svd.fit_transform(tfidf).astype(np.float32)
    else:
        dense = tfidf.toarray().astype(np.float32)
    normed = _l2_normalize_rows(dense)
    return [normed[i] for i in range(len(texts))]
