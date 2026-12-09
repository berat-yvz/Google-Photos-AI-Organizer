"""Multi-view graph construction, FINCH/HDBSCAN/Agglomerative clustering, cohesion guard, and session smoothing."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.cluster import HDBSCAN, AgglomerativeClustering

from src.embeddings import normalize_vector
from src.geo_intelligence import haversine_km
from src.metadata_utils import compute_people_jaccard
from src.models import PlanActionItem
from src.vision_analyzer import _row_get


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    radius = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def apply_session_smoothing(
    actions: list[PlanActionItem],
    photo_rows_by_key: dict[str, Any],
    *,
    max_gap_minutes: int = 45,
    max_distance_meters: float = 500.0,
    min_session_size: int = 3,
    majority_ratio: float = 0.70,
    rejected_album_by_media: dict[str, set[str]] | None = None,
) -> tuple[list[PlanActionItem], set[str]]:
    """
    Smooth `unassigned_review` strays into their shooting session's dominant thematic album
    when photos captured within the same temporal/spatial window overwhelmingly agree.
    """
    rejected_map = rejected_album_by_media or {}
    eligible_types = {"add_to_existing", "create_and_add", "unassigned_review"}
    timeline: list[tuple[int, str, float | None, float | None, int]] = []

    for idx, act in enumerate(actions):
        if act.action_type not in eligible_types:
            continue
        row = photo_rows_by_key.get(act.media_key)
        if row is None or row["taken_at_ms"] is None:
            continue
        ts = int(row["taken_at_ms"])
        lat = float(row["geo_lat"]) if row["geo_lat"] is not None else None
        lon = float(row["geo_lon"]) if row["geo_lon"] is not None else None
        timeline.append((ts, act.media_key, lat, lon, idx))

    if len(timeline) < min_session_size:
        return actions, set()

    timeline.sort(key=lambda item: (item[0], item[1]))
    max_gap_ms = max(1, int(max_gap_minutes)) * 60_000

    sessions: list[list[tuple[int, str, float | None, float | None, int]]] = [[timeline[0]]]
    for entry in timeline[1:]:
        prev = sessions[-1][-1]
        time_gap = entry[0] - prev[0]
        split = time_gap > max_gap_ms
        if (
            not split
            and prev[2] is not None
            and prev[3] is not None
            and entry[2] is not None
            and entry[3] is not None
        ) and haversine_meters(prev[2], prev[3], entry[2], entry[3]) > max_distance_meters:
            split = True
        if split:
            sessions.append([entry])
        else:
            sessions[-1].append(entry)

    updated = list(actions)
    smoothed_keys: set[str] = set()

    for session in sessions:
        if len(session) < min_session_size:
            continue

        target_counts: Counter[tuple[str, str | None, str]] = Counter()
        for _, _, _, _, act_idx in session:
            act = updated[act_idx]
            if act.action_type in {"add_to_existing", "create_and_add"} and act.target_album_title:
                target_counts[(act.action_type, act.target_album_key, act.target_album_title)] += 1

        if not target_counts:
            continue

        (dom_type, dom_key, dom_title), dom_count = target_counts.most_common(1)[0]
        if dom_count < 2 or (dom_count / len(session)) < majority_ratio:
            continue

        span_min = max(1, round((session[-1][0] - session[0][0]) / 60_000))
        for _, mkey, _, _, act_idx in session:
            act = updated[act_idx]
            if act.action_type != "unassigned_review":
                continue
            if dom_key is not None and dom_key in rejected_map.get(mkey, ()):
                continue
            updated[act_idx] = act.model_copy(
                update={
                    "action_type": dom_type,
                    "target_album_key": dom_key,
                    "target_album_title": dom_title,
                    "reason": (
                        f"Mikro-oturum tutarlılığı ({dom_count}/{len(session)} kare, "
                        f"{span_min} dk pencere)"
                    ),
                }
            )
            smoothed_keys.add(mkey)

    return updated, smoothed_keys


def finch_cluster(
    vectors: np.ndarray,
    *,
    sim_matrix: np.ndarray | None = None,
    min_cohesion: float = 0.25,
    max_levels: int = 8,
) -> np.ndarray:
    """
    Parameter-free FINCH (First Integer Neighbor Clustering Hierarchy) over unit vectors
    or a precomputed similarity matrix, respecting cannot-link entries (sim <= -0.99)
    and stopping before merging clusters below `min_cohesion`.
    """
    n = len(vectors)
    if n <= 1:
        return np.zeros(n, dtype=int)

    base_sim = (
        np.asarray(sim_matrix, dtype=np.float32)
        if sim_matrix is not None
        else np.clip(vectors @ vectors.T, -1.0, 1.0).astype(np.float32)
    )
    cannot_link = base_sim <= -0.99
    labels = np.arange(n, dtype=int)

    for _ in range(max_levels):
        unique_ids = np.unique(labels)
        k = len(unique_ids)
        if k <= 1:
            break

        if k == n:
            c_sim = base_sim.copy()
        else:
            centroids = np.stack(
                [normalize_vector(np.mean(vectors[labels == cid], axis=0)) for cid in unique_ids]
            )
            c_sim = np.clip(centroids @ centroids.T, -1.0, 1.0).astype(np.float32)
            if np.any(cannot_link):
                for a_idx, cid_a in enumerate(unique_ids):
                    mask_a = labels == cid_a
                    for b_idx in range(a_idx + 1, k):
                        mask_b = labels == unique_ids[b_idx]
                        if np.any(cannot_link[np.ix_(mask_a, mask_b)]):
                            c_sim[a_idx, b_idx] = -1.0
                            c_sim[b_idx, a_idx] = -1.0

        np.fill_diagonal(c_sim, -np.inf)
        nn = np.argmax(c_sim, axis=1)
        nn_sims = c_sim[np.arange(k), nn]

        rows_idx: list[int] = []
        cols_idx: list[int] = []
        for i in range(k):
            j = int(nn[i])
            if float(nn_sims[i]) >= min_cohesion:
                rows_idx.extend((i, j))
                cols_idx.extend((j, i))

        by_nn: dict[int, list[int]] = {}
        for i in range(k):
            if float(nn_sims[i]) >= min_cohesion:
                by_nn.setdefault(int(nn[i]), []).append(i)
        for group in by_nn.values():
            if len(group) < 2:
                continue
            anchor = group[0]
            for other in group[1:]:
                if float(c_sim[anchor, other]) >= min_cohesion:
                    rows_idx.extend((anchor, other))
                    cols_idx.extend((other, anchor))

        if not rows_idx:
            break

        adj = csr_matrix(
            (np.ones(len(rows_idx), dtype=np.int8), (rows_idx, cols_idx)),
            shape=(k, k),
        )
        n_comp, comp_labels = connected_components(adj, directed=False)
        if n_comp >= k:
            break

        remap = {int(cid): int(comp_labels[idx]) for idx, cid in enumerate(unique_ids)}
        labels = np.array([remap[int(lbl)] for lbl in labels], dtype=int)

    return labels


def build_multiview_similarity_matrix(
    vectors: np.ndarray,
    rows: list[Any],
    *,
    moment_id_by_media: dict[str, str],
    trip_id_by_media: dict[str, str],
    people_sets_by_media: dict[str, set[str]],
    moment_boost: float = 0.08,
    trip_boost: float = 0.12,
    people_boost: float = 0.10,
    enable_cannot_link_trips: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build a constrained multi-view similarity matrix combining ABTT/cosine semantic
    similarity with PhotoTOC moments, trip episodes, people co-occurrence Jaccard,
    and hard cannot-link separation across distinct away-from-home cities.
    """
    n = len(rows)
    sim = np.clip(vectors @ vectors.T, -1.0, 1.0).astype(np.float32)
    cannot_link = np.zeros((n, n), dtype=bool)
    if n <= 1:
        np.fill_diagonal(sim, 1.0)
        return sim, cannot_link

    mkeys = [str(_row_get(r, "media_key") or "") for r in rows]

    # 1. Vectorized block boosts for PhotoTOC moments & trip episodes
    if moment_boost > 0.0 and moment_id_by_media:
        moment_groups: dict[str, list[int]] = {}
        for idx, mk in enumerate(mkeys):
            mid = moment_id_by_media.get(mk, "")
            if mid:
                moment_groups.setdefault(mid, []).append(idx)
        for idxs in moment_groups.values():
            if len(idxs) >= 2:
                arr = np.asarray(idxs, dtype=np.intp)
                sim[np.ix_(arr, arr)] += moment_boost

    if trip_boost > 0.0 and trip_id_by_media:
        trip_groups: dict[str, list[int]] = {}
        for idx, mk in enumerate(mkeys):
            tid = trip_id_by_media.get(mk, "")
            if tid:
                trip_groups.setdefault(tid, []).append(idx)
        for idxs in trip_groups.values():
            if len(idxs) >= 2:
                arr = np.asarray(idxs, dtype=np.intp)
                sim[np.ix_(arr, arr)] += trip_boost

    # 2. Sparse inverted-index people co-occurrence Jaccard boosts
    if people_boost > 0.0 and people_sets_by_media:
        p_sets = [people_sets_by_media.get(mk, set()) for mk in mkeys]
        by_person: dict[str, list[int]] = {}
        for idx, pset in enumerate(p_sets):
            for cid in pset:
                by_person.setdefault(cid, []).append(idx)
        candidate_pairs: set[tuple[int, int]] = set()
        for idxs in by_person.values():
            if len(idxs) < 2:
                continue
            for a_pos in range(len(idxs)):
                ia = idxs[a_pos]
                for b_pos in range(a_pos + 1, len(idxs)):
                    ib = idxs[b_pos]
                    candidate_pairs.add((ia, ib) if ia < ib else (ib, ia))
        for ia, ib in candidate_pairs:
            boost_val = people_boost * compute_people_jaccard(p_sets[ia], p_sets[ib])
            if boost_val > 0.0:
                sim[ia, ib] += boost_val
                sim[ib, ia] += boost_val

    np.clip(sim, -1.0, 1.0, out=sim)

    # 3. Hard cannot-link separation across distinct away-from-home cities
    if enable_cannot_link_trips:
        trip_states = {"domestic_trip", "international_trip"}
        by_city: dict[str, list[tuple[int, str, float | None, float | None]]] = {}
        for idx, r in enumerate(rows):
            mstate = str(_row_get(r, "mobility_state") or "")
            city = str(_row_get(r, "geo_city") or "").strip().casefold()
            if mstate not in trip_states or not city:
                continue
            cc = str(_row_get(r, "geo_country_code") or "").strip().casefold()
            lat = _row_get(r, "geo_lat")
            lon = _row_get(r, "geo_lon")
            by_city.setdefault(city, []).append(
                (
                    idx,
                    cc,
                    float(lat) if lat is not None else None,
                    float(lon) if lon is not None else None,
                )
            )

        city_keys = list(by_city.keys())
        for c_i in range(len(city_keys)):
            grp_a = by_city[city_keys[c_i]]
            for c_j in range(c_i + 1, len(city_keys)):
                grp_b = by_city[city_keys[c_j]]
                for idx_a, cc_a, lat_a, lon_a in grp_a:
                    for idx_b, cc_b, lat_b, lon_b in grp_b:
                        diff_country = bool(cc_a and cc_b and cc_a != cc_b)
                        far_apart = False
                        if (
                            not diff_country
                            and lat_a is not None
                            and lon_a is not None
                            and lat_b is not None
                            and lon_b is not None
                        ):
                            far_apart = haversine_km(lat_a, lon_a, lat_b, lon_b) > 150.0
                        if diff_country or far_apart:
                            cannot_link[idx_a, idx_b] = True
                            cannot_link[idx_b, idx_a] = True
                            sim[idx_a, idx_b] = -1.0
                            sim[idx_b, idx_a] = -1.0

    np.fill_diagonal(sim, 1.0)
    np.fill_diagonal(cannot_link, False)
    return sim, cannot_link


