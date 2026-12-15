"""Offline unit and integration tests for Katman 1 Upgrades #3 & #4."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

from src.cluster_planner import (
    apply_session_smoothing,
    haversine_meters,
    match_videos_by_session,
    run_plan,
)
from src.config import AppConfig
from src.contact_sheet import compute_laplacian_sharpness
from src.database import Database
from src.models import (
    ContactSheetResponse,
    GridCellAnalysis,
    PlanActionItem,
    RpcLibraryItem,
)
from src.vision_analyzer import run_analyze


def _make_test_config(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.ensure_directories()
    return cfg


def test_db_migration_and_temporal_geo_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_photos.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE albums (
            album_media_key TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            item_count INTEGER DEFAULT 0,
            is_shared INTEGER NOT NULL DEFAULT 0,
            auth_key TEXT,
            source TEXT NOT NULL DEFAULT 'existing',
            description_enriched TEXT,
            centroid_blob BLOB,
            last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE photos (
            media_key TEXT PRIMARY KEY,
            dedup_key TEXT NOT NULL,
            url TEXT NOT NULL,
            thumbnail_url TEXT NOT NULL,
            thumb_path TEXT,
            phash TEXT,
            burst_group_id TEXT,
            is_burst_rep INTEGER NOT NULL DEFAULT 1,
            file_name TEXT,
            description TEXT,
            location_name TEXT,
            res_width INTEGER,
            res_height INTEGER,
            is_video INTEGER NOT NULL DEFAULT 0,
            is_archived INTEGER NOT NULL DEFAULT 0,
            is_owned INTEGER NOT NULL DEFAULT 1,
            in_existing_album INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            error_message TEXT,
            discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
    conn.close()

    with Database(db_path) as db:
        photo_cols = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(photos)").fetchall()
        }
        assert {"taken_at_ms", "geo_lat", "geo_lon"} <= photo_cols

        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="PH_GEO",
                    dedup_key="D_GEO",
                    thumbnail_url="https://lh3/geo",
                    timestamp=1_700_000_000_000,
                    location_coords=[41.0255, 28.9742],
                    is_owned=True,
                ),
                RpcLibraryItem(
                    media_key="PH_CREAT",
                    dedup_key="D_CREAT",
                    thumbnail_url="https://lh3/creat",
                    timestamp=None,
                    creation_timestamp=1_700_000_500_000,
                    is_owned=True,
                ),
            ]
        )
        row_geo = db.conn.execute(
            "SELECT taken_at_ms, geo_lat, geo_lon FROM photos WHERE media_key = 'PH_GEO'"
        ).fetchone()
        assert row_geo["taken_at_ms"] == 1_700_000_000_000
        assert abs(row_geo["geo_lat"] - 41.0255) < 1e-5
        assert abs(row_geo["geo_lon"] - 28.9742) < 1e-5

        # Re-upsert without coords preserves existing geo fields via COALESCE
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="PH_GEO",
                    dedup_key="D_GEO",
                    thumbnail_url="https://lh3/geo2",
                    timestamp=None,
                    location_coords=None,
                    is_owned=True,
                )
            ]
        )
        row_preserved = db.conn.execute(
            "SELECT taken_at_ms, geo_lat, geo_lon FROM photos WHERE media_key = 'PH_GEO'"
        ).fetchone()
        assert row_preserved["taken_at_ms"] == 1_700_000_000_000
        assert abs(row_preserved["geo_lat"] - 41.0255) < 1e-5

        row_creat = db.conn.execute(
            "SELECT taken_at_ms FROM photos WHERE media_key = 'PH_CREAT'"
        ).fetchone()
        assert row_creat["taken_at_ms"] == 1_700_000_500_000


def test_laplacian_blur_prefilter_in_run_analyze(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.enrich_existing_albums = False
    cfg.vision.enable_blur_prefilter = True
    cfg.vision.blur_laplacian_threshold = 28.0
    cfg.vision.skip_videos = False

    # Sharp image with crisp high-contrast grid
    sharp_path = Path(cfg.paths.thumbnails_dir) / "sharp.jpg"
    sharp_img = Image.new("RGB", (256, 256), (20, 40, 80))
    draw = ImageDraw.Draw(sharp_img)
    for x in range(16, 240, 24):
        draw.line([(x, 16), (x, 240)], fill=(255, 255, 255), width=4)
    sharp_img.save(sharp_path, format="JPEG")
    assert compute_laplacian_sharpness(sharp_path) > 100.0

    # Blurred/flat image well below threshold
    blur_path = Path(cfg.paths.thumbnails_dir) / "blurry.jpg"
    Image.new("RGB", (256, 256), (90, 92, 95)).save(blur_path, format="JPEG")
    assert compute_laplacian_sharpness(blur_path) < 28.0

    # Flat video thumbnail must NOT be blur-prefiltered (videos bypass static blur guard)
    vid_path = Path(cfg.paths.thumbnails_dir) / "video.jpg"
    Image.new("RGB", (256, 256), (110, 110, 110)).save(vid_path, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="P_SHARP", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="P_BLUR", dedup_key="D2", thumbnail_url="https://lh3/2"),
                RpcLibraryItem(
                    media_key="P_VID",
                    dedup_key="D3",
                    thumbnail_url="https://lh3/3",
                    video_duration=15000,
                ),
            ]
        )
        db.update_photo_thumb_and_hash("P_SHARP", str(sharp_path), "aaaa1111aaaa1111")
        db.update_photo_thumb_and_hash("P_BLUR", str(blur_path), "bbbb2222bbbb2222")
        db.update_photo_thumb_and_hash("P_VID", str(vid_path), "cccc3333cccc3333")

    gemini_seen_count = 0

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            nonlocal gemini_seen_count
            assert config.response_schema is ContactSheetResponse
            # Only A1 (P_SHARP) and A2 (P_VID) should reach Gemini; P_BLUR is filtered locally
            gemini_seen_count += 1
            resp = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Mimari köprü detayları",
                        theme="Şehir ve Mimari",
                        tags=["köprü"],
                        suggested_album="Şehir ve Mimari",
                        confidence=0.95,
                    ),
                    GridCellAnalysis(
                        cell="A2",
                        visual_summary="Kısa video kaydı",
                        theme="Doğa Yürüyüşleri",
                        tags=["video"],
                        suggested_album="Doğa Yürüyüşleri",
                        confidence=0.90,
                    ),
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    stats = run_analyze(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert gemini_seen_count == 1
    assert stats["prefiltered_blurry"] == 1
    assert stats["prefiltered_screenshots"] == 0
    assert stats["gemini_analyzed"] == 2
    assert stats["noise_detected"] == 1

    with Database(cfg.paths.db_path) as db:
        blur_row = db.conn.execute(
            "SELECT is_noise, noise_type, model_used FROM vision_analyses WHERE media_key = 'P_BLUR'"
        ).fetchone()
        assert blur_row["is_noise"] == 1
        assert blur_row["noise_type"] == "blurry"
        assert blur_row["model_used"] == "blur_prefilter"

        sharp_row = db.conn.execute(
            "SELECT is_noise, noise_type FROM vision_analyses WHERE media_key = 'P_SHARP'"
        ).fetchone()
        assert sharp_row["is_noise"] == 0
        assert sharp_row["noise_type"] == "none"


def test_extended_noise_types_route_to_dedicated_albums(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.noise_policy = "separate_albums"

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="N_PROD", dedup_key="DP", thumbnail_url="https://lh3/p"),
                RpcLibraryItem(media_key="N_MEME", dedup_key="DM", thumbnail_url="https://lh3/m"),
            ]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "N_PROD",
                    "visual_summary": "Vitamin kutusu içindekiler tablosu",
                    "theme": "Ürün",
                    "tags": ["vitamin", "etiket"],
                    "suggested_album": "Sağlık Ürünleri",
                    "matched_existing_album": None,
                    "is_noise": True,
                    "noise_type": "product_label",
                    "confidence": 0.94,
                    "model_used": "fake",
                },
                {
                    "media_key": "N_MEME",
                    "visual_summary": "Çizgi film kedi meme görseli",
                    "theme": "İnternet",
                    "tags": ["meme", "kedi"],
                    "suggested_album": "Komik Görseller",
                    "matched_existing_album": None,
                    "is_noise": True,
                    "noise_type": "meme_graphic",
                    "confidence": 0.93,
                    "model_used": "fake",
                },
            ]
        )

    doc = run_plan(cfg)
    by_key = {a.media_key: a for a in doc.actions}
    assert by_key["N_PROD"].action_type == "noise_album"
    assert by_key["N_PROD"].target_album_title == "Ürün ve Alışveriş Referansları"
    assert by_key["N_MEME"].action_type == "noise_album"
    assert by_key["N_MEME"].target_album_title == "İndirilen Görseller ve Afişler"


def test_session_smoothing_promotes_unassigned_stray_and_respects_geo_and_judge() -> None:
    assert haversine_meters(41.0, 29.0, 41.0, 29.0) == 0.0
    t0 = 1_700_000_000_000
    minute = 60_000

    # Session 1 (t0 .. t0 + 15 min, same location): 3 Kamp + 1 stray unassigned -> 75% >= 70% -> smoothed!
    # Also include a rejected unassigned photo in same time/geo -> must NOT be pulled into ALB_KAMP.
    # Session split at +17 min because GPS jumped ~2.2 km away (> 500m) -> stray stays unassigned.
    actions = [
        PlanActionItem(
            media_key="S1_1",
            dedup_key="D1",
            action_type="add_to_existing",
            target_album_key="ALB_KAMP",
            target_album_title="Doğa ve Kamp",
        ),
        PlanActionItem(
            media_key="S1_2",
            dedup_key="D2",
            action_type="add_to_existing",
            target_album_key="ALB_KAMP",
            target_album_title="Doğa ve Kamp",
        ),
        PlanActionItem(
            media_key="S1_3",
            dedup_key="D3",
            action_type="add_to_existing",
            target_album_key="ALB_KAMP",
            target_album_title="Doğa ve Kamp",
        ),
        PlanActionItem(
            media_key="S1_STRAY",
            dedup_key="D4",
            action_type="unassigned_review",
            similarity_score=0.14,
            reason="Eşik altı",
        ),
        PlanActionItem(
            media_key="S1_JUDGE_REJECTED",
            dedup_key="D5",
            action_type="unassigned_review",
            similarity_score=0.19,
            reason="Hakem reddi",
        ),
        PlanActionItem(
            media_key="S2_FAR_GEO",
            dedup_key="D6",
            action_type="unassigned_review",
            similarity_score=0.12,
            reason="Farklı konum",
        ),
    ]

    photo_rows = {
        "S1_1": {"taken_at_ms": t0, "geo_lat": 41.0000, "geo_lon": 29.0000},
        "S1_2": {"taken_at_ms": t0 + 4 * minute, "geo_lat": 41.0002, "geo_lon": 29.0002},
        "S1_3": {"taken_at_ms": t0 + 9 * minute, "geo_lat": 41.0004, "geo_lon": 29.0004},
        "S1_STRAY": {"taken_at_ms": t0 + 12 * minute, "geo_lat": 41.0005, "geo_lon": 29.0005},
        "S1_JUDGE_REJECTED": {"taken_at_ms": t0 + 14 * minute, "geo_lat": 41.0006, "geo_lon": 29.0006},
        # ~2.2 km north (+0.02 deg lat) right after S1 -> breaks session by distance!
        "S2_FAR_GEO": {"taken_at_ms": t0 + 16 * minute, "geo_lat": 41.0206, "geo_lon": 29.0006},
    }
    # Wait: S1 has 5 members (3 Kamp, 2 unassigned -> 3/5 = 0.60 < 0.70 unless majority_ratio=0.60 or 4 Kamp!)
    # Let's test exact default 0.70 by checking majority_ratio=0.70 with 1 fewer non-session or add 1 more Kamp photo!
    actions.insert(
        3,
        PlanActionItem(
            media_key="S1_4",
            dedup_key="D1B",
            action_type="add_to_existing",
            target_album_key="ALB_KAMP",
            target_album_title="Doğa ve Kamp",
        ),
    )
    photo_rows["S1_4"] = {"taken_at_ms": t0 + 10 * minute, "geo_lat": 41.0004, "geo_lon": 29.0004}
    # Now Session 1 has 6 photos: 4 Kamp / 6 = 0.667 -> let's add S1_5 so 5/7 = 71.4% >= 0.70!
    actions.insert(
        4,
        PlanActionItem(
            media_key="S1_5",
            dedup_key="D1C",
            action_type="add_to_existing",
            target_album_key="ALB_KAMP",
            target_album_title="Doğa ve Kamp",
        ),
    )
    photo_rows["S1_5"] = {"taken_at_ms": t0 + 11 * minute, "geo_lat": 41.0005, "geo_lon": 29.0005}

    updated, smoothed = apply_session_smoothing(
        actions,
        photo_rows,
        max_gap_minutes=45,
        max_distance_meters=500.0,
        min_session_size=3,
        majority_ratio=0.70,
        rejected_album_by_media={"S1_JUDGE_REJECTED": {"ALB_KAMP"}},
    )
    by_key = {a.media_key: a for a in updated}

    assert smoothed == {"S1_STRAY"}
    assert by_key["S1_STRAY"].action_type == "add_to_existing"
    assert by_key["S1_STRAY"].target_album_key == "ALB_KAMP"
    assert "Mikro-oturum tutarlılığı" in (by_key["S1_STRAY"].reason or "")

    # Judge-rejected photo stays unassigned_review
    assert by_key["S1_JUDGE_REJECTED"].action_type == "unassigned_review"
    # Far-GPS photo broke into new session and stays unassigned_review
    assert by_key["S2_FAR_GEO"].action_type == "unassigned_review"


def test_match_videos_by_session_temporal_and_gps():
    base_ts = 1_700_000_000_000
    anchors = [
        {
            "taken_at_ms": base_ts,
            "geo_lat": 41.0082,
            "geo_lon": 28.9784,
            "action_type": "add_to_existing",
            "target_album_key": "ALB_IST",
            "target_album_title": "İstanbul",
        },
        {
            "taken_at_ms": base_ts + 5 * 60_000,
            "geo_lat": 41.0085,
            "geo_lon": 28.9786,
            "action_type": "add_to_existing",
            "target_album_key": "ALB_IST",
            "target_album_title": "İstanbul",
        },
    ]
    videos = [
        {
            "media_key": "VID_MATCH",
            "dedup_key": "D_VM",
            "file_name": "VID_001.mp4",
            "taken_at_ms": base_ts + 3 * 60_000,
            "geo_lat": 41.0083,
            "geo_lon": 28.9785,
        },
        {
            "media_key": "VID_FAR_GPS",
            "dedup_key": "D_VF",
            "file_name": "VID_002.mp4",
            "taken_at_ms": base_ts + 3 * 60_000,
            "geo_lat": 39.9334,  # Ankara (~350km away)
            "geo_lon": 32.8597,
        },
        {
            "media_key": "VID_FAR_TIME",
            "dedup_key": "D_VT",
            "file_name": "VID_003.mp4",
            "taken_at_ms": base_ts + 180 * 60_000,  # 3 hours later
            "geo_lat": 41.0083,
            "geo_lon": 28.9785,
        },
    ]

    matched = match_videos_by_session(
        videos,
        anchors,
        max_gap_minutes=45,
        max_distance_meters=500.0,
        min_anchor_support=2,
        majority_ratio=0.70,
    )
    assert len(matched) == 1
    assert matched[0].media_key == "VID_MATCH"
    assert matched[0].action_type == "add_to_existing"
    assert matched[0].target_album_key == "ALB_IST"
    assert "Video zaman-konum eşleşmesi" in (matched[0].reason or "")
