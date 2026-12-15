"""Hierarchical event segmentation (PhotoTOC adaptive moments, trip episodes, and 4 album archetypes)."""

from __future__ import annotations

import math
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from src.geo_intelligence import haversine_km
from src.metadata_utils import extract_whatsapp_batch_info


def compute_circular_day_concentration(timestamps_ms: list[int]) -> tuple[float, float, int]:
    """
    Compute circular Von Mises concentration R-bar (0..1) of day-of-year angles across timestamps,
    circular standard deviation in days, and count of distinct calendar years (GO-031).
    """
    if not timestamps_ms:
        return 0.0, 365.0, 0
    sin_sum = 0.0
    cos_sum = 0.0
    years: set[int] = set()
    for ts in timestamps_ms:
        dt = datetime.fromtimestamp(int(ts) / 1000.0, tz=UTC)
        years.add(dt.year)
        doy = dt.timetuple().tm_yday
        theta = 2.0 * math.pi * (doy / 365.25)
        sin_sum += math.sin(theta)
        cos_sum += math.cos(theta)
    n = len(timestamps_ms)
    r_bar = math.hypot(sin_sum, cos_sum) / n
    r_bar = max(0.0, min(1.0, r_bar))
    # Circular std dev mapped to days: sqrt(-2 ln(R)) * (365.25 / 2pi)
    if r_bar >= 0.999999:
        circ_std_days = 0.0
    elif r_bar <= 1e-6:
        circ_std_days = 182.6
    else:
        circ_std_days = math.sqrt(-2.0 * math.log(r_bar)) * (365.25 / (2.0 * math.pi))
    return round(r_bar, 4), round(circ_std_days, 2), len(years)


def detect_home_base_changepoints(
    records: list[dict[str, Any]],
    *,
    min_segment_months: int = 3,
    penalty: float = 2.5,
) -> list[dict[str, Any]]:
    """
    Detect life-phase home-base relocations over monthly dominant geo_city series
    using penalized dynamic-programming (PELT-style) optimal partitioning (GO-034).
    """
    by_month: dict[tuple[int, int], Counter[str]] = {}
    month_bounds: dict[tuple[int, int], list[int]] = {}
    for r in records:
        ts = _row_get(r, "taken_at_ms")
        city = str(_row_get(r, "geo_city") or "").strip()
        if ts is None or not city:
            continue
        dt = datetime.fromtimestamp(int(ts) / 1000.0, tz=UTC)
        ym = (dt.year, dt.month)
        by_month.setdefault(ym, Counter())[city] += 1
        bounds = month_bounds.setdefault(ym, [int(ts), int(ts)])
        bounds[0] = min(bounds[0], int(ts))
        bounds[1] = max(bounds[1], int(ts))

    months = sorted(by_month.keys())
    n = len(months)
    if n == 0:
        return []
    seq = [by_month[m].most_common(1)[0][0] for m in months]
    if n < max(2, int(min_segment_months)):
        return [
            {
                "city": Counter(seq).most_common(1)[0][0],
                "valid_from_ms": month_bounds[months[0]][0],
                "valid_to_ms": month_bounds[months[-1]][1],
                "month_count": n,
            }
        ]

    # Segment cost = number of months disagreeing with segment's majority city (categorical deviance)
    def _seg_cost(lo: int, hi: int) -> float:
        counts = Counter(seq[lo:hi])
        top_cnt = counts.most_common(1)[0][1]
        return float((hi - lo) - top_cnt)

    min_len = max(1, int(min_segment_months))
    pen = max(0.5, float(penalty))
    dp = [float("inf")] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = -pen
    for end in range(min_len, n + 1):
        for start in range(0, end - min_len + 1):
            if dp[start] == float("inf"):
                continue
            cand = dp[start] + _seg_cost(start, end) + pen
            if cand < dp[end]:
                dp[end] = cand
                prev[end] = start

    # Reconstruct segments
    raw_segs: list[tuple[int, int]] = []
    cur = n
    if prev[cur] == -1:
        raw_segs = [(0, n)]
    else:
        while cur > 0 and prev[cur] != -1:
            raw_segs.append((prev[cur], cur))
            cur = prev[cur]
        raw_segs.reverse()

    # Merge adjacent segments that ended up with the same dominant city
    merged: list[dict[str, Any]] = []
    for lo, hi in raw_segs:
        dom_city = Counter(seq[lo:hi]).most_common(1)[0][0]
        v_from = month_bounds[months[lo]][0]
        v_to = month_bounds[months[hi - 1]][1]
        if merged and merged[-1]["city"] == dom_city:
            merged[-1]["valid_to_ms"] = v_to
            merged[-1]["month_count"] += hi - lo
        else:
            merged.append(
                {
                    "city": dom_city,
                    "valid_from_ms": v_from,
                    "valid_to_ms": v_to,
                    "month_count": hi - lo,
                }
            )
    return merged