def _split_clusters_on_cannot_link(
    labels: np.ndarray,
    rows: list[Any],
    cannot_link: np.ndarray | None,
) -> np.ndarray:
    """Ensure no cluster mixes items separated by a hard cannot-link constraint."""
    if cannot_link is None or not np.any(cannot_link):
        return labels
    out = np.asarray(labels, dtype=int).copy()
    next_lbl = int(np.max(out)) + 1 if len(out) else 0
    for lbl in np.unique(out):
        idxs = np.where(out == lbl)[0]
        if len(idxs) <= 1:
            continue
        sub_cl = cannot_link[np.ix_(idxs, idxs)]
        if not np.any(sub_cl):
            continue
        by_city: dict[str, list[int]] = {}
        for idx in idxs:
            city = str(_row_get(rows[int(idx)], "geo_city") or "").strip().casefold() or "_unknown"
            by_city.setdefault(city, []).append(int(idx))
        if len(by_city) > 1:
            for c_pos, group_idxs in enumerate(by_city.values()):
                if c_pos == 0:
                    continue
                for g_idx in group_idxs:
                    out[g_idx] = next_lbl
                next_lbl += 1
    return out


def _has_trip_cannot_link_conflict(
    rows_a: list[Any],
    rows_b: list[Any],
    *,
    enabled: bool = True,
) -> bool:
    """Return True if two groups contain away-from-home trip photos from distant cities."""
    if not enabled or not rows_a or not rows_b:
        return False

    trip_states = {"domestic_trip", "international_trip"}

    def _extract_trip_pts(rows: list[Any]) -> list[tuple[str, str, float | None, float | None]]:
        pts: list[tuple[str, str, float | None, float | None]] = []
        for r in rows:
            mstate = str(_row_get(r, "mobility_state") or "")
            city = str(_row_get(r, "geo_city") or "").strip().casefold()
            if mstate not in trip_states or not city:
                continue
            cc = str(_row_get(r, "geo_country_code") or "").strip().casefold()
            lat = _row_get(r, "geo_lat")
            lon = _row_get(r, "geo_lon")
            pts.append(
                (
                    city,
                    cc,
                    float(lat) if lat is not None else None,
                    float(lon) if lon is not None else None,
                )
            )
        return pts

    pts_a = _extract_trip_pts(rows_a)
    if not pts_a:
        return False
    pts_b = _extract_trip_pts(rows_b)
    if not pts_b:
        return False

    for c_a, cc_a, lat_a, lon_a in pts_a:
        for c_b, cc_b, lat_b, lon_b in pts_b:
            if c_a == c_b:
                continue
            if cc_a and cc_b and cc_a != cc_b:
                return True
            if (
                lat_a is not None
                and lon_a is not None
                and lat_b is not None
                and lon_b is not None
                and haversine_km(lat_a, lon_a, lat_b, lon_b) > 150.0
            ):
                return True
    return False


