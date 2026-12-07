"""Phase 6 tests: offline multi-view clustering benchmark and public GitHub hygiene checks."""

from __future__ import annotations

import re
import warnings
from pathlib import Path

import numpy as np
import yaml
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from src.cluster_planner import build_multiview_similarity_matrix, finch_cluster
from src.event_segmenter import (
    infer_cluster_archetype,
    segment_photo_moments,
    segment_trip_episodes,
)


def _unit(vals: list[float]) -> np.ndarray:
    arr = np.array(vals, dtype=np.float32)
    return arr / np.linalg.norm(arr)


def _build_synthetic_library():
    """Construct a 30-photo, 5-cluster dataset covering all 4 archetypes and an ambiguous trip pair."""
    t0 = 1_747_200_000_000
    day_ms = 86_400_000

    rows: list[dict] = []
    vectors: list[np.ndarray] = []
    true_labels: list[int] = []
    people_sets: dict[str, set[str]] = {}
    people_map: dict[str, list[dict]] = {}

    # Cluster 0: Vienna international trip (6 photos) — same semantic street/museum vectors as Tokyo
    for i in range(6):
        mk = f"VIE_{i}"
        rows.append(
            {
                "media_key": mk,
                "dedup_key": f"D_{mk}",
                "taken_at_ms": t0 + i * 120_000,
                "geo_lat": 48.2082,
                "geo_lon": 16.3738,
                "mobility_state": "international_trip",
                "geo_city": "Vienna",
                "geo_country_code": "AT",
                "geo_country_name": "Austria",
                "primary_domain": "travel_sightseeing",
                "social_context": "solo",
            }
        )
        vectors.append(_unit([1.0, 0.04 + 0.005 * i, 0.0, 0.0, 0.0]))
        true_labels.append(0)

    # Cluster 1: Tokyo international trip (6 photos) — deliberately near-identical semantic vectors (cos > 0.99)
    for i in range(6):
        mk = f"TYO_{i}"
        rows.append(
            {
                "media_key": mk,
                "dedup_key": f"D_{mk}",
                "taken_at_ms": t0 + 30 * day_ms + i * 120_000,
                "geo_lat": 35.6762,
                "geo_lon": 139.6503,
                "mobility_state": "international_trip",
                "geo_city": "Tokyo",
                "geo_country_code": "JP",
                "geo_country_name": "Japan",
                "primary_domain": "travel_sightseeing",
                "social_context": "solo",
            }
        )
        vectors.append(_unit([0.99, 0.05 + 0.005 * i, 0.0, 0.0, 0.0]))
        true_labels.append(1)

    # Cluster 2: People & Pets home photos sharing PET_01 (6 photos)
    for i in range(6):
        mk = f"PET_{i}"
        dkey = f"D_{mk}"
        rows.append(
            {
                "media_key": mk,
                "dedup_key": dkey,
                "taken_at_ms": t0 + (45 + i * 5) * day_ms,
                "geo_lat": 41.0082,
                "geo_lon": 28.9784,
                "mobility_state": "home_base",
                "geo_city": "Istanbul",
                "geo_country_code": "TR",
                "geo_country_name": "Turkey",
                "primary_domain": "pet_wildlife",
                "social_context": "pet",
            }
        )
        vectors.append(_unit([0.0, 0.0, 1.0, 0.04 + 0.005 * i, 0.0]))
        true_labels.append(2)
        people_sets[mk] = {"C_PET"}
        people_map[dkey] = [{"cluster_id": "C_PET", "label": "PET_01", "is_pet": True}]

    # Cluster 3: Home celebration event within a 2-hour window (6 photos)
    for i in range(6):
        mk = f"EVT_{i}"
        rows.append(
            {
                "media_key": mk,
                "dedup_key": f"D_{mk}",
                "taken_at_ms": t0 + 80 * day_ms + i * 600_000,
                "geo_lat": 41.0150,
                "geo_lon": 28.9850,
                "mobility_state": "home_base",
                "geo_city": "Istanbul",
                "geo_country_code": "TR",
                "geo_country_name": "Turkey",
                "primary_domain": "celebration",
                "social_context": "ceremony_crowd",
            }
        )
        vectors.append(_unit([0.0, 0.0, 0.0, 1.0, 0.04 + 0.005 * i]))
        true_labels.append(3)

    # Cluster 4: Ongoing culinary theme spread across months (6 photos)
    for i in range(6):
        mk = f"FOOD_{i}"
        rows.append(
            {
                "media_key": mk,
                "dedup_key": f"D_{mk}",
                "taken_at_ms": t0 + (100 + i * 25) * day_ms,
                "geo_lat": 41.0120,
                "geo_lon": 28.9800,
                "mobility_state": "home_base",
                "geo_city": "Istanbul",
                "geo_country_code": "TR",
                "geo_country_name": "Turkey",
                "primary_domain": "culinary_dining",
                "social_context": "no_people",
            }
        )
        vectors.append(_unit([0.0, 0.04 + 0.005 * i, 0.0, 0.0, 1.0]))
        true_labels.append(4)

    return rows, np.vstack(vectors), true_labels, people_sets, people_map