def _row_get(row: Any, key: str, default: Any = None) -> Any:
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def segment_photo_moments(
    rows: list[Any],
    *,
    k_factor: float = 17.0,
    half_window: int = 10,
    min_split_seconds: float = 900.0,
    max_keep_seconds: float = 21600.0,
    max_spatial_jump_km: float = 2.0,
) -> dict[str, str]:
    """
    Segment chronologically ordered photos into micro-moments using Platt's PhotoTOC
    adaptive log-gap threshold plus spatial jump and WhatsApp batch continuity checks.
    """
    timed: list[tuple[int, str, Any]] = []
    for r in rows:
        ts = _row_get(r, "taken_at_ms")
        mkey = str(_row_get(r, "media_key") or "")
        if ts is None or not mkey:
            continue
        timed.append((int(ts), mkey, r))

    if not timed:
        return {}
    if len(timed) == 1:
        return {timed[0][1]: "MOM_0001"}

    timed.sort(key=lambda item: (item[0], item[1]))
    gaps_sec: list[float] = [
        max(1.0, (timed[i + 1][0] - timed[i][0]) / 1000.0)
        for i in range(len(timed) - 1)
    ]
    log_gaps = [math.log(g) for g in gaps_sec]
    log_k = math.log(max(1.01, float(k_factor)))

    moment_idx = 1
    moments: dict[str, str] = {timed[0][1]: f"MOM_{moment_idx:04d}"}

    for i in range(len(timed) - 1):
        _, _, cur_r = timed[i]
        _, next_mkey, next_r = timed[i + 1]
        gap = gaps_sec[i]

        split = False
        lat1, lon1 = _row_get(cur_r, "geo_lat"), _row_get(cur_r, "geo_lon")
        lat2, lon2 = _row_get(next_r, "geo_lat"), _row_get(next_r, "geo_lon")
        if (
            lat1 is not None
            and lon1 is not None
            and lat2 is not None
            and lon2 is not None
            and haversine_km(float(lat1), float(lon1), float(lat2), float(lon2)) > max_spatial_jump_km
        ):
            split = True

        if not split:
            wa_cur = extract_whatsapp_batch_info(_row_get(cur_r, "file_name"))
            wa_next = extract_whatsapp_batch_info(_row_get(next_r, "file_name"))
            is_wa_batch = bool(
                wa_cur is not None
                and wa_next is not None
                and wa_cur[0] == wa_next[0]
                and abs(wa_next[1] - wa_cur[1]) <= 5
                and gap <= 300.0
            )
            if not is_wa_batch:
                if gap > max_keep_seconds:
                    split = True
                elif gap >= min_split_seconds:
                    lo = max(0, i - half_window)
                    hi = min(len(log_gaps), i + half_window + 1)
                    # Leave-One-Out (LOO) 10%-trimmed local mean so log_gaps[i] never dilutes its own threshold
                    neighbors = sorted(log_gaps[j] for j in range(lo, hi) if j != i)
                    if neighbors:
                        trim = int(len(neighbors) * 0.10)
                        trimmed = neighbors[trim : len(neighbors) - trim] if trim > 0 and len(neighbors) > 2 * trim else neighbors
                        local_mean = sum(trimmed) / len(trimmed)
                    else:
                        local_mean = log_gaps[i]
                    if log_gaps[i] >= log_k + local_mean:
                        split = True

        if split:
            moment_idx += 1
        moments[next_mkey] = f"MOM_{moment_idx:04d}"

    return moments