def _cluster_unmatched_vectors(
    unmatched_mat: np.ndarray,
    *,
    algorithm: str = "agglomerative",
    distance_threshold: float = 0.14,
    hdbscan_min_cluster_size: int = 5,
    hdbscan_min_samples: int = 3,
    sim_matrix: np.ndarray | None = None,
    rows: list[Any] | None = None,
    cannot_link: np.ndarray | None = None,
) -> np.ndarray:
    """Cluster unmatched photo embeddings using AgglomerativeClustering, HDBSCAN, or FINCH."""
    n_samples = len(unmatched_mat)
    if n_samples <= 1:
        return np.zeros(n_samples, dtype=int)

    algo = (algorithm or "agglomerative").strip().lower()
    if algo == "finch":
        min_coh = max(0.15, 1.0 - float(distance_threshold))
        labels = finch_cluster(unmatched_mat, sim_matrix=sim_matrix, min_cohesion=min_coh)
        return _split_clusters_on_cannot_link(labels, rows or [], cannot_link)

    if algo == "hdbscan" and n_samples >= max(hdbscan_min_cluster_size, 4):
        eff_min_samples = max(1, min(hdbscan_min_samples, hdbscan_min_cluster_size))
        if sim_matrix is not None:
            dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float64), 0.0, 2.0)
            np.fill_diagonal(dist, 0.0)
            clusterer = HDBSCAN(
                min_cluster_size=hdbscan_min_cluster_size,
                min_samples=eff_min_samples,
                metric="precomputed",
                allow_single_cluster=True,
                copy=True,
            )
            raw_labels = clusterer.fit_predict(dist)
        else:
            clusterer = HDBSCAN(
                min_cluster_size=hdbscan_min_cluster_size,
                min_samples=eff_min_samples,
                metric="euclidean",
                allow_single_cluster=True,
                copy=True,
            )
            raw_labels = clusterer.fit_predict(unmatched_mat)
        # Convert HDBSCAN noise (-1) into isolated singleton labels so noise is never merged together
        next_label = int(np.max(raw_labels)) + 1 if np.any(raw_labels >= 0) else 0
        out = raw_labels.copy()
        for idx, lbl in enumerate(raw_labels):
            if int(lbl) < 0:
                out[idx] = next_label
                next_label += 1
        return _split_clusters_on_cannot_link(out, rows or [], cannot_link)

    if sim_matrix is not None:
        dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float64), 0.0, 2.0)
        np.fill_diagonal(dist, 0.0)
        clustering = AgglomerativeClustering(
            n_clusters=None,
            metric="precomputed",
            linkage="average",
            distance_threshold=max(0.01, float(distance_threshold)),
        )
        labels = clustering.fit_predict(dist)
        return _split_clusters_on_cannot_link(labels, rows or [], cannot_link)

    clustering = AgglomerativeClustering(
        n_clusters=None,
        metric="cosine",
        linkage="average",
        distance_threshold=max(0.01, float(distance_threshold)),
    )
    return clustering.fit_predict(unmatched_mat)


