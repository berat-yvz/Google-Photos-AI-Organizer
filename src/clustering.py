"""Multi-view graph construction, FINCH/HDBSCAN/Agglomerative clustering, cohesion guard, and session smoothing."""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import UTC, datetime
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


def match_videos_by_session(
    video_rows: list[Any],
    anchor_points: list[dict[str, Any]],
    *,
    max_gap_minutes: int = 45,
    max_distance_meters: float = 500.0,
    min_anchor_support: int = 2,
    majority_ratio: float = 0.70,
    already_planned_keys: set[str] | None = None,
) -> list[PlanActionItem]:
    """
    Zero-cost temporal/spatial matcher for `skipped_video` items.
    Assigns a video to an album when nearby anchor photos within ±`max_gap_minutes`
    (and `max_distance_meters` when GPS is available on both) overwhelmingly belong
    to the same target album.
    """
    if not video_rows or not anchor_points:
        return []

    sorted_anchors = sorted(
        (
            a
            for a in anchor_points
            if a.get("taken_at_ms") is not None and a.get("target_album_title")
        ),
        key=lambda a: int(a["taken_at_ms"]),
    )
    if not sorted_anchors:
        return []

    anchor_ts = [int(a["taken_at_ms"]) for a in sorted_anchors]
    max_gap_ms = max(1, int(max_gap_minutes)) * 60_000
    skip_keys = already_planned_keys or set()
    matched: list[PlanActionItem] = []

    for v in video_rows:
        mk = str(v["media_key"])
        if mk in skip_keys or v["taken_at_ms"] is None:
            continue
        v_ts = int(v["taken_at_ms"])
        v_lat = float(v["geo_lat"]) if v["geo_lat"] is not None else None
        v_lon = float(v["geo_lon"]) if v["geo_lon"] is not None else None

        lo = bisect_left(anchor_ts, v_ts - max_gap_ms)
        hi = bisect_right(anchor_ts, v_ts + max_gap_ms)
        if hi - lo < min_anchor_support:
            continue

        votes: Counter[tuple[str, str | None, str]] = Counter()
        total_votes = 0
        for idx in range(lo, hi):
            anc = sorted_anchors[idx]
            a_lat = anc.get("geo_lat")
            a_lon = anc.get("geo_lon")
            if (
                v_lat is not None
                and v_lon is not None
                and a_lat is not None
                and a_lon is not None
                and haversine_meters(v_lat, v_lon, float(a_lat), float(a_lon)) > max_distance_meters
            ):
                continue
            votes[(str(anc["action_type"]), anc.get("target_album_key"), str(anc["target_album_title"]))] += 1
            total_votes += 1

        if total_votes < min_anchor_support or not votes:
            continue

        (dom_type, dom_key, dom_title), dom_count = votes.most_common(1)[0]
        dom_ratio = dom_count / total_votes
        if dom_count < min_anchor_support or dom_ratio < majority_ratio:
            continue

        matched.append(
            PlanActionItem(
                media_key=mk,
                dedup_key=str(v["dedup_key"]),
                file_name=dict(v).get("file_name"),
                action_type=dom_type,  # type: ignore[arg-type]
                target_album_title=dom_title,
                target_album_key=dom_key,
                similarity_score=round(min(0.95, dom_ratio), 4),
                reason=(
                    f"Video zaman-konum eşleşmesi ({dom_count}/{total_votes} yakın fotoğraf "
                    f"±{max_gap_minutes} dk)"
                ),
            )
        )
    return matched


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
    recurring_event_boost: float = 0.06,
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

    # 2b. Recurring annual celebration boost across distinct years (<= 7 circular days + shared person/activity, GO-032)
    if recurring_event_boost > 0.0:
        celeb_entries: list[tuple[int, int, int, set[str], str]] = []
        for idx, r in enumerate(rows):
            dom = str(_row_get(r, "primary_domain") or "").strip().lower()
            sctx = str(_row_get(r, "social_context") or "").strip().lower()
            ts = _row_get(r, "taken_at_ms")
            if ts is None or (dom != "celebration" and sctx != "ceremony_crowd"):
                continue
            dt = datetime.fromtimestamp(int(ts) / 1000.0, tz=UTC)
            doy = dt.timetuple().tm_yday
            pset = people_sets_by_media.get(mkeys[idx], set()) if people_sets_by_media else set()
            act = str(_row_get(r, "activity_label") or "").strip().casefold()
            celeb_entries.append((idx, dt.year, doy, pset, act))

        for a_i in range(len(celeb_entries)):
            ia, ya, doya, pa, acta = celeb_entries[a_i]
            for b_i in range(a_i + 1, len(celeb_entries)):
                ib, yb, doyb, pb, actb = celeb_entries[b_i]
                if ya == yb:
                    continue
                raw_diff = abs(doya - doyb)
                circ_diff = min(raw_diff, 365 - raw_diff)
                if circ_diff > 7:
                    continue
                if (pa and pb and (pa & pb)) or (acta and acta == actb):
                    sim[ia, ib] += recurring_event_boost
                    sim[ib, ia] += recurring_event_boost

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
            dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float32), 0.0, 2.0)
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
        dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float32), 0.0, 2.0)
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