def segment_trip_episodes(
    rows: list[Any],
    *,
    max_gap_hours: float = 36.0,
    max_city_jump_km: float = 150.0,
) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """
    Stitch away-from-home trip photos (`domestic_trip`, `international_trip`)
    into multi-day trip episodes (`TRIP_0001`, ...).
    """
    trip_rows: list[tuple[int, str, Any]] = []
    for r in rows:
        ts = _row_get(r, "taken_at_ms")
        mkey = str(_row_get(r, "media_key") or "")
        mstate = str(_row_get(r, "mobility_state") or "")
        city = str(_row_get(r, "geo_city") or "").strip()
        cc = str(_row_get(r, "geo_country_code") or "").strip()
        if (
            ts is None
            or not mkey
            or mstate not in {"domestic_trip", "international_trip"}
            or (not city and not cc)
        ):
            continue
        trip_rows.append((int(ts), mkey, r))

    if not trip_rows:
        return {}, {}

    trip_rows.sort(key=lambda item: (item[0], item[1]))
    max_gap_ms = max(1.0, float(max_gap_hours)) * 3_600_000.0

    episodes: list[list[tuple[int, str, Any]]] = [[trip_rows[0]]]
    for entry in trip_rows[1:]:
        prev_ts, _, prev_r = episodes[-1][-1]
        cur_ts, _, cur_r = entry
        gap_ms = cur_ts - prev_ts

        same_region = False
        if gap_ms <= max_gap_ms:
            c1 = str(_row_get(prev_r, "geo_city") or "").strip().casefold()
            c2 = str(_row_get(cur_r, "geo_city") or "").strip().casefold()
            cc1 = str(_row_get(prev_r, "geo_country_code") or "").strip().casefold()
            cc2 = str(_row_get(cur_r, "geo_country_code") or "").strip().casefold()
            lat1, lon1 = _row_get(prev_r, "geo_lat"), _row_get(prev_r, "geo_lon")
            lat2, lon2 = _row_get(cur_r, "geo_lat"), _row_get(cur_r, "geo_lon")
            has_coords = (
                lat1 is not None
                and lon1 is not None
                and lat2 is not None
                and lon2 is not None
            )
            if c1 and c1 == c2:
                same_region = True
            elif has_coords:
                # Enforce max_city_jump_km even within the same country (consistent with clustering.py!)
                same_region = (
                    haversine_km(float(lat1), float(lon1), float(lat2), float(lon2)) <= max_city_jump_km
                )
            elif (not c1 or not c2) and cc1 and cc1 == cc2:
                same_region = True

        if same_region:
            episodes[-1].append(entry)
        else:
            episodes.append([entry])

    # Identify home_base timestamps across all input rows to distinguish multi-city tours from separate trips
    home_timestamps = sorted(
        int(_row_get(r, "taken_at_ms"))
        for r in rows
        if _row_get(r, "taken_at_ms") is not None and str(_row_get(r, "mobility_state") or "") == "home_base"
    )

    def _returned_home_between(t_start: int, t_end: int) -> bool:
        return any(t_start < ht < t_end for ht in home_timestamps)

    trip_id_by_media: dict[str, str] = {}
    trip_meta_by_id: dict[str, dict[str, Any]] = {}
    tour_idx = 1
    prev_ep_end: int | None = None
    for idx, ep in enumerate(episodes, start=1):
        tid = f"TRIP_{idx:04d}"
        cities = Counter()
        countries = Counter()
        for _, mkey, r in ep:
            trip_id_by_media[mkey] = tid
            c = str(_row_get(r, "geo_city") or "").strip()
            cn = str(_row_get(r, "geo_country_name") or "").strip()
            if c:
                cities[c] += 1
            if cn:
                countries[cn] += 1
        ep_start = ep[0][0]
        ep_end = ep[-1][0]
        span_hours = (ep_end - ep_start) / 3_600_000.0
        span_days = round((ep_end - ep_start) / 86_400_000.0, 2)

        # Group consecutive away episodes (< 72h apart with no home_base return) under a shared tour_id
        if prev_ep_end is not None and (
            (ep_start - prev_ep_end) > 72 * 3_600_000 or _returned_home_between(prev_ep_end, ep_start)
        ):
            tour_idx += 1
        prev_ep_end = ep_end

        # Flag brief airport/transit layovers (<= 2 photos, < 6h span sandwiched between distant stops)
        is_transit_layover = False
        if len(ep) <= 2 and span_hours < 6.0 and 1 < idx < len(episodes):
            prev_ep = episodes[idx - 2]
            next_ep = episodes[idx]
            gap_prev_h = max(0.1, (ep_start - prev_ep[-1][0]) / 3_600_000.0)
            gap_next_h = max(0.1, (next_ep[0][0] - ep_end) / 3_600_000.0)
            if gap_prev_h <= 24.0 and gap_next_h <= 24.0:
                is_transit_layover = True

        trip_meta_by_id[tid] = {
            "dominant_city": cities.most_common(1)[0][0] if cities else "",
            "country_name": countries.most_common(1)[0][0] if countries else "",
            "cities": [c for c, _ in cities.most_common()],
            "photo_count": len(ep),
            "span_days": span_days,
            "tour_id": f"TOUR_{tour_idx:04d}",
            "is_transit_layover": is_transit_layover,
        }

    return trip_id_by_media, trip_meta_by_id