def test_benchmark_multiview_finch_beats_raw_semantic_on_trip_separation():
    rows, vecs, true_labels, people_sets, _ = _build_synthetic_library()
    moment_by_media = segment_photo_moments(rows)
    trip_by_media, _ = segment_trip_episodes(rows)

    raw_labels = finch_cluster(vecs, min_cohesion=0.25)
    sim, cannot_link = build_multiview_similarity_matrix(
        vecs,
        rows,
        moment_id_by_media=moment_by_media,
        trip_id_by_media=trip_by_media,
        people_sets_by_media=people_sets,
        enable_cannot_link_trips=True,
    )
    assert cannot_link[0, 6]
    mv_labels = finch_cluster(vecs, sim_matrix=sim, min_cohesion=0.25)

    raw_ari = adjusted_rand_score(true_labels, raw_labels)
    mv_ari = adjusted_rand_score(true_labels, mv_labels)
    mv_nmi = normalized_mutual_info_score(true_labels, mv_labels)

    assert mv_ari >= 0.90
    assert mv_nmi >= 0.90
    assert mv_ari > raw_ari
    assert set(mv_labels[:6].tolist()).isdisjoint(set(mv_labels[6:12].tolist()))


def test_benchmark_archetype_pipeline_separates_all_four_archetypes():
    rows, _, _, _, people_map = _build_synthetic_library()
    moment_by_media = segment_photo_moments(rows)
    trip_by_media, _ = segment_trip_episodes(rows)

    slices = [
        (rows[0:6], "travel_destination"),
        (rows[6:12], "travel_destination"),
        (rows[12:18], "people_pets"),
        (rows[18:24], "event_celebration"),
        (rows[24:30], "ongoing_theme"),
    ]
    for group_rows, expected_arch in slices:
        arch, _ = infer_cluster_archetype(
            group_rows,
            people_map=people_map,
            trip_id_by_media=trip_by_media,
            moment_id_by_media=moment_by_media,
        )
        assert arch == expected_arch


def test_no_pii_secrets_or_absolute_local_paths_in_tracked_code():
    root = Path(__file__).resolve().parent.parent
    targets = sorted((root / "src").glob("*.py")) + [
        root / "main.py",
        root / "config.yaml",
        root / "README.md",
        root / "README.en.md",
        root / ".env.example",
    ]
    forbidden = [
        re.compile(r"C:\\Users\\", re.IGNORECASE),
        re.compile(r"D:\\Software\\", re.IGNORECASE),
        re.compile(r"AIza[0-9A-Za-z_-]{10,}"),
        re.compile(r"@gmail\.com", re.IGNORECASE),
        re.compile(r"file:///", re.IGNORECASE),
    ]
    hits: list[str] = []
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for pat in forbidden:
            if pat.search(text):
                hits.append(f"{path.name}: {pat.pattern}")
    assert hits == []

    cfg_data = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    assert cfg_data["albums"]["allowlist_existing_albums"] == []
    assert cfg_data["albums"]["blocklist_existing_albums"] == []
    assert cfg_data["albums"]["canonical_album_map"] == {}
    assert cfg_data["privacy"]["pet_cluster_names"] == []
    assert cfg_data["privacy"]["send_person_names_to_llm"] is False


def test_no_lgpl_geocoder_dependencies_and_scipy_declared():
    root = Path(__file__).resolve().parent.parent
    req = (root / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "scipy" in req
    assert "reverse_geocoder" not in req
    assert "reverse-geocode" not in req


def test_geonames_attribution_and_preview_has_no_syntax_warnings():
    root = Path(__file__).resolve().parent.parent
    for doc_name in ("README.md", "README.en.md"):
        txt = (root / doc_name).read_text(encoding="utf-8")
        assert "GeoNames" in txt
        assert "CC BY 4.0" in txt

    preview_path = root / "src" / "preview_report.py"
    source = preview_path.read_text(encoding="utf-8")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", SyntaxWarning)
        compile(source, str(preview_path), "exec")
    syntax_warnings = [w for w in caught if issubclass(w.category, SyntaxWarning)]
    assert syntax_warnings == []
