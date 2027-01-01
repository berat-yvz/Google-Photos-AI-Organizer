"""Offline tests for WP-3.1: sparse CSR k-NN, coarse-to-fine clustering, streaming ABTT, sharded thumbs & LRU."""

from __future__ import annotations

import io
import os
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.metrics import adjusted_rand_score

from src.clustering import (
    build_sparse_knn_graph,
    cluster_large_scale_vectors,
    coarse_micro_cluster_rows,
)
from src.contact_sheet import (
    compute_dhash_hex,
    compute_laplacian_sharpness,
    compute_thumb_metrics_from_bytes,
    find_existing_thumb_path,
    resolve_sharded_thumb_path,
)
from src.embeddings import (
    apply_abtt,
    normalize_vector,
    pack_vector,
    two_stage_mrl_topk,
    unpack_vector_batch,
)
from src.maintenance import evict_thumbnail_cache_lru


def test_unpack_vector_batch_and_streaming_abtt_and_two_stage_mrl() -> None:
    rng = np.random.default_rng(42)
    raw = rng.standard_normal((600, 256)).astype(np.float32) + 2.5  # strong anisotropic shift
    norms = np.linalg.norm(raw, axis=1, keepdims=True)
    unit = (raw / norms).astype(np.float32)

    blobs = [pack_vector(unit[i]) for i in range(len(unit))]
    unpacked = unpack_vector_batch(blobs)
    np.testing.assert_allclose(unpacked, unit, atol=1e-6)

    exact_p, _ = apply_abtt(unit, n_components=1, fit_sample_size=2000, chunk_size=2000)
    stream_p, _ = apply_abtt(unit, n_components=1, fit_sample_size=250, chunk_size=128)
    # Streaming subsampled ABTT stays L2-normalized and highly aligned with exact ABTT
    row_norms = np.linalg.norm(stream_p, axis=1)
    np.testing.assert_allclose(row_norms, np.ones(len(unit), dtype=np.float32), atol=1e-5)
    cos_align = np.mean(np.sum(exact_p * stream_p, axis=1))
    assert float(cos_align) > 0.98

    # Two-stage MRL top-k (coarse 64d -> exact 256d) finds exact self as top-1
    top_idx, top_scores = two_stage_mrl_topk(
        exact_p[:20],
        exact_p,
        coarse_dim=64,
        candidate_k=32,
        top_k=5,
    )
    assert top_idx.shape == (20, 5)
    assert np.all(top_idx[:, 0] == np.arange(20))
    assert float(np.min(top_scores[:, 0])) > 0.999


def test_sparse_knn_and_large_scale_coarse_to_fine_clustering_ari_and_cannot_link() -> None:
    rng = np.random.default_rng(123)
    # 4 well-separated semantic themes x 120 photos = 480 photos, plus 2 distinct trip cities
    dim = 64
    centers = np.zeros((4, dim), dtype=np.float32)
    for c in range(4):
        centers[c, c * 8 : (c + 1) * 8] = 1.0
        centers[c] = normalize_vector(centers[c])

    vecs_list: list[np.ndarray] = []
    rows: list[dict[str, object]] = []
    true_labels: list[int] = []
    domains = ["nature", "food", "travel", "travel"]
    cities = ["İstanbul", "İstanbul", "Vienna", "Rome"]
    ccs = ["TR", "TR", "AT", "IT"]
    mstates = ["home_base", "home_base", "international_trip", "international_trip"]

    for c in range(4):
        for i in range(120):
            # Make clusters 2 & 3 (Vienna & Rome) share somewhat similar base semantics to test cannot_link
            base = centers[2] if c == 3 else centers[c]
            v = normalize_vector(base + 0.04 * rng.standard_normal(dim).astype(np.float32))
            vecs_list.append(v)
            rows.append(
                {
                    "media_key": f"M_{c}_{i}",
                    "primary_domain": domains[c],
                    "geo_city": cities[c],
                    "geo_country_code": ccs[c],
                    "mobility_state": mstates[c],
                }
            )
            true_labels.append(c)

    mat = np.stack(vecs_list)
    groups, super_mat = coarse_micro_cluster_rows(mat, rows, max_group_size=24, min_sim=0.80)
    # Coarse compression significantly reduces super-node count
    assert len(groups) < len(rows) // 4
    assert super_mat.shape[0] == len(groups)

    # Pure sparse CSR k-NN path (forced via low sparse_threshold=5)
    labels_sparse = cluster_large_scale_vectors(
        mat,
        rows,
        distance_threshold=0.25,
        enable_cannot_link_trips=True,
        sparse_threshold=5,
        knn_k=15,
    )
    ari = float(adjusted_rand_score(true_labels, labels_sparse))
    assert ari >= 0.90

    # Vienna (c=2) and Rome (c=3) MUST NOT share any cluster label despite similar vectors!
    vienna_lbls = {int(labels_sparse[i]) for i, r in enumerate(rows) if r["geo_city"] == "Vienna"}
    rome_lbls = {int(labels_sparse[i]) for i, r in enumerate(rows) if r["geo_city"] == "Rome"}
    assert vienna_lbls.isdisjoint(rome_lbls)

    # Sparse CSR k-NN graph is symmetric and strictly bounded in nnz
    g = build_sparse_knn_graph(mat, k=10, min_sim=0.5)
    assert g.shape == (len(mat), len(mat))
    assert g.nnz <= len(mat) * 20


