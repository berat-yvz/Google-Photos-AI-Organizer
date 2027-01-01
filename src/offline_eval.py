"""Offline deterministic golden-set clustering benchmark and stability evaluation harness."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
from sklearn.metrics import (
    adjusted_mutual_info_score,
    adjusted_rand_score,
    completeness_score,
    fowlkes_mallows_score,
    homogeneity_score,
    v_measure_score,
)

from src.clustering import (
    _cluster_unmatched_vectors,
    build_multiview_similarity_matrix,
)
from src.embeddings import apply_abtt
from src.event_segmenter import segment_photo_moments, segment_trip_episodes

_ALGORITHMS = ("agglomerative", "hdbscan", "finch")


def compute_bcubed_f1(true_labels: list[int], pred_labels: list[int]) -> float:
    """Compute B-Cubed F1 (Amigó et al. 2009), sensitive to Rag-Bag outlier contamination."""
    n = len(true_labels)
    if n == 0:
        return 0.0
    # Each nonempty contingency cell contributes once per member. Avoid
    # intersecting the same two large sets for every photo in the cell.
    true_sizes = Counter(true_labels)
    pred_sizes = Counter(pred_labels)
    cells = Counter(zip(true_labels, pred_labels, strict=True))
    prec_sum = sum(count * count / pred_sizes[p] for (_, p), count in cells.items())
    rec_sum = sum(count * count / true_sizes[t] for (t, _), count in cells.items())

    precision = prec_sum / n
    recall = rec_sum / n
    if precision + recall <= 0.0:
        return 0.0
    return float(2.0 * precision * recall / (precision + recall))


def _l2_norm_rows(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    return (mat / norms).astype(np.float32)


def _sample_cluster_vecs(
    rng: np.random.Generator,
    center: np.ndarray,
    count: int,
    noise_std: float,
) -> np.ndarray:
    raw = center[None, :] + rng.normal(0.0, noise_std, size=(count, center.shape[0])).astype(np.float32)
    return _l2_norm_rows(raw)


def build_golden_profiles(seed: int = 42) -> dict[str, dict[str, Any]]:
    """Build 4 deterministic offline synthetic profiles for clustering quality evaluation."""
    rng = np.random.default_rng(seed)
    t0 = 1_747_200_000_000
    day_ms = 86_400_000
    profiles: dict[str, dict[str, Any]] = {}

    # 1. Balanced 4-archetype profile with ambiguous distant trip pair (Vienna vs Tokyo)
    rows1: list[dict[str, Any]] = []
    vecs1: list[np.ndarray] = []
    labels1: list[int] = []
    people1: dict[str, set[str]] = {}
    dim1 = 16
    trip_shared = _l2_norm_rows(rng.normal(0.0, 1.0, size=(1, dim1)).astype(np.float32))[0]
    for c_idx, (prefix, city, cc, lat, lon, offset_days) in enumerate(
        [
            ("VIE", "Vienna", "AT", 48.2082, 16.3738, 0),
            ("TYO", "Tokyo", "JP", 35.6762, 139.6503, 30),
        ]
    ):
        for i in range(8):
            mk = f"{prefix}_{i}"
            rows1.append(
                {
                    "media_key": mk,
                    "dedup_key": f"D_{mk}",
                    "taken_at_ms": t0 + offset_days * day_ms + i * 180_000,
                    "geo_lat": lat,
                    "geo_lon": lon,
                    "mobility_state": "international_trip",
                    "geo_city": city,
                    "geo_country_code": cc,
                    "primary_domain": "travel",
                }
            )
            labels1.append(c_idx)
        vecs1.append(_sample_cluster_vecs(rng, trip_shared, 8, 0.04))

    for c_idx, (prefix, domain, has_pet, offset_days) in enumerate(
        [
            ("PET", "pet_wildlife", True, 55),
            ("EVT", "celebration", False, 80),
            ("FOOD", "food_cafe", False, 110),
        ],
        start=2,
    ):
        center = np.zeros(dim1, dtype=np.float32)
        center[c_idx * 2] = 1.0
        for i in range(8):
            mk = f"{prefix}_{i}"
            rows1.append(
                {
                    "media_key": mk,
                    "dedup_key": f"D_{mk}",
                    "taken_at_ms": t0 + offset_days * day_ms + (i * 600_000 if domain == "celebration" else i * 3 * day_ms),
                    "geo_lat": 41.0082,
                    "geo_lon": 28.9784,
                    "mobility_state": "home_base",
                    "geo_city": "Istanbul",
                    "geo_country_code": "TR",
                    "primary_domain": domain,
                }
            )
            if has_pet:
                people1[mk] = {"C_PET_1"}
            labels1.append(c_idx)
        vecs1.append(_sample_cluster_vecs(rng, center, 8, 0.05))

    profiles["balanced_4_archetypes"] = {
        "rows": rows1,
        "vectors": np.vstack(vecs1),
        "true_labels": labels1,
        "people_sets": people1,
        "use_abtt": False,
    }

    # 2. Long-tail imbalanced distribution + ~15% scattered outlier/noise frames
    rows2: list[dict[str, Any]] = []
    vecs2: list[np.ndarray] = []
    labels2: list[int] = []
    dim2 = 24
    specs2 = [
        ("BIGTRIP", 32, "international_trip", "Rome", "IT", 41.9028, 12.4964, 0, "travel"),
        ("CAFE", 8, "home_base", "Istanbul", "TR", 41.01, 28.98, 40, "food_cafe"),
        ("HIKE", 7, "day_trip", "Bursa", "TR", 40.1885, 29.0610, 65, "nature"),
        ("BDAY", 6, "home_base", "Istanbul", "TR", 41.02, 28.99, 90, "celebration"),
    ]
    for c_idx, (pfx, cnt, mob, city, cc, lat, lon, off_d, dom) in enumerate(specs2):
        center = np.zeros(dim2, dtype=np.float32)
        center[c_idx * 4 : c_idx * 4 + 2] = 1.0
        center = _l2_norm_rows(center[None, :])[0]
        for i in range(cnt):
            mk = f"{pfx}_{i}"
            rows2.append(
                {
                    "media_key": mk,
                    "dedup_key": f"D_{mk}",
                    "taken_at_ms": t0 + off_d * day_ms + i * 300_000,
                    "geo_lat": lat,
                    "geo_lon": lon,
                    "mobility_state": mob,
                    "geo_city": city,
                    "geo_country_code": cc,
                    "primary_domain": dom,
                }
            )
            labels2.append(c_idx)
        vecs2.append(_sample_cluster_vecs(rng, center, cnt, 0.06))

    # 9 distinct outliers (unique label each)
    for o_idx in range(9):
        mk = f"OUT_{o_idx}"
        rows2.append(
            {
                "media_key": mk,
                "dedup_key": f"D_{mk}",
                "taken_at_ms": t0 + (140 + o_idx * 17) * day_ms,
                "geo_lat": 41.01,
                "geo_lon": 28.98,
                "mobility_state": "home_base",
                "geo_city": "Istanbul",
                "geo_country_code": "TR",
                "primary_domain": "other",
            }
        )
        labels2.append(100 + o_idx)
        ov = np.zeros(dim2, dtype=np.float32)
        ov[15 + (o_idx % (dim2 - 15))] = 1.0
        ov[o_idx % 15] = 0.25
        vecs2.append(_l2_norm_rows(ov[None, :]))

    profiles["long_tail_imbalanced_noise"] = {
        "rows": rows2,
        "vectors": np.vstack(vecs2),
        "true_labels": labels2,
        "people_sets": {},
        "use_abtt": False,
    }

    # 3. Anisotropic 768d embeddings (common-direction bias removed via ABTT) + trips
    dim3 = 768
    shared_bias = _l2_norm_rows(rng.normal(0.0, 1.0, size=(1, dim3)).astype(np.float32))[0]
    rows3: list[dict[str, Any]] = []
    vecs3: list[np.ndarray] = []
    labels3: list[int] = []
    for c_idx, (pfx, city, cc, lat, lon, mob, off_d) in enumerate(
        [
            ("PRG", "Prague", "CZ", 50.0755, 14.4378, "international_trip", 0),
            ("BUD", "Budapest", "HU", 47.4979, 19.0402, "international_trip", 20),
            ("CAT", "Istanbul", "TR", 41.0082, 28.9784, "home_base", 50),
            ("ART", "Istanbul", "TR", 41.0082, 28.9784, "home_base", 80),
        ]
    ):
        orth_dir = np.zeros(dim3, dtype=np.float32)
        orth_dir[c_idx * 40 : (c_idx + 1) * 40] = 1.0
        orth_dir = _l2_norm_rows(orth_dir[None, :])[0]
        # Strong anisotropy: 80% shared mean direction + 20% cluster signal
        aniso_center = _l2_norm_rows((2.5 * shared_bias + 0.65 * orth_dir)[None, :])[0]
        for i in range(10):
            mk = f"{pfx}_{i}"
            rows3.append(
                {
                    "media_key": mk,
                    "dedup_key": f"D_{mk}",
                    "taken_at_ms": t0 + off_d * day_ms + i * 240_000,
                    "geo_lat": lat,
                    "geo_lon": lon,
                    "mobility_state": mob,
                    "geo_city": city,
                    "geo_country_code": cc,
                    "primary_domain": "travel" if mob == "international_trip" else "other",
                }
            )
            labels3.append(c_idx)
        vecs3.append(_sample_cluster_vecs(rng, aniso_center, 10, 0.015))

    profiles["anisotropic_768d_trips"] = {
        "rows": rows3,
        "vectors": np.vstack(vecs3),
        "true_labels": labels3,
        "people_sets": {},
        "use_abtt": True,
    }

    # 4. Missing GPS (40% missing) + overlapping anonymous people clusters
    dim4 = 20
    rows4: list[dict[str, Any]] = []
    vecs4: list[np.ndarray] = []
    labels4: list[int] = []
    people4: dict[str, set[str]] = {}
    people_groups = [
        ("FAM", {"PERSON_01", "PERSON_02"}, 0),
        ("FRIENDS", {"PERSON_03", "PERSON_04"}, 25),
        ("WORK", {"PERSON_05"}, 55),
        ("SOLO_NATURE", set(), 90),
    ]
    for c_idx, (pfx, pset, off_d) in enumerate(people_groups):
        center = np.zeros(dim4, dtype=np.float32)
        center[c_idx * 4 : c_idx * 4 + 3] = 1.0
        center = _l2_norm_rows(center[None, :])[0]
        for i in range(12):
            mk = f"{pfx}_{i}"
            has_gps = (i % 5) not in {1, 3}  # 40% missing GPS
            rows4.append(
                {
                    "media_key": mk,
                    "dedup_key": f"D_{mk}",
                    "taken_at_ms": t0 + off_d * day_ms + i * 360_000,
                    "geo_lat": 41.0082 if has_gps else None,
                    "geo_lon": 28.9784 if has_gps else None,
                    "mobility_state": "home_base" if has_gps else "unknown",
                    "geo_city": "Istanbul" if has_gps else None,
                    "geo_country_code": "TR" if has_gps else None,
                    "primary_domain": "social_family" if pset else "nature",
                }
            )
            if pset:
                people4[mk] = set(pset)
            labels4.append(c_idx)
        vecs4.append(_sample_cluster_vecs(rng, center, 12, 0.07))

    profiles["missing_gps_multi_people"] = {
        "rows": rows4,
        "vectors": np.vstack(vecs4),
        "true_labels": labels4,
        "people_sets": people4,
        "use_abtt": False,
    }

    return profiles


def _cluster_profile(
    profile: dict[str, Any],
    algorithm: str,
) -> list[int]:
    rows = profile["rows"]
    raw_vecs = profile["vectors"]
    people_sets = profile["people_sets"]
    use_abtt = bool(profile.get("use_abtt", False))

    if use_abtt:
        vecs, _ = apply_abtt(raw_vecs, None, n_components=1)
        merge_sim = 0.25
    else:
        vecs = raw_vecs
        merge_sim = 0.72

    moment_by_media = segment_photo_moments(rows)
    trip_by_media, _ = segment_trip_episodes(rows)
    sim, cannot_link = build_multiview_similarity_matrix(
        vecs,
        rows,
        moment_id_by_media=moment_by_media,
        trip_id_by_media=trip_by_media,
        people_sets_by_media=people_sets,
        enable_cannot_link_trips=True,
    )

    labels = _cluster_unmatched_vectors(
        vecs,
        algorithm=algorithm,
        distance_threshold=round(1.0 - merge_sim, 4),
        hdbscan_min_cluster_size=5,
        hdbscan_min_samples=2,
        sim_matrix=sim,
        rows=rows,
        cannot_link=cannot_link,
    )
    return [int(x) for x in labels.tolist()]


def score_clustering_predictions(true_labels: list[int], pred_labels: list[int]) -> dict[str, float]:
    """Compute chance-adjusted clustering metrics, B-Cubed F1, and non-singleton coverage."""
    def same_pairs(labels):
        return sum(size * (size - 1) // 2 for size in Counter(labels).values())

    shared = same_pairs(zip(true_labels, pred_labels, strict=True))
    counts = Counter(pred_labels)
    non_singleton = sum(1 for lbl in pred_labels if counts[lbl] >= 2)
    coverage = non_singleton / len(pred_labels) if pred_labels else 0.0
    return {
        "false_merge_pairs": same_pairs(pred_labels) - shared,
        "false_split_pairs": same_pairs(true_labels) - shared,
        "ari": round(float(adjusted_rand_score(true_labels, pred_labels)), 4),
        "ami": round(float(adjusted_mutual_info_score(true_labels, pred_labels)), 4),
        "homogeneity": round(float(homogeneity_score(true_labels, pred_labels)), 4),
        "completeness": round(float(completeness_score(true_labels, pred_labels)), 4),
        "v_measure_05": round(float(v_measure_score(true_labels, pred_labels, beta=0.5)), 4),
        "fmi": round(float(fowlkes_mallows_score(true_labels, pred_labels)), 4),
        "bcubed_f1": round(float(compute_bcubed_f1(true_labels, pred_labels)), 4),
        "coverage": round(float(coverage), 4),
    }


def run_offline_golden_eval(seed: int = 42) -> dict[str, dict[str, dict[str, float]]]:
    """Run all 4 offline synthetic profiles across agglomerative, hdbscan, and finch."""
    profiles = build_golden_profiles(seed=seed)
    results: dict[str, dict[str, dict[str, float]]] = {}
    for prof_name, prof in profiles.items():
        results[prof_name] = {}
        for algo in _ALGORITHMS:
            preds = _cluster_profile(prof, algo)
            results[prof_name][algo] = score_clustering_predictions(prof["true_labels"], preds)
    return results


def evaluate_clustering_stability(
    *,
    profile_name: str = "balanced_4_archetypes",
    algorithm: str = "agglomerative",
    seed: int = 42,
) -> dict[str, float]:
    """Evaluate order-invariance ARI (shuffled input) and 90%->100% incremental stability ARI."""
    profiles = build_golden_profiles(seed=seed)
    prof = profiles[profile_name]
    base_preds = _cluster_profile(prof, algorithm)

    # 1. Order invariance via deterministic row permutation
    rng = np.random.default_rng(seed + 100)
    n = len(prof["rows"])
    perm = rng.permutation(n).tolist()
    inv_perm = [0] * n
    for new_i, old_i in enumerate(perm):
        inv_perm[old_i] = new_i

    shuffled_prof = {
        **prof,
        "rows": [prof["rows"][i] for i in perm],
        "vectors": prof["vectors"][perm],
        "true_labels": [prof["true_labels"][i] for i in perm],
    }
    shuf_preds_perm = _cluster_profile(shuffled_prof, algorithm)
    shuf_preds_aligned = [shuf_preds_perm[inv_perm[i]] for i in range(n)]
    order_ari = float(adjusted_rand_score(base_preds, shuf_preds_aligned))

    # 2. Incremental stability (first 90% vs full 100%, stratified by stepping)
    drop_indices = set(range(9, n, 10))
    keep_indices = [i for i in range(n) if i not in drop_indices]
    sub_prof = {
        **prof,
        "rows": [prof["rows"][i] for i in keep_indices],
        "vectors": prof["vectors"][keep_indices],
        "true_labels": [prof["true_labels"][i] for i in keep_indices],
    }
    sub_preds = _cluster_profile(sub_prof, algorithm)
    base_on_sub = [base_preds[i] for i in keep_indices]
    inc_ari = float(adjusted_rand_score(base_on_sub, sub_preds))

    return {
        "order_invariance_ari": round(order_ari, 4),
        "incremental_stability_ari": round(inc_ari, 4),
    }