def infer_cluster_archetype(
    member_rows: list[Any],
    *,
    people_map: dict[str, list[dict[str, Any]]] | None = None,
    trip_id_by_media: dict[str, str] | None = None,
    moment_id_by_media: dict[str, str] | None = None,
) -> tuple[str, dict[str, Any]]:
    """
    Classify a candidate cluster into one of 4 album archetypes:
    `travel_destination`, `people_pets`, `event_celebration`, or `ongoing_theme`.
    """
    n = len(member_rows)
    if n == 0:
        return "ongoing_theme", {}

    p_map = people_map or {}
    t_map = trip_id_by_media or {}
    m_map = moment_id_by_media or {}

    trip_count = 0
    trip_cities: Counter[str] = Counter()
    trip_countries: Counter[str] = Counter()
    pet_hits = 0
    pet_cluster_counts: Counter[str] = Counter()
    person_cluster_counts: Counter[str] = Counter()
    person_label_by_id: dict[str, str] = {}
    celebration_hits = 0
    social_family_hits = 0
    timestamps: list[int] = []
    moment_counts: Counter[str] = Counter()

    for r in member_rows:
        mkey = str(_row_get(r, "media_key") or "")
        dkey = str(_row_get(r, "dedup_key") or "")
        mstate = str(_row_get(r, "mobility_state") or "")
        domain = str(_row_get(r, "primary_domain") or "")
        sctx = str(_row_get(r, "social_context") or "")
        ts = _row_get(r, "taken_at_ms")
        if ts is not None:
            timestamps.append(int(ts))
        if mkey in m_map:
            moment_counts[m_map[mkey]] += 1

        if mstate in {"domestic_trip", "international_trip"} or mkey in t_map:
            trip_count += 1
            c = str(_row_get(r, "geo_city") or "").strip()
            cn = str(_row_get(r, "geo_country_name") or "").strip()
            if c:
                trip_cities[c] += 1
            if cn:
                trip_countries[cn] += 1

        if domain == "pet_wildlife" or sctx == "pet":
            pet_hits += 1
        if domain == "celebration" or sctx == "ceremony_crowd":
            celebration_hits += 1
        if sctx in {"couple", "family_gathering"}:
            social_family_hits += 1

        for p in p_map.get(dkey, ()):
            cid = str(p.get("cluster_id") or "")
            if not cid:
                continue
            person_label_by_id[cid] = str(p.get("label") or cid)
            if p.get("is_pet"):
                pet_cluster_counts[cid] += 1
            else:
                person_cluster_counts[cid] += 1

    # 1. Travel destination archetype
    if (trip_count / n) >= 0.60:
        return (
            "travel_destination",
            {
                "dominant_trip_city": trip_cities.most_common(1)[0][0] if trip_cities else "",
                "dominant_trip_country": trip_countries.most_common(1)[0][0] if trip_countries else "",
                "trip_ratio": round(trip_count / n, 3),
            },
        )

    # 2. Explicit Event / Celebration archetype (including recurring multi-year events via circular R-bar)
    span_days = (
        (max(timestamps) - min(timestamps)) / 86_400_000.0
        if len(timestamps) >= 2
        else None
    )
    r_bar, circ_std_days, distinct_years = compute_circular_day_concentration(timestamps)
    is_recurring_annual = bool(distinct_years >= 2 and r_bar > 0.75)
    person_tagged_rows = sum(
        1 for r in member_rows if p_map.get(str(_row_get(r, "dedup_key") or ""))
    )
    person_coverage_ratio = round(person_tagged_rows / n, 3)

    top2_moment_cov = (
        sum(cnt for _, cnt in moment_counts.most_common(2)) / n
        if moment_counts
        else 0.0
    )
    if (celebration_hits / n) >= 0.50 or (is_recurring_annual and (celebration_hits / n) >= 0.30):
        return (
            "event_celebration",
            {
                "celebration_ratio": round(celebration_hits / n, 3),
                "span_days": round(span_days, 2) if span_days is not None else None,
                "distinct_years": distinct_years,
                "circular_r_bar": r_bar,
                "circular_std_days": circ_std_days,
                "is_recurring_annual": is_recurring_annual,
                "person_coverage_ratio": person_coverage_ratio,
            },
        )

    # 3. People & Pets archetype
    top_pet_cnt = pet_cluster_counts.most_common(1)[0][1] if pet_cluster_counts else 0
    top_person_cnt = person_cluster_counts.most_common(1)[0][1] if person_cluster_counts else 0
    if (
        (top_pet_cnt / n) >= 0.70
        or (pet_hits / n) >= 0.70
        or ((top_person_cnt / n) >= 0.70 and (social_family_hits / n) >= 0.40)
    ):
        top_labels = [
            person_label_by_id[cid]
            for cid, _ in (pet_cluster_counts + person_cluster_counts).most_common(3)
            if cid in person_label_by_id
        ]
        return (
            "people_pets",
            {
                "dominant_people": top_labels,
                "pet_ratio": round(max(top_pet_cnt, pet_hits) / n, 3),
            },
        )

    # 4. Short-span concentrated event (non-celebration, e.g., conference/concert weekend)
    if (
        n >= 6 and span_days is not None and span_days <= 3.0 and (not moment_counts or top2_moment_cov >= 0.60)
    ):
        return (
            "event_celebration",
            {
                "celebration_ratio": round(celebration_hits / n, 3),
                "span_days": round(span_days, 2) if span_days is not None else None,
            },
        )

    # 4. Ongoing thematic collection
    return "ongoing_theme", {}
