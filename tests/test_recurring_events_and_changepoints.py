"""Offline tests for WP-4.2: circular R-bar recurring life events, PELT home-base changepoints & distinct_years exemption."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np

from src.clustering import build_multiview_similarity_matrix
from src.embeddings import normalize_vector
from src.event_segmenter import (
    compute_circular_day_concentration,
    detect_home_base_changepoints,
    infer_cluster_archetype,
)
from src.safety import explain_existing_album_eligibility, validate_thematic_album_title


def _ms(year: int, month: int, day: int) -> int:
    return int(datetime(year, month, day, 14, 0, tzinfo=UTC).timestamp() * 1000)


def test_circular_concentration_and_recurring_event_boost_merge_multi_year_birthdays() -> None:
    # 3 consecutive years around May 14 (±2 days) -> R-bar > 0.99, distinct_years == 3
    ts_list = [_ms(2023, 5, 13), _ms(2024, 5, 14), _ms(2025, 5, 15)]
    r_bar, circ_std, d_years = compute_circular_day_concentration(ts_list)
    assert d_years == 3
    assert r_bar > 0.95
    assert circ_std < 5.0

    # Recurring annual birthday rows with shared PERSON_01 across 3 years
    rows = [
        {
            "media_key": f"B_{y}",
            "dedup_key": f"DB_{y}",
            "primary_domain": "celebration",
            "social_context": "family_gathering",
            "activity_label": "doğum günü kutlaması",
            "taken_at_ms": ts,
        }
        for y, ts in zip((2023, 2024, 2025), ts_list, strict=True)
    ]
    people_map = {f"DB_{y}": [{"cluster_id": "PERSON_01", "label": "Kişi 1", "is_pet": False}] for y in (2023, 2024, 2025)}
    arch, meta = infer_cluster_archetype(rows, people_map=people_map)
    assert arch == "event_celebration"
    assert meta["is_recurring_annual"] is True
    assert meta["distinct_years"] == 3
    assert meta["circular_r_bar"] > 0.95
    assert meta["person_coverage_ratio"] == 1.0

    # Multi-view similarity matrix applies +0.06 recurring_event_boost across years
    v = normalize_vector(np.array([1.0, 0.0, 0.0], dtype=np.float32))
    v2 = normalize_vector(np.array([0.8, 0.6, 0.0], dtype=np.float32))
    mat = np.stack([v, v2, v2])
    base_sim = float(np.dot(v, v2))
    sim_boosted, _ = build_multiview_similarity_matrix(
        mat,
        rows,
        moment_id_by_media={},
        trip_id_by_media={},
        people_sets_by_media={f"B_{y}": {"PERSON_01"} for y in (2023, 2024, 2025)},
        people_boost=0.0,
        recurring_event_boost=0.06,
    )
    assert float(sim_boosted[0, 1]) > base_sim + 0.05

    # Date-ban invariant: thematic recurring album title stays 100% date-free
    ok, _ = validate_thematic_album_title("Aile Doğum Günü Kutlamaları")
    assert ok


def test_distinct_years_exemption_keeps_recurring_existing_album_eligible() -> None:
    t_old = _ms(2024, 5, 14)
    t_old_end = _ms(2024, 5, 15)
    t_now = _ms(2025, 10, 1)

    # Without distinct_years >= 2, a 1-day old album is frozen as narrow event
    elig_single, _ = explain_existing_album_eligibility(
        "Aile Doğum Günü Kutlamaları",
        exclude_narrow_event_albums=True,
        item_count=25,
        start_ts_ms=t_old,
        end_ts_ms=t_old_end,
        distinct_years=1,
        now_ts_ms=t_now,
    )
    assert elig_single is False

    # With distinct_years >= 2, recurring thematic album stays eligible!
    elig_multi, _ = explain_existing_album_eligibility(
        "Aile Doğum Günü Kutlamaları",
        exclude_narrow_event_albums=True,
        item_count=25,
        start_ts_ms=t_old,
        end_ts_ms=t_old_end,
        distinct_years=3,
        now_ts_ms=t_now,
    )
    assert elig_multi is True


def test_detect_home_base_changepoints_identifies_relocation_phases() -> None:
    # 6 months in Ankara (Jan-Jun 2023), then relocated for 6 months in İstanbul (Jul-Dec 2023)
    records = []
    for m in range(1, 7):
        records.append({"taken_at_ms": _ms(2023, m, 10), "geo_city": "Ankara"})
        records.append({"taken_at_ms": _ms(2023, m, 20), "geo_city": "Ankara"})
    for m in range(7, 13):
        records.append({"taken_at_ms": _ms(2023, m, 10), "geo_city": "İstanbul"})
        records.append({"taken_at_ms": _ms(2023, m, 20), "geo_city": "İstanbul"})

    phases = detect_home_base_changepoints(records, min_segment_months=3, penalty=2.0)
    assert len(phases) == 2
    assert phases[0]["city"] == "Ankara"
    assert phases[0]["month_count"] == 6
    assert phases[1]["city"] == "İstanbul"
    assert phases[1]["month_count"] == 6
    assert phases[0]["valid_to_ms"] < phases[1]["valid_from_ms"]