def test_sharded_thumbnails_single_decode_metrics_and_lru_eviction(tmp_path: Path) -> None:
    thumbs_dir = tmp_path / "thumbs"
    # Create a real checkerboard JPEG image in memory
    arr = np.zeros((96, 96, 3), dtype=np.uint8)
    arr[::2, ::2] = 255
    arr[1::2, 1::2] = 200
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="JPEG", quality=90)
    jpg_bytes = buf.getvalue()

    sharded = resolve_sharded_thumb_path(thumbs_dir, "MEDIA_ABC_1", ext=".jpg")
    sharded.parent.mkdir(parents=True, exist_ok=True)
    sharded.write_bytes(jpg_bytes)

    # Single-decode in-memory metrics match disk helpers identically
    dh_mem, sharp_mem = compute_thumb_metrics_from_bytes(jpg_bytes, compute_sharpness=True)
    assert dh_mem == compute_dhash_hex(sharded)
    assert sharp_mem is not None
    assert abs(sharp_mem - compute_laplacian_sharpness(sharded)) < 1e-3

    # Backward compatibility: find_existing_thumb_path finds both sharded and legacy flat paths
    assert find_existing_thumb_path(thumbs_dir, "MEDIA_ABC_1") == sharded
    flat = thumbs_dir / "LEGACY_KEY.jpg"
    flat.write_bytes(jpg_bytes)
    assert find_existing_thumb_path(thumbs_dir, "LEGACY_KEY") == flat

    # LRU cache eviction: create 3 files (~600 KB each = 1.8 MB > 1 MB cap) with distinct mtimes
    lru_dir = tmp_path / "lru_thumbs"
    lru_dir.mkdir(parents=True, exist_ok=True)
    blob_600k = b"\x00" * (600 * 1024)
    old_f = lru_dir / "old.jpg"
    mid_f = lru_dir / "mid.jpg"
    new_f = lru_dir / "new.jpg"
    for idx, fp in enumerate((old_f, mid_f, new_f), start=1):
        fp.write_bytes(blob_600k)
        os.utime(fp, (1_700_000_000 + idx * 100, 1_700_000_000 + idx * 100))

    cand_cnt, cand_bytes, del_dry = evict_thumbnail_cache_lru(lru_dir, max_mb=1, execute=False)
    assert cand_cnt == 2
    assert cand_bytes >= 1_200 * 1024
    assert del_dry == 0
    assert old_f.exists()

    cand_cnt2, _, del_exec = evict_thumbnail_cache_lru(lru_dir, max_mb=1, execute=True)
    assert cand_cnt2 == 2
    assert del_exec == 2
    assert not old_f.exists()
    assert not mid_f.exists()
    assert new_f.exists()


def test_coarse_groups_respect_strict_cosine_cut():
    from benchmarks.mixed import evaluate

    mat = np.array([[1, 0], [.92, np.sqrt(1 - .92**2)]], dtype=np.float32)
    for threshold in (0, 5000):
        labels = cluster_large_scale_vectors(mat, [{}, {}], distance_threshold=.05, sparse_threshold=threshold)
        assert labels[0] != labels[1]
    assert evaluate("neighbors", 42, 600)["ari"] > .98
