"""Vector utilities, ABTT/CSLS normalization, and pluggable embedding providers."""

from __future__ import annotations

import json
import math
import urllib.request
import warnings
from typing import Any

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.utils.extmath import randomized_svd

from src.config import AppConfig

MRL_SUPPORTED_MODELS: frozenset[str] = frozenset(
    {
        "gemini-embedding-001",
        "models/gemini-embedding-001",
    }
)


def slice_mrl_vector(vec: np.ndarray, target_dim: int) -> np.ndarray | None:
    """
    Zero-API Matryoshka Representation Learning (MRL) down-projection:
    truncates an existing higher-dimensional MRL embedding to `target_dim` and re-normalizes.
    """
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    td = int(target_dim)
    if td < 128 or arr.shape[0] <= td:
        return None
    return normalize_vector(arr[:td])


def can_mrl_slice(
    vec: np.ndarray,
    *,
    stored_model: str | None,
    eff_provider: str,
    eff_model: str,
    expected_dim: int | None,
) -> bool:
    """Return True if a cached embedding can be down-projected locally via MRL at zero API cost."""
    if eff_provider != "gemini" or expected_dim is None or expected_dim < 128:
        return False
    if eff_model not in MRL_SUPPORTED_MODELS:
        return False
    if stored_model is not None and stored_model != eff_model:
        return False
    return int(vec.shape[0]) > int(expected_dim)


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


def unpack_vector_batch(blobs: list[bytes]) -> np.ndarray:
    """Zero-copy bulk float32 BLOB unpacking into a contiguous (N, D) float32 matrix."""
    if not blobs:
        return np.empty((0, 0), dtype=np.float32)
    first = np.frombuffer(blobs[0], dtype=np.float32)
    dim = int(first.shape[0])
    out = np.empty((len(blobs), dim), dtype=np.float32)
    out[0] = first
    for idx in range(1, len(blobs)):
        vec = np.frombuffer(blobs[idx], dtype=np.float32)
        if vec.shape[0] != dim:
            raise ValueError(f"Mixed embedding dimensions in batch: expected {dim}, got {vec.shape[0]}")
        out[idx] = vec
    return out