def apply_cohesion_guard(
    members: list[Any],
    vectors_by_key: dict[str, np.ndarray],
    *,
    min_album_size: int,
    min_cohesion: float,
    min_member_sim: float,
) -> tuple[list[Any], list[Any], float]:
    """
    Prune low-similarity outlier members from a candidate umbrella cluster and verify
    that the remaining cluster satisfies `min_cohesion` and `min_album_size`.

    Returns:
        (kept_members, rejected_members, cohesion_score)
        If the cluster fails cohesion or size after pruning, kept_members is [].
    """
    if not members:
        return [], [], 0.0

    mat = np.stack([vectors_by_key[r["media_key"]] for r in members])
    centroid = normalize_vector(np.mean(mat, axis=0))
    sims = mat @ centroid

    kept: list[Any] = []
    outliers: list[Any] = []
    for row, sim in zip(members, sims, strict=True):
        if float(sim) >= min_member_sim:
            kept.append(row)
        else:
            outliers.append(row)

    if len(kept) < min_album_size:
        return [], list(members), float(np.mean(sims))

    kept_mat = np.stack([vectors_by_key[r["media_key"]] for r in kept])
    kept_centroid = normalize_vector(np.mean(kept_mat, axis=0))
    kept_sims = kept_mat @ kept_centroid
    cohesion = float(np.mean(kept_sims))

    if cohesion < min_cohesion:
        return [], list(members), cohesion

    return kept, outliers, cohesion