def build_sparse_knn_graph(
    vectors: np.ndarray,
    *,
    k: int = 30,
    min_sim: float = 0.25,
    chunk_size: int = 2048,
) -> csr_matrix:
    """
    Build an O(N*k)-memory sparse CSR k-NN cosine similarity graph without allocating an N*N dense matrix.
    Uses optional USearch HNSW when installed; otherwise falls back seamlessly to chunked exact NumPy k-NN.
    """
    mat = np.asarray(vectors, dtype=np.float32)
    n = mat.shape[0]
    if n <= 1:
        return csr_matrix((n, n), dtype=np.float32)

    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    mat = (mat / np.maximum(norms, 1e-12)).astype(np.float32)
    eff_k = max(1, min(int(k), n - 1))

    row_parts: list[np.ndarray] = []
    col_parts: list[np.ndarray] = []
    val_parts: list[np.ndarray] = []

    usearch_used = False
    if n >= 2000:
        try:
            from usearch.index import Index  # type: ignore[import-not-found]

            index = Index(ndim=int(mat.shape[1]), metric="cos", dtype="i8")
            keys = np.arange(n, dtype=np.uint64)
            index.add(keys, mat)
            # Retrieve extra candidates, then apply the threshold to full precision cosines.
            width = min(n, 2 * eff_k + 1)
            step = max(1, (16 << 20) // (4 * width * mat.shape[1]))
            for start in range(0, n, step):
                query = mat[start:start + step]
                candidates = np.asarray(index.search(query, width).keys, dtype=np.int32).reshape(len(query), width)
                src = np.arange(start, start + len(query), dtype=np.int32)[:, None]
                valid = (candidates >= 0) & (candidates < n) & (candidates != src)
                scores = np.einsum("ij,ikj->ik", query, mat[np.where(valid, candidates, 0)])
                scores[~valid] = -np.inf
                top = np.argpartition(scores, -eff_k, axis=1)[:, -eff_k:]
                vals = np.take_along_axis(scores, top, axis=1)
                mask = vals >= min_sim
                row_parts.append(np.broadcast_to(src, vals.shape)[mask])
                col_parts.append(np.take_along_axis(candidates, top, axis=1)[mask])
                val_parts.append(vals[mask].clip(-1, 1))
            usearch_used = True
        except Exception:
            row_parts.clear()
            col_parts.clear()
            val_parts.clear()
            usearch_used = False

    if not usearch_used:
        c_sz = max(1, min(int(chunk_size), (64 << 20) // (n * 12)))
        for start in range(0, n, c_sz):
            end = min(n, start + c_sz)
            block = mat[start:end] @ mat.T
            # Mask self-similarity
            local_n = end - start
            block[np.arange(local_n), np.arange(start, end)] = -2.0
            if eff_k < n:
                top_cols = np.argpartition(block, -eff_k, axis=1)[:, -eff_k:].copy()
                r_idx = np.arange(local_n)[:, None]
                top_vals = block[r_idx, top_cols]
            else:
                top_cols = np.broadcast_to(np.arange(n, dtype=np.int32), (local_n, n))
                top_vals = block
            src = np.repeat(np.arange(start, end, dtype=np.int32), top_cols.shape[1])
            dst = top_cols.reshape(-1).astype(np.int32, copy=False)
            vals = top_vals.reshape(-1).astype(np.float32, copy=False)
            mask = vals >= float(min_sim)
            if np.any(mask):
                row_parts.append(src[mask])
                col_parts.append(dst[mask])
                val_parts.append(vals[mask])
            del block

    if not row_parts:
        return csr_matrix((n, n), dtype=np.float32)

    all_r = np.concatenate(row_parts)
    all_c = np.concatenate(col_parts)
    all_v = np.concatenate(val_parts)
    graph = csr_matrix((all_v, (all_r, all_c)), shape=(n, n), dtype=np.float32)
    return graph.maximum(graph.T).tocsr()


def coarse_micro_cluster_rows(
    vectors: np.ndarray,
    rows: list[Any],
    *,
    moment_id_by_media: dict[str, str] | None = None,
    trip_id_by_media: dict[str, str] | None = None,
    max_group_size: int = 32,
    min_sim: float = 0.88,
) -> tuple[list[list[int]], np.ndarray]:
    """
    Zero-dependency coarse-to-fine micro-clustering for 50K-200K+ scale:
    Buckets photos by (moment_id / trip_id / geo_city / domain) and merges tightly aligned
    vectors (`cos >= min_sim`) into compact micro-supernodes to cut downstream O(N^2) cost by 10x+.
    """
    n = len(rows)
    if n == 0:
        return [], np.empty((0, 0), dtype=np.float32)

    m_map = moment_id_by_media or {}
    t_map = trip_id_by_media or {}
    buckets: dict[tuple[str, str, str], list[int]] = {}
    for idx, r in enumerate(rows):
        mk = str(_row_get(r, "media_key") or "")
        mid = m_map.get(mk, "")
        tid = t_map.get(mk, "")
        city = str(_row_get(r, "geo_city") or "").strip().casefold()
        dom = str(_row_get(r, "primary_domain") or "other").strip().casefold()
        bkey = (mid or tid or city or "_global", city, dom)
        buckets.setdefault(bkey, []).append(idx)

    groups: list[list[int]] = []
    centroids: list[np.ndarray] = []
    for idxs in buckets.values():
        # A small coherent bucket only ever has one active anchor. Check it
        # in bulk and retain the sequential path for borderline similarities.
        if 1 < len(idxs) <= min(32, max_group_size):
            block = np.asarray(vectors[idxs], dtype=np.float32)
            norms = np.linalg.norm(block, axis=1)
            if np.all(norms > 1e-12):
                unit = block / norms[:, None]
                scores = np.einsum("ij,j->i", unit[1:], unit[0])
                if np.all(scores > min_sim + 1e-5):
                    groups.append(idxs)
                    continue
        # Bound coarse matching cost even when all metadata falls in one bucket.
        # Older groups still participate in the global graph via their centroids.
        capacity = min(256, len(idxs))
        anchors = np.empty((capacity, vectors.shape[1]), dtype=np.float32)
        active: list[int] = []
        cursor = 0
        for idx in idxs:
            v = normalize_vector(vectors[idx])
            if active:
                scores = np.einsum("ij,j->i", anchors[:len(active)], v)
                pos = int(scores.argmax())
                if scores[pos] >= min_sim:
                    group = groups[active[pos]]
                    group.append(idx)
                    if len(group) >= max_group_size:
                        anchors[pos] = anchors[len(active)-1]
                        active[pos] = active[-1]
                        active.pop()
                    continue
            groups.append([idx])
            if max_group_size <= 1:
                continue
            if len(active) < capacity:
                anchors[len(active)] = v
                active.append(len(groups)-1)
            else:
                anchors[cursor] = v
                active[cursor] = len(groups)-1
                cursor = (cursor + 1) % capacity
    for group in groups:
        centroids.append(normalize_vector(np.mean(vectors[group], axis=0)))
    return groups, np.stack(centroids)


def _average_link_edges(mat: np.ndarray, graph: csr_matrix, threshold: float) -> np.ndarray:
    """Merge strongest edges only while mean cross-group cosine meets the threshold."""
    edges = graph.tocoo()
    upper = np.flatnonzero(edges.row < edges.col)
    ordered = upper[np.argsort(-edges.data[upper], kind="stable")]
    parents = np.arange(len(mat))
    sizes = np.ones(len(mat), dtype=np.int64)
    centers = mat.copy()

    def root(i: int) -> int:
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for edge in ordered:
        a, b = root(edges.row[edge]), root(edges.col[edge])
        if a == b or np.dot(centers[a], centers[b]) < threshold:
            continue
        if sizes[a] < sizes[b]:
            a, b = b, a
        parents[b] = a
        sizes[a] += sizes[b]
        # Do not normalize: dot(mean(A), mean(B)) equals mean pairwise cosine.
        centers[a] += (centers[b] - centers[a]) * (sizes[b] / sizes[a])
    return np.unique([root(i) for i in range(len(mat))], return_inverse=True)[1]


def cluster_large_scale_vectors(
    vectors: np.ndarray,
    rows: list[Any],
    *,
    algorithm: str = "agglomerative",
    distance_threshold: float = 0.14,
    hdbscan_min_cluster_size: int = 5,
    hdbscan_min_samples: int = 3,
    moment_id_by_media: dict[str, str] | None = None,
    trip_id_by_media: dict[str, str] | None = None,
    people_sets_by_media: dict[str, set[str]] | None = None,
    moment_boost: float = 0.08,
    trip_boost: float = 0.12,
    people_boost: float = 0.10,
    enable_cannot_link_trips: bool = True,
    sparse_threshold: int = 5000,
    knn_k: int = 30,
) -> np.ndarray:
    """
    Memory-safe clustering pipeline for 50K-200K+ libraries:
    1. Compresses N photos via `coarse_micro_cluster_rows` into M super-nodes.
    2. If M <= `sparse_threshold`, runs full multi-view clustering on the M super-nodes.
    3. If M > `sparse_threshold`, clusters via O(M*k) sparse CSR k-NN edges and mean cosine linkage
       with O(1) trip city cannot-link separation (zero N*N dense allocations!).
    """
    n = len(rows)
    if n <= 1:
        return np.zeros(n, dtype=int)

    groups, super_mat = coarse_micro_cluster_rows(
        vectors,
        rows,
        moment_id_by_media=moment_id_by_media,
        trip_id_by_media=trip_id_by_media,
        # Coarse merges cannot be undone by the final linkage. Respect stricter cuts.
        min_sim=max(0.88, 1.0 - float(distance_threshold)),
    )
    m = len(groups)
    rep_rows = [rows[g[0]] for g in groups]

    if m <= sparse_threshold:
        sim_mat, cannot_link = build_multiview_similarity_matrix(
            super_mat,
            rep_rows,
            moment_id_by_media=moment_id_by_media or {},
            trip_id_by_media=trip_id_by_media or {},
            people_sets_by_media=people_sets_by_media or {},
            moment_boost=moment_boost,
            trip_boost=trip_boost,
            people_boost=people_boost,
            enable_cannot_link_trips=enable_cannot_link_trips,
        )
        super_labels = _cluster_unmatched_vectors(
            super_mat,
            algorithm=algorithm,
            distance_threshold=distance_threshold,
            hdbscan_min_cluster_size=hdbscan_min_cluster_size,
            hdbscan_min_samples=hdbscan_min_samples,
            sim_matrix=sim_mat,
            rows=rep_rows,
            cannot_link=cannot_link,
        )
    else:
        min_sim = max(0.20, 1.0 - float(distance_threshold))
        knn = build_sparse_knn_graph(super_mat, k=knn_k, min_sim=min_sim)
        trip_states = {"domestic_trip", "international_trip"}
        if enable_cannot_link_trips:
            trip_nodes = {
                i for i, row in enumerate(rep_rows) if _row_get(row, "mobility_state") in trip_states
            }
            for i in trip_nodes:
                for edge in range(knn.indptr[i], knn.indptr[i + 1]):
                    j = int(knn.indices[edge])
                    if i < j and j in trip_nodes and _has_trip_cannot_link_conflict([rep_rows[i]], [rep_rows[j]]):
                        # Only the upper triangle is consumed by the merge pass.
                        knn.data[edge] = 0
            knn.eliminate_zeros()
        super_labels = _average_link_edges(super_mat, knn, min_sim)
        if enable_cannot_link_trips:
            # Post-split any component that transitively bridged distant trip cities
            # through intermediate home_base or GPS-less super-nodes.
            comp_to_nodes: dict[int, list[int]] = {}
            for node_idx, comp_lbl in enumerate(super_labels):
                comp_to_nodes.setdefault(int(comp_lbl), []).append(node_idx)
            next_lbl = int(super_labels.max()) + 1 if len(super_labels) else 0
            for comp_nodes in comp_to_nodes.values():
                if len(comp_nodes) < 2:
                    continue
                comp_rows = [rep_rows[i] for i in comp_nodes]
                if not _has_trip_cannot_link_conflict(comp_rows, comp_rows):
                    continue
                city_buckets: dict[str, list[int]] = {}
                for node_idx in comp_nodes:
                    r_node = rep_rows[node_idx]
                    st_node = str(_row_get(r_node, "mobility_state") or "")
                    city_key = (
                        str(_row_get(r_node, "geo_city") or "").strip().casefold()
                        if st_node in trip_states
                        else ""
                    )
                    city_buckets.setdefault(city_key, []).append(node_idx)
                for b_idx, b_nodes in enumerate(city_buckets.values()):
                    if b_idx == 0:
                        continue
                    for node_idx in b_nodes:
                        super_labels[node_idx] = next_lbl
                    next_lbl += 1

    out_labels = np.empty(n, dtype=int)
    for g_idx, members_idx in enumerate(groups):
        lbl = int(super_labels[g_idx])
        for orig_idx in members_idx:
            out_labels[orig_idx] = lbl
    return out_labels


def density_threshold(similarities: np.ndarray, floor: float, *, max_raise: float = 0.08) -> float:
    """Estimate a conservative lower bound from a theme's centroid similarities."""
    scores = np.asarray(similarities, dtype=np.float32)
    if scores.size < 8 or not np.isfinite(scores).all() or max_raise <= 0:
        return floor
    median = float(np.median(scores))
    mad = float(np.median(np.abs(scores - median)))
    # Outliers should not determine the cut. Keep the configured minimum and
    # leave headroom for new pictures even when a burst is nearly identical.
    lower = median - max(0.05, 3 * 1.4826 * mad)
    return floor + min(max_raise, max(0.0, lower - floor) * 0.25)


def apply_cohesion_guard(
    members: list[Any],
    vectors_by_key: dict[str, np.ndarray],
    *,
    min_album_size: int,
    min_cohesion: float,
    min_member_sim: float,
    max_iters: int = 3,
    adaptive: bool = False,
) -> tuple[list[Any], list[Any], float]:
    """
    Iteratively prune low-similarity outlier members from a candidate umbrella cluster
    and verify that the remaining cluster satisfies `min_cohesion` and `min_album_size`.

    Returns:
        (kept_members, rejected_members, cohesion_score)
        If the cluster fails cohesion or size after pruning, kept_members is [].
    """
    if not members:
        return [], [], 0.0

    current = list(members)
    outliers: list[Any] = []
    cohesion = 0.0

    for _ in range(max(1, int(max_iters))):
        mat = np.stack([vectors_by_key[r["media_key"]] for r in current])
        centroid = normalize_vector(np.mean(mat, axis=0))
        sims = mat @ centroid
        cohesion = float(np.mean(sims))

        cut = density_threshold(sims, min_member_sim) if adaptive else min_member_sim
        next_kept: list[Any] = []
        round_outliers: list[Any] = []
        for row, sim in zip(current, sims, strict=True):
            if float(sim) >= cut:
                next_kept.append(row)
            else:
                round_outliers.append(row)

        if len(next_kept) < min_album_size:
            return [], list(members), cohesion

        outliers.extend(round_outliers)
        current = next_kept
        if not round_outliers:
            break

    kept_mat = np.stack([vectors_by_key[r["media_key"]] for r in current])
    kept_centroid = normalize_vector(np.mean(kept_mat, axis=0))
    kept_sims = kept_mat @ kept_centroid
    cohesion = float(np.mean(kept_sims))

    if cohesion < min_cohesion:
        return [], list(members), cohesion

    return current, outliers, cohesion


def _dominant_non_other_domain(members: list[Any]) -> str:
    """Return dominant non-'other' primary_domain for a cluster, or 'other'."""
    counts: Counter[str] = Counter()
    for r in members:
        dom = str(_row_get(r, "primary_domain") or "").strip().lower()
        if dom and dom != "other":
            counts[dom] += 1
    if not counts:
        return "other"
    top_dom, top_cnt = counts.most_common(1)[0]
    if top_cnt / max(1, len(members)) >= 0.50:
        return top_dom
    return "other"


def consolidate_micro_clusters(
    micro_clusters: list[tuple[str, list[Any], np.ndarray, str, int]],
    vectors_by_key: dict[str, np.ndarray],
    *,
    merge_threshold: float,
    enable_cannot_link_trips: bool = True,
    enable_cohesion_guard: bool = True,
    min_cohesion: float = 0.32,
    min_member_sim: float = 0.18,
) -> tuple[
    list[tuple[list[Any], np.ndarray, str]],
    list[tuple[str, list[Any], np.ndarray, str, int]],
]:
    """
    Constrained secondary M_i <-> M_j micro-cluster consolidation (GO-008):
    Greedily pairs compatible sub-threshold micro-clusters sharing domain/archetype
    compatibility, zero trip cannot-link conflict, and centroid cosine >= `merge_threshold`.
    Merged groups reaching their target minimum size and passing `apply_cohesion_guard`
    graduate into umbrella clusters; remaining clusters stay in `micro_clusters`.
    """
    if len(micro_clusters) < 2:
        return [], list(micro_clusters)

    # Working mutable pool of micro-cluster records
    pool: list[dict[str, Any]] = [
        {
            "cid": cid,
            "members": list(members),
            "centroid": normalize_vector(centroid),
            "archetype": arch,
            "min_size": int(min_size),
            "domain": _dominant_non_other_domain(members),
        }
        for cid, members, centroid, arch, min_size in micro_clusters
    ]

    blocked_pairs: set[tuple[str, str]] = set()
    merged_any = True
    while merged_any and len(pool) >= 2:
        merged_any = False
        best_pair: tuple[int, int] | None = None
        best_sim = -1.0

        for i in range(len(pool)):
            for j in range(i + 1, len(pool)):
                a = pool[i]
                b = pool[j]
                pair_key = (min(a["cid"], b["cid"]), max(a["cid"], b["cid"]))
                if pair_key in blocked_pairs:
                    continue
                # Require compatible domain when both have concrete domains
                if (
                    a["domain"] != "other"
                    and b["domain"] != "other"
                    and a["domain"] != b["domain"]
                ):
                    continue
                # Never merge travel_destination with non-travel or conflicting trip cities
                if (a["archetype"] == "travel_destination") != (b["archetype"] == "travel_destination"):
                    continue
                if _has_trip_cannot_link_conflict(
                    a["members"],
                    b["members"],
                    enabled=enable_cannot_link_trips,
                ):
                    continue
                sim = float(np.dot(a["centroid"], b["centroid"]))
                if sim >= merge_threshold and sim > best_sim:
                    best_sim = sim
                    best_pair = (i, j)

        if best_pair is None:
            break

        i, j = best_pair
        a = pool[i]
        b = pool[j]
        combined_members = a["members"] + b["members"]
        combined_mat = np.stack([vectors_by_key[r["media_key"]] for r in combined_members])
        combined_centroid = normalize_vector(np.mean(combined_mat, axis=0))
        # Verify cohesion does not collapse upon merging
        if enable_cohesion_guard and float(np.mean(combined_mat @ combined_centroid)) < min_cohesion:
            blocked_pairs.add((min(a["cid"], b["cid"]), max(a["cid"], b["cid"])))
            merged_any = True
            continue

        target_min = min(a["min_size"], b["min_size"])
        dominant_arch = a["archetype"] if len(a["members"]) >= len(b["members"]) else b["archetype"]
        pool[i] = {
            "cid": a["cid"],
            "members": combined_members,
            "centroid": combined_centroid,
            "archetype": dominant_arch,
            "min_size": target_min,
            "domain": _dominant_non_other_domain(combined_members),
        }
        pool.pop(j)
        merged_any = True

    graduated: list[tuple[list[Any], np.ndarray, str]] = []
    remaining: list[tuple[str, list[Any], np.ndarray, str, int]] = []
    for item in pool:
        members = item["members"]
        min_size = item["min_size"]
        if len(members) >= min_size:
            if enable_cohesion_guard:
                kept, outliers, _ = apply_cohesion_guard(
                    members,
                    vectors_by_key,
                    min_album_size=min_size,
                    min_cohesion=min_cohesion,
                    min_member_sim=min_member_sim,
                )
                if kept:
                    c_vec = normalize_vector(
                        np.mean(np.stack([vectors_by_key[r["media_key"]] for r in kept]), axis=0)
                    )
                    graduated.append((kept, c_vec, item["archetype"]))
                    if outliers:
                        o_vec = normalize_vector(
                            np.mean(np.stack([vectors_by_key[r["media_key"]] for r in outliers]), axis=0)
                        )
                        remaining.append((f"{item['cid']}_out", outliers, o_vec, item["archetype"], min_size))
                    continue
            else:
                graduated.append((members, item["centroid"], item["archetype"]))
                continue
        remaining.append((item["cid"], members, item["centroid"], item["archetype"], min_size))

    return graduated, remaining