def two_stage_mrl_topk(
    query_matrix: np.ndarray,
    index_matrix: np.ndarray,
    *,
    coarse_dim: int = 128,
    candidate_k: int = 64,
    top_k: int = 30,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Two-stage Matryoshka (MRL) top-k cosine search:
    Stage 1 screens candidates using `coarse_dim` prefix; Stage 2 re-ranks exact `D`-dim cosine.
    Returns (indices, scores) each of shape (N, eff_top_k).
    """
    q = _l2_normalize_rows(np.asarray(query_matrix, dtype=np.float32))
    idx_m = _l2_normalize_rows(np.asarray(index_matrix, dtype=np.float32))
    n_q, dim = q.shape
    n_idx = idx_m.shape[0]
    eff_top_k = max(1, min(int(top_k), n_idx))
    if n_q == 0 or n_idx == 0:
        return np.empty((n_q, 0), dtype=np.int32), np.empty((n_q, 0), dtype=np.float32)

    if dim <= coarse_dim or n_idx <= max(candidate_k, eff_top_k):
        sims = q @ idx_m.T
        if eff_top_k >= n_idx:
            order = np.argsort(-sims, axis=1)
        else:
            part = np.argpartition(-sims, eff_top_k - 1, axis=1)[:, :eff_top_k]
            row_idx = np.arange(n_q)[:, None]
            part_scores = sims[row_idx, part]
            sub_order = np.argsort(-part_scores, axis=1)
            order = part[row_idx, sub_order]
        row_idx = np.arange(n_q)[:, None]
        return order.astype(np.int32), sims[row_idx, order].astype(np.float32)

    q_coarse = _l2_normalize_rows(q[:, :coarse_dim])
    i_coarse = _l2_normalize_rows(idx_m[:, :coarse_dim])
    eff_cand = max(eff_top_k, min(int(candidate_k), n_idx))

    out_idx = np.empty((n_q, eff_top_k), dtype=np.int32)
    out_scores = np.empty((n_q, eff_top_k), dtype=np.float32)
    chunk_sz = 1024
    for start in range(0, n_q, chunk_sz):
        end = min(n_q, start + chunk_sz)
        c_sims = q_coarse[start:end] @ i_coarse.T
        cands = np.argpartition(-c_sims, eff_cand - 1, axis=1)[:, :eff_cand]
        for local_i in range(end - start):
            cand_ids = cands[local_i]
            exact_scores = idx_m[cand_ids] @ q[start + local_i]
            if eff_top_k >= len(cand_ids):
                sub = np.argsort(-exact_scores)
            else:
                sub_p = np.argpartition(-exact_scores, eff_top_k - 1)[:eff_top_k]
                sub = sub_p[np.argsort(-exact_scores[sub_p])]
            out_idx[start + local_i] = cand_ids[sub]
            out_scores[start + local_i] = exact_scores[sub]
    return out_idx, out_scores


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return (matrix / np.maximum(norms, 1e-12)).astype(np.float32)


def apply_abtt(
    photo_matrix: np.ndarray,
    album_matrix: np.ndarray | None = None,
    *,
    n_components: int = 1,
    fit_sample_size: int = 25_000,
    chunk_size: int = 16_384,
) -> tuple[np.ndarray, np.ndarray | None]:
    """
    Apply All-but-the-Top (mean-centering + top-PC removal -> L2-normalize) over stacked vectors.
    Automatically switches to deterministic subsampled SVD + chunked streaming transform
    when total vectors exceed `fit_sample_size` to cap peak RAM on 50K-200K+ libraries.
    """
    p_mat = np.asarray(photo_matrix, dtype=np.float32)
    a_mat = np.asarray(album_matrix, dtype=np.float32) if album_matrix is not None else None

    if p_mat.ndim != 2 or p_mat.shape[0] == 0:
        return p_mat, a_mat

    has_albums = a_mat is not None and a_mat.ndim == 2 and a_mat.shape[0] > 0
    total_n = p_mat.shape[0] + (a_mat.shape[0] if has_albums and a_mat is not None else 0)
    eff_sample = max(64, int(fit_sample_size))

    # Build fit matrix (exact for small/medium N, deterministic stratified subsample for large N)
    if total_n <= eff_sample:
        fit_vecs = np.vstack([p_mat, a_mat]) if has_albums and a_mat is not None else p_mat
    else:
        rng = np.random.default_rng(0)
        p_quota = max(32, eff_sample - (a_mat.shape[0] if has_albums and a_mat is not None else 0))
        p_idx = np.sort(rng.choice(p_mat.shape[0], size=min(p_quota, p_mat.shape[0]), replace=False))
        fit_vecs = (
            np.vstack([p_mat[p_idx], a_mat])
            if has_albums and a_mat is not None
            else p_mat[p_idx]
        )

    mu = fit_vecs.mean(axis=0, keepdims=True).astype(np.float32)
    u_top: np.ndarray | None = None
    min_dim = min(fit_vecs.shape)
    if n_components > 0 and min_dim > 1:
        max_remove = min(int(n_components), min_dim - 1)
        if max_remove > 0:
            centered_fit = fit_vecs - mu
            if min_dim > 64 and max_remove < (min_dim // 4):
                _, _, vt = randomized_svd(
                    centered_fit,
                    n_components=max_remove,
                    n_iter=3,
                    random_state=0,
                )
                u_top = vt.astype(np.float32, copy=False)
            else:
                _, _, vt = np.linalg.svd(centered_fit, full_matrices=False)
                u_top = vt[:max_remove].astype(np.float32, copy=False)

    def _transform_chunked(mat: np.ndarray) -> np.ndarray:
        n_rows = mat.shape[0]
        if n_rows <= chunk_size:
            c = mat - mu
            if u_top is not None:
                c = c - (c @ u_top.T) @ u_top
            return _l2_normalize_rows(c)
        out = np.empty_like(mat, dtype=np.float32)
        for start in range(0, n_rows, chunk_size):
            end = min(n_rows, start + chunk_size)
            c = mat[start:end] - mu
            if u_top is not None:
                c = c - (c @ u_top.T) @ u_top
            out[start:end] = _l2_normalize_rows(c)
        return out

    p_out = _transform_chunked(p_mat)
    a_out = _transform_chunked(a_mat) if has_albums and a_mat is not None else a_mat
    return p_out, a_out


def resolve_adaptive_csls_k_photos(n_photos: int, base_k_photos: int = 10) -> int:
    """Scale-adaptive k_P = clip(floor(sqrt(N)), 10, 100) at scale while preserving small-N config."""
    n = max(1, int(n_photos))
    if n < 100:
        return max(1, min(int(base_k_photos), n))
    adaptive = max(10, min(100, int(math.isqrt(n))))
    return max(1, min(max(int(base_k_photos), adaptive), n))


def compute_csls(
    sim_matrix: np.ndarray,
    *,
    k_albums: int = 5,
    k_photos: int = 10,
    adaptive_k_photos: bool = True,
) -> np.ndarray:
    """Compute Cross-Domain Similarity Local Scaling in O(NM) via np.partition."""
    sims = np.asarray(sim_matrix, dtype=np.float32)
    if sims.ndim != 2 or sims.shape[0] == 0 or sims.shape[1] == 0:
        return sims
    n_photos, n_albums = sims.shape
    ka = max(1, min(int(k_albums), n_albums))
    kp = (
        resolve_adaptive_csls_k_photos(n_photos, k_photos)
        if adaptive_k_photos
        else max(1, min(int(k_photos), n_photos))
    )
    if ka >= n_albums:
        r_a = sims.mean(axis=1, keepdims=True)
    else:
        r_a = np.partition(sims, n_albums - ka, axis=1)[:, -ka:].mean(axis=1, keepdims=True)
    if kp >= n_photos:
        r_p = sims.mean(axis=0, keepdims=True)
    else:
        r_p = np.partition(sims, n_photos - kp, axis=0)[-kp:, :].mean(axis=0, keepdims=True)
    return (2.0 * sims - r_a - r_p).astype(np.float32)


def apply_damped_rocchio_feedback(
    album_centroids: dict[str, np.ndarray],
    *,
    positive_vecs_by_album: dict[str, list[np.ndarray]],
    negative_vecs_by_album: dict[str, list[np.ndarray]] | None = None,
    alpha: float = 1.0,
    beta: float = 0.35,
    gamma: float = 0.15,
    shrinkage_k: float = 3.0,
    min_retention_cos: float = 0.85,
) -> dict[str, np.ndarray]:
    """
    Apply Bayesian-damped Rocchio prototype refinement from user_feedback embeddings (zero LLM calls).
    Shrinks feedback weight by n/(n+k) and clamps drift so cos(new, orig) >= min_retention_cos.
    """
    neg_map = negative_vecs_by_album or {}
    updated: dict[str, np.ndarray] = {}
    for akey, orig in album_centroids.items():
        base = normalize_vector(orig)
        pos_list = [normalize_vector(v) for v in positive_vecs_by_album.get(akey, ()) if v.shape == base.shape]
        neg_list = [normalize_vector(v) for v in neg_map.get(akey, ()) if v.shape == base.shape]
        if not pos_list and not neg_list:
            updated[akey] = base
            continue

        vec = float(alpha) * base
        if pos_list:
            pos_mean = normalize_vector(np.mean(np.stack(pos_list), axis=0))
            beta_eff = float(beta) * (len(pos_list) / (len(pos_list) + max(0.5, float(shrinkage_k))))
            vec = vec + beta_eff * pos_mean
        if neg_list:
            neg_mean = normalize_vector(np.mean(np.stack(neg_list), axis=0))
            gamma_eff = float(gamma) * (len(neg_list) / (len(neg_list) + max(0.5, float(shrinkage_k))))
            vec = vec - gamma_eff * neg_mean

        cand = normalize_vector(vec)
        # Clamp drift against original prototype to prevent centroid hijacking
        if float(np.dot(cand, base)) < min_retention_cos:
            # Blend back toward base until within cosine cone
            for mix in (0.7, 0.5, 0.3, 0.15):
                blended = normalize_vector((1.0 - mix) * base + mix * cand)
                if float(np.dot(blended, base)) >= min_retention_cos:
                    cand = blended
                    break
            else:
                cand = base
        updated[akey] = cand
    return updated


def compute_tip_adapter_residual(
    photo_matrix: np.ndarray,
    *,
    support_vecs: np.ndarray,
    support_album_indices: list[int],
    n_albums: int,
    beta: float = 5.5,
    alpha: float = 0.18,
) -> np.ndarray:
    """
    Training-free Tip-Adapter affinity residual from user_feedback positive exemplars:
    A(q) = alpha * exp(-beta * (1 - q @ S^T)) @ Y_norm  (shape: N x M).
    """
    p_mat = _l2_normalize_rows(np.asarray(photo_matrix, dtype=np.float32))
    n_photos = p_mat.shape[0]
    if n_photos == 0 or n_albums <= 0 or support_vecs.size == 0 or not support_album_indices:
        return np.zeros((n_photos, max(0, n_albums)), dtype=np.float32)

    s_mat = _l2_normalize_rows(np.asarray(support_vecs, dtype=np.float32))
    if s_mat.ndim != 2 or s_mat.shape[1] != p_mat.shape[1]:
        return np.zeros((n_photos, n_albums), dtype=np.float32)

    # Build per-class normalized one-hot target matrix so each album's support stays bounded in [0, 1]
    y_mat = np.zeros((s_mat.shape[0], n_albums), dtype=np.float32)
    class_counts = np.zeros(n_albums, dtype=np.float32)
    for row_i, a_idx in enumerate(support_album_indices):
        if 0 <= a_idx < n_albums:
            y_mat[row_i, a_idx] = 1.0
            class_counts[a_idx] += 1.0
    valid_cols = class_counts > 0
    if not np.any(valid_cols):
        return np.zeros((n_photos, n_albums), dtype=np.float32)
    y_mat[:, valid_cols] /= class_counts[valid_cols]

    sims = np.clip(p_mat @ s_mat.T, -1.0, 1.0)
    affinity = np.exp(-float(beta) * (1.0 - sims)).astype(np.float32)
    return (float(alpha) * (affinity @ y_mat)).astype(np.float32)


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
        return "local_tfidf", "local_tfidf:v2", None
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
    unload_after: bool = True,
) -> list[np.ndarray]:
    """Compute L2-normalized embeddings via local Ollama (/api/embed), unloading VRAM on final batch."""
    if not texts:
        return []
    endpoint = f"{base_url.rstrip('/')}/api/embed"
    if not endpoint.startswith(("http://", "https://")):
        raise ValueError(f"Unsupported Ollama endpoint scheme: {endpoint!r}")
    vectors: list[np.ndarray] = []
    step = max(1, int(batch_size))
    for idx in range(0, len(texts), step):
        chunk = texts[idx : idx + step]
        is_last = (idx + step) >= len(texts)
        req_obj: dict[str, Any] = {"model": model, "input": chunk}
        if unload_after and is_last:
            req_obj["keep_alive"] = 0
        payload = json.dumps(req_obj).encode("utf-8")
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


def _tr_tfidf_preprocess(text: str) -> str:
    """Turkish-aware lowercase folding for local_tfidf:v2 (handles İ/I/ı consistently)."""
    return (text or "").replace("İ", "i").replace("I", "ı").casefold().replace("\u0307", "")


def fit_transform_local_tfidf(
    texts: list[str],
    *,
    max_dim: int = 256,
) -> list[np.ndarray]:
    """
    Compute zero-quota offline semantic embeddings (local_tfidf:v2):
    Turkish-folded Word (1-2 gram) + Character (char_wb 3-5 gram) FeatureUnion + TruncatedSVD.
    """
    if not texts:
        return []
    processed = [_tr_tfidf_preprocess(t) for t in texts]
    union = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    analyzer="word",
                    ngram_range=(1, 2),
                    max_features=3072,
                    sublinear_tf=True,
                    lowercase=False,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    max_features=3072,
                    sublinear_tf=True,
                    lowercase=False,
                ),
            ),
        ]
    )
    tfidf = union.fit_transform(processed)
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
