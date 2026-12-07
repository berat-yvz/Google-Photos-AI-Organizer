"""Phase 5 tests: PhotoTOC moments, trip episodes, 4 archetypes, FINCH clustering, multi-view cannot-link, and anti-slop naming."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.cluster_planner import (
    _ensure_unique_thematic_title,
    build_multiview_similarity_matrix,
    finch_cluster,
    run_plan,
)
from src.config import AppConfig
from src.database import Database
from src.event_segmenter import (
    infer_cluster_archetype,
    segment_photo_moments,
    segment_trip_episodes,
)
from src.models import ClusterNameProposal, ClusterNamingResponse, RpcLibraryItem
from src.preview_report import build_preview_from_plan_file


def _unit(vals: list[float]) -> np.ndarray:
    arr = np.array(vals, dtype=np.float32)
    return arr / np.linalg.norm(arr)


def test_segment_photo_moments_phototoc_spatial_and_whatsapp_continuity():
    base_ts = 1_747_200_000_000  # 2025-05-14
    rows: list[dict] = []

    # Group 1: 12 dense photos (10s apart) at same GPS spot -> same moment
    for i in range(12):
        rows.append(
            {
                "media_key": f"MK_A_{i}",
                "taken_at_ms": base_ts + i * 10_000,
                "geo_lat": 41.0082,
                "geo_lon": 28.9784,
                "file_name": f"IMG_{i:04d}.jpg",
            }
        )

    # Spatial jump > 2 km within just 30 seconds -> must force a new moment
    rows.append(
        {
            "media_key": "MK_JUMP",
            "taken_at_ms": base_ts + 11 * 10_000 + 30_000,
            "geo_lat": 41.0600,  # ~5.7 km north
            "geo_lon": 28.9784,
            "file_name": "IMG_JUMP.jpg",
        }
    )

    # 2-hour temporal gap (7200s) -> PhotoTOC adaptive log-gap must split into a new moment
    t_b = base_ts + 11 * 10_000 + 30_000 + 7_200_000
    for i in range(8):
        rows.append(
            {
                "media_key": f"MK_B_{i}",
                "taken_at_ms": t_b + i * 10_000,
                "geo_lat": 41.0600,
                "geo_lon": 28.9784,
                "file_name": f"IMG_B_{i:04d}.jpg",
            }
        )

    moments = segment_photo_moments(rows)
    assert len({moments[f"MK_A_{i}"] for i in range(12)}) == 1
    assert moments["MK_JUMP"] != moments["MK_A_0"]
    assert moments["MK_B_0"] != moments["MK_JUMP"]
    assert len({moments[f"MK_B_{i}"] for i in range(8)}) == 1

    # WhatsApp batch continuity guard: two WA sequence files <= 300s apart stay in same moment
    # even with a tight min_split_seconds=60 and k_factor=2.0.
    wa_rows = [
        {"media_key": "WA_0", "taken_at_ms": base_ts, "file_name": "IMG-20250514-WA0000.jpg"},
        {"media_key": "WA_1", "taken_at_ms": base_ts + 5_000, "file_name": "IMG-20250514-WA0001.jpg"},
        {"media_key": "WA_2", "taken_at_ms": base_ts + 150_000, "file_name": "IMG-20250514-WA0002.jpg"},
    ]
    wa_moments = segment_photo_moments(wa_rows, k_factor=2.0, min_split_seconds=60.0)
    assert wa_moments["WA_1"] == wa_moments["WA_2"]


def test_segment_trip_episodes_stitches_same_trip_and_separates_distant_trips():
    t0 = 1_747_200_000_000
    hour = 3_600_000
    rows = [
        # Overnight Vienna stay (18h gap, same city & country) -> stitched into TRIP_0001
        {
            "media_key": "V1",
            "taken_at_ms": t0,
            "mobility_state": "international_trip",
            "geo_city": "Vienna",
            "geo_country_code": "AT",
            "geo_country_name": "Austria",
            "geo_lat": 48.2082,
            "geo_lon": 16.3738,
        },
        {
            "media_key": "V2",
            "taken_at_ms": t0 + 18 * hour,
            "mobility_state": "international_trip",
            "geo_city": "Vienna",
            "geo_country_code": "AT",
            "geo_country_name": "Austria",
            "geo_lat": 48.2100,
            "geo_lon": 16.3800,
        },
        # Later Tokyo stay (10 days later) -> separate TRIP_0002
        {
            "media_key": "T1",
            "taken_at_ms": t0 + 240 * hour,
            "mobility_state": "international_trip",
            "geo_city": "Tokyo",
            "geo_country_code": "JP",
            "geo_country_name": "Japan",
            "geo_lat": 35.6762,
            "geo_lon": 139.6503,
        },
        # Home photo must not be placed in a trip episode
        {
            "media_key": "H1",
            "taken_at_ms": t0 + 50 * hour,
            "mobility_state": "home_base",
            "geo_city": "Istanbul",
            "geo_country_code": "TR",
            "geo_country_name": "Turkey",
        },
    ]

    trip_by_media, trip_meta = segment_trip_episodes(rows)
    assert trip_by_media["V1"] == "TRIP_0001"
    assert trip_by_media["V2"] == "TRIP_0001"
    assert trip_by_media["T1"] == "TRIP_0002"
    assert "H1" not in trip_by_media
    assert trip_meta["TRIP_0001"]["dominant_city"] == "Vienna"
    assert trip_meta["TRIP_0002"]["dominant_city"] == "Tokyo"


def test_infer_cluster_archetype_all_four_types():
    travel_rows = [
        {
            "media_key": f"TR{i}",
            "dedup_key": f"D_TR{i}",
            "mobility_state": "international_trip",
            "geo_city": "Rome",
            "geo_country_name": "Italy",
            "primary_domain": "travel_sightseeing",
            "social_context": "solo",
        }
        for i in range(6)
    ]
    arch_t, meta_t = infer_cluster_archetype(travel_rows)
    assert arch_t == "travel_destination"
    assert meta_t["dominant_trip_city"] == "Rome"

    pet_rows = [
        {
            "media_key": f"P{i}",
            "dedup_key": f"D_P{i}",
            "mobility_state": "home_base",
            "primary_domain": "pet_wildlife",
            "social_context": "pet",
        }
        for i in range(6)
    ]
    arch_p, _ = infer_cluster_archetype(
        pet_rows,
        people_map={f"D_P{i}": [{"cluster_id": "C_PET", "label": "PET_01", "is_pet": True}] for i in range(6)},
    )
    assert arch_p == "people_pets"

    event_rows = [
        {
            "media_key": f"E{i}",
            "dedup_key": f"D_E{i}",
            "mobility_state": "home_base",
            "primary_domain": "celebration",
            "social_context": "ceremony_crowd",
            "taken_at_ms": 1_747_200_000_000 + i * 60_000,
        }
        for i in range(6)
    ]
    arch_e, _ = infer_cluster_archetype(event_rows)
    assert arch_e == "event_celebration"

    theme_rows = [
        {
            "media_key": f"TH{i}",
            "dedup_key": f"D_TH{i}",
            "mobility_state": "home_base",
            "primary_domain": "culinary_dining",
            "social_context": "no_people",
            "taken_at_ms": 1_747_200_000_000 + i * 10 * 86_400_000,
        }
        for i in range(6)
    ]
    arch_th, _ = infer_cluster_archetype(theme_rows)
    assert arch_th == "ongoing_theme"


def test_finch_cluster_separates_orthogonal_clusters_without_distance_param():
    vecs = np.vstack(
        [
            _unit([1.0, 0.05, 0.0, 0.0]),
            _unit([0.99, 0.12, 0.0, 0.0]),
            _unit([0.98, 0.08, 0.0, 0.0]),
            _unit([0.0, 0.0, 1.0, 0.04]),
            _unit([0.0, 0.0, 0.99, 0.11]),
            _unit([0.0, 0.0, 0.98, 0.09]),
        ]
    )
    labels = finch_cluster(vecs, min_cohesion=0.25)
    assert labels.shape == (6,)
    assert len(set(labels[:3].tolist())) == 1
    assert len(set(labels[3:].tolist())) == 1
    assert labels[0] != labels[3]


def test_multiview_cannot_link_prevents_merging_different_away_cities():
    # Near-identical semantic vectors (0.99+ cosine) across two distinct international trips!
    vecs = np.vstack(
        [
            _unit([0.99, 0.10, 0.0]),
            _unit([0.99, 0.11, 0.0]),
            _unit([0.99, 0.12, 0.0]),
            _unit([0.99, 0.105, 0.0]),
            _unit([0.99, 0.115, 0.0]),
            _unit([0.99, 0.125, 0.0]),
        ]
    )
    t0 = 1_747_200_000_000
    rows = [
        {
            "media_key": f"V_{i}",
            "dedup_key": f"DV_{i}",
            "taken_at_ms": t0 + i * 60_000,
            "mobility_state": "international_trip",
            "geo_city": "Vienna",
            "geo_country_code": "AT",
        }
        for i in range(3)
    ] + [
        {
            "media_key": f"T_{i}",
            "dedup_key": f"DT_{i}",
            "taken_at_ms": t0 + 30 * 86_400_000 + i * 60_000,
            "mobility_state": "international_trip",
            "geo_city": "Tokyo",
            "geo_country_code": "JP",
        }
        for i in range(3)
    ]

    sim, cannot_link = build_multiview_similarity_matrix(
        vecs,
        rows,
        moment_id_by_media={f"V_{i}": "M1" for i in range(3)} | {f"T_{i}": "M2" for i in range(3)},
        trip_id_by_media={f"V_{i}": "TRIP_0001" for i in range(3)} | {f"T_{i}": "TRIP_0002" for i in range(3)},
        people_sets_by_media={},
        enable_cannot_link_trips=True,
    )
    assert cannot_link[0, 3]
    assert sim[0, 3] <= -0.99

    labels = finch_cluster(vecs, sim_matrix=sim, min_cohesion=0.25)
    assert len(set(labels[:3].tolist())) == 1
    assert len(set(labels[3:].tolist())) == 1
    assert labels[0] != labels[3]


def test_run_plan_with_finch_and_archetype_sizing(tmp_path: Path):
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.clustering.algorithm = "finch"
    cfg.clustering.min_album_size = 35
    cfg.clustering.min_trip_album_size = 12
    cfg.clustering.enable_archetype_sizing = True
    cfg.clustering.enable_multiview_graph = True
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.enable_borderline_judge = False
    cfg.ensure_directories()

    t0 = 1_747_200_000_000
    items: list[RpcLibraryItem] = []
    analyses: list[dict] = []

    # 12 travel_destination photos -> must pass archetype threshold (12) -> create_and_add!
    for i in range(12):
        mk = f"MK_TRIP_{i:02d}"
        items.append(
            RpcLibraryItem(
                media_key=mk,
                dedup_key=f"D_{mk}",
                thumbnail_url=f"https://lh3/{mk}",
                timestamp=t0 + i * 120_000,
                location_coords=[48.2082, 16.3738],
                location_name="Vienna",
            )
        )
        analyses.append(
            {
                "media_key": mk,
                "visual_summary": f"Viyana tarihi sokaklar ve saray mimarisi {i}",
                "theme": "Mimari",
                "tags": ["viyana", "müze", "gezi"],
                "suggested_album": "Viyana",
                "primary_domain": "travel_sightseeing",
                "social_context": "solo",
                "activity_label": "gezi",
                "is_noise": False,
                "noise_type": "none",
                "confidence": 0.92,
                "model_used": "test",
            }
        )

    # 12 ongoing_theme photos spread over different months -> threshold remains 35 -> unassigned_review!
    for i in range(12):
        mk = f"MK_FOOD_{i:02d}"
        items.append(
            RpcLibraryItem(
                media_key=mk,
                dedup_key=f"D_{mk}",
                thumbnail_url=f"https://lh3/{mk}",
                timestamp=t0 + (i + 1) * 15 * 86_400_000,
                location_coords=[41.0082, 28.9784],
                location_name="Istanbul",
            )
        )
        analyses.append(
            {
                "media_key": mk,
                "visual_summary": f"Ev yapımı kahve ve tatlı sunumu {i}",
                "theme": "Kahve ve Tatlı",
                "tags": ["kahve", "tatlı", "sunum"],
                "suggested_album": "Lezzetler",
                "primary_domain": "culinary_dining",
                "social_context": "no_people",
                "activity_label": "yemek",
                "is_noise": False,
                "noise_type": "none",
                "confidence": 0.90,
                "model_used": "test",
            }
        )

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(items)
        db.save_vision_analyses_batch(analyses)
        with db.conn:
            db.conn.execute(
                "UPDATE photos SET mobility_state = 'international_trip', geo_city = 'Vienna', "
                "geo_country_code = 'AT', geo_country_name = 'Austria' WHERE media_key LIKE 'MK_TRIP_%'"
            )
            db.conn.execute(
                "UPDATE photos SET mobility_state = 'home_base', geo_city = 'Istanbul', "
                "geo_country_code = 'TR', geo_country_name = 'Turkey' WHERE media_key LIKE 'MK_FOOD_%'"
            )

    def _encode(text: str) -> list[float]:
        tl = text.lower()
        if "viyana" in tl or "saray" in tl or "vienna" in tl:
            return _unit([1.0, 0.05, 0.0, 0.0]).tolist()
        return _unit([0.0, 0.0, 1.0, 0.05]).tolist()

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            return SimpleNamespace(embeddings=[SimpleNamespace(values=_encode(c)) for c in contents])

        def generate_content(self, *, model, contents, config):
            assert config.response_schema is ClusterNamingResponse
            parsed = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Viyana Sokakları")]
            )
            return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json())

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))

    created = [a for a in doc.actions if a.action_type == "create_and_add"]
    unassigned = [a for a in doc.actions if a.action_type == "unassigned_review"]
    assert len(created) == 12
    assert all(a.archetype == "travel_destination" for a in created)
    assert len(unassigned) == 12
    assert all(a.archetype == "ongoing_theme" for a in unassigned)
    assert doc.unassigned_review and doc.unassigned_review[0].archetype == "ongoing_theme"

    # Also verify HTML preview renders archetype badges without syntax errors
    html_path = build_preview_from_plan_file(cfg, output_path=tmp_path / "preview.html")
    html_text = html_path.read_text(encoding="utf-8")
    assert "ARCHETYPE_LABELS" in html_text
    assert '"travel_destination"' in html_text


def test_ensure_unique_thematic_title_uses_semantic_qualifier_before_numbering():
    used = {"doğa yürüyüşleri"}
    first_alt = _ensure_unique_thematic_title("Doğa Yürüyüşleri", used, qualifier="Bolu")
    assert first_alt == "Doğa Yürüyüşleri — Bolu"

    # When both base and qualified title already exist, fall back to numbering cleanly
    second_alt = _ensure_unique_thematic_title("Doğa Yürüyüşleri", used, qualifier="Bolu")
    assert second_alt == "Doğa Yürüyüşleri (2)"
