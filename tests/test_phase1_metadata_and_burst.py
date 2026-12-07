"""Phase 1 tests: RPC timestamp/list parsing, metadata utilities, DB migrations, and time-windowed burst grouping."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

from src.config import AppConfig
from src.contact_sheet import assign_burst_groups, compute_dhash_hex
from src.database import Database
from src.gphotos_rpc import parse_album_entry, parse_album_items_page, parse_bulk_media_info
from src.metadata_utils import (
    classify_media_source,
    extract_whatsapp_batch_info,
    parse_date_from_filename,
)
from src.models import RpcAlbumItem, RpcBulkMediaInfo, RpcLibraryItem
from src.safety import is_existing_album_eligible
from src.vision_analyzer import detect_zero_token_noise


def test_parse_album_entry_handles_nested_ts_tz_lists_and_meta_fallback():
    # Real Google Photos Z5xsfc wire format: meta[5] and meta[6] are [epoch_ms, tz_offset_ms]
    entry_nested = [
        "ALB_LIST_TS",
        ["https://lh3/cover"],
        None,
        None,
        None,
        None,
        ["ACTOR_1"],
        [],
        {
            "72930366": [
                1,
                "Sahil Buluşması",
                [
                    1700000000000,
                    1700086400000,
                    None,
                    None,
                    1700090000000,
                    [1700000000000, 10800000],
                    [1700086400000, 10800000],
                    None,
                    None,
                    1700100000000,
                ],
                25,
                False,
            ]
        },
    ]
    alb = parse_album_entry(entry_nested)
    assert alb is not None
    assert alb.start_ts_ms == 1700000000000
    assert alb.end_ts_ms == 1700086400000
    assert alb.creation_ts_ms == 1700090000000
    assert alb.modified_ts_ms == 1700100000000

    # Verify narrow old event album is now properly frozen by safety.py
    assert (
        is_existing_album_eligible(
            alb.title,
            item_count=alb.item_count,
            start_ts_ms=alb.start_ts_ms,
            end_ts_ms=alb.end_ts_ms,
            exclude_narrow_event_albums=True,
            narrow_event_max_span_days=4.0,
            narrow_event_min_age_days=30.0,
            narrow_event_min_items=10,
        )
        is False
    )

    # Fallback to meta[0]/meta[1] when meta[5]/meta[6] are None
    entry_fallback = [
        "ALB_FALLBACK",
        ["https://lh3/cover2"],
        None,
        None,
        None,
        None,
        ["ACTOR_1"],
        [],
        {
            "72930366": [
                1,
                "Eski Konser",
                [1700000000, 1700003600, None, None, None, None, None, None, None, 1700010000],
                12,
                False,
            ]
        },
    ]
    alb_fb = parse_album_entry(entry_fallback)
    assert alb_fb is not None
    assert alb_fb.start_ts_ms == 1700000000000
    assert alb_fb.end_ts_ms == 1700003600000


def test_parse_album_items_and_bulk_media_info_extended_timestamps(tmp_path: Path):
    sn_raw = [
        None,
        [
            [
                "ALB_ITEM_1",
                ["https://lh3/i1", 1200, 900],
                1710000000000,
                "DEDUP_1",
                10800000,
                1710000500000,
            ]
        ],
        None,
    ]
    items, _ = parse_album_items_page(sn_raw)
    assert len(items) == 1
    assert items[0].timestamp == 1710000000000
    assert items[0].timezone_offset == 10800000
    assert items[0].creation_timestamp == 1710000500000

    bulk_raw = [
        [
            None,
            [
                [
                    "MK_BULK_1",
                    [
                        None,
                        None,
                        "Günbatımı",
                        "IMG-20250514-WA0012.jpg",
                        None,
                        None,
                        1747224000000,
                        10800000,
                        1747225000000,
                        102400,
                    ],
                ]
            ],
        ]
    ]
    infos = parse_bulk_media_info(bulk_raw)
    assert len(infos) == 1
    assert infos[0].timestamp == 1747224000000
    assert infos[0].timezone_offset == 10800000
    assert infos[0].creation_timestamp == 1747225000000

    # Persist into DB and verify backfill_album_time_ranges_from_items
    with Database(tmp_path / "db.sqlite") as db:
        db.conn.execute(
            """
            INSERT INTO albums (album_media_key, title, url, item_count, is_shared, is_thematic_eligible)
            VALUES ('ALB_NO_TS', 'Eski Kamp', 'https://photos.google.com/album/ALB_NO_TS', 15, 0, 1)
            """
        )
        db.replace_album_photos(
            "ALB_NO_TS",
            [
                RpcAlbumItem(
                    album_item_media_key="AI_1",
                    dedup_key="D_1",
                    timestamp=1700000000000,
                ),
                RpcAlbumItem(
                    album_item_media_key="AI_2",
                    dedup_key="D_2",
                    timestamp=1700086400000,
                ),
            ],
        )
        updated = db.backfill_album_time_ranges_from_items()
        assert updated == 1
        row = db.conn.execute(
            "SELECT start_ts_ms, end_ts_ms FROM albums WHERE album_media_key = 'ALB_NO_TS'"
        ).fetchone()
        assert row["start_ts_ms"] == 1700000000000
        assert row["end_ts_ms"] == 1700086400000


def test_metadata_utils_filename_date_and_source_classification():
    def _utc_ms(y: int, m: int, d: int, hh: int = 0, mm: int = 0, ss: int = 0) -> int:
        return int(datetime(y, m, d, hh, mm, ss, tzinfo=timezone.utc).timestamp() * 1000)

    assert parse_date_from_filename("IMG-20250514-WA0012.jpg") == _utc_ms(2025, 5, 14)
    assert parse_date_from_filename("PXL_20250514_143022123.jpg") == _utc_ms(2025, 5, 14, 14, 30, 22)
    assert parse_date_from_filename("Screenshot_2025-05-14-18-20-10.png") == _utc_ms(2025, 5, 14, 18, 20, 10)
    assert parse_date_from_filename("20250514_183000.mp4") == _utc_ms(2025, 5, 14, 18, 30, 0)
    assert parse_date_from_filename("2025-05-14 18.30.00.jpg") == _utc_ms(2025, 5, 14, 18, 30, 0)
    assert parse_date_from_filename("550e8400-e29b-41d4-a716-446655440000.jpg") is None
    assert parse_date_from_filename("IMG_2025.jpg") is None
    assert parse_date_from_filename("random_photo.jpg") is None

    assert extract_whatsapp_batch_info("IMG-20250514-WA0012.jpg") == ("20250514", 12)
    assert extract_whatsapp_batch_info("VID-20250514-WA0003.mp4") == ("20250514", 3)
    assert extract_whatsapp_batch_info("PXL_20250514_143022123.jpg") is None

    assert classify_media_source("IMG-20250514-WA0012.jpg", is_live_photo=True) == "live_camera"
    assert classify_media_source("Screenshot_2025-05-14.png") == "screenshot"
    assert classify_media_source("IMG-20250514-WA0012.jpg") == "whatsapp"
    assert classify_media_source("photo_2025-05-14_12-00-00.jpg") == "messaging"
    assert classify_media_source("PXL_20250514_143022123.jpg") == "camera"
    assert classify_media_source("550e8400-e29b-41d4-a716-446655440000.jpg") == "social_dl"
    assert classify_media_source("custom_file.jpg") == "other"


def test_time_windowed_and_quality_aware_burst_grouping():
    dhash = "0f0f0f0f0f0f0f0f"
    t0 = 1_740_000_000_000

    # Two photos 30s apart -> same burst, sharper one (MK_SHARP) must win over blurry first one
    # Third photo 2 days later -> separate burst group despite identical dHash
    items = [
        ("MK_BLURRY", dhash, t0, 12.0, 0),
        ("MK_SHARP", dhash, t0 + 30_000, 180.0, 0),
        ("MK_LATER", dhash, t0 + 2 * 86_400_000, 90.0, 0),
    ]
    groups = assign_burst_groups(items, max_distance=5, max_time_gap_seconds=180)
    assert groups["MK_BLURRY"][0] == groups["MK_SHARP"][0]
    assert groups["MK_BLURRY"][1] is False
    assert groups["MK_SHARP"][1] is True
    assert groups["MK_LATER"][0] != groups["MK_SHARP"][0]
    assert groups["MK_LATER"][1] is True

    # Favorite photo must win over sharper non-favorite photo in same burst
    fav_items = [
        ("MK_NORM", dhash, t0, 250.0, 0),
        ("MK_FAV", dhash, t0 + 10_000, 50.0, 1),
    ]
    fav_groups = assign_burst_groups(fav_items, max_distance=5, max_time_gap_seconds=180)
    assert fav_groups["MK_NORM"][1] is False
    assert fav_groups["MK_FAV"][1] is True


def test_prefilter_protects_favorites_and_live_photos_and_reuses_sharpness(tmp_path: Path):
    cfg = AppConfig()
    # Create a completely flat/blurry tall PNG (aspect 2.22, sharpness 0.0, high flatness)
    img_path = tmp_path / "flat_tall.png"
    img = Image.new("RGB", (180, 400), (245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 40, 160, 80], fill=(242, 242, 242))
    img.save(img_path, format="PNG")

    # Normal flat PNG -> aspect_prefilter catches it as screenshot
    normal_row = {
        "file_name": "chat.png",
        "thumb_path": str(img_path),
        "is_video": 0,
        "res_width": 1080,
        "res_height": 2400,
        "geo_lat": None,
        "is_favorite": 0,
        "is_live_photo": 0,
        "sharpness_score": None,
        "server_noise_hint": None,
    }
    hit = detect_zero_token_noise(normal_row, cfg)
    assert hit is not None and hit[0] == "screenshot"

    # Live Photo -> protected from aspect_prefilter; also favorite -> protected from blur_prefilter
    protected_row = dict(normal_row, is_live_photo=1, is_favorite=1)
    assert detect_zero_token_noise(protected_row, cfg) is None

    # Non-favorite low cached sharpness -> blur_prefilter uses cached sharpness_score
    blur_row = {
        "file_name": "IMG_1001.jpg",
        "thumb_path": str(img_path),
        "is_video": 0,
        "res_width": 4000,
        "res_height": 3000,
        "geo_lat": 41.0,
        "is_favorite": 0,
        "is_live_photo": 0,
        "sharpness_score": 5.0,
        "server_noise_hint": None,
    }
    blur_hit = detect_zero_token_noise(blur_row, cfg)
    assert blur_hit is not None and blur_hit[0] == "blurry"


def test_idempotent_phase1_migration_on_legacy_db(tmp_path: Path):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db))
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
        CREATE TABLE album_photos (
            album_media_key TEXT NOT NULL,
            dedup_key TEXT NOT NULL,
            album_item_media_key TEXT,
            thumb_url TEXT,
            is_sample INTEGER NOT NULL DEFAULT 0,
            sample_thumb_path TEXT,
            PRIMARY KEY (album_media_key, dedup_key)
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
            status TEXT NOT NULL DEFAULT 'analyzed',
            error_message TEXT,
            discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO photos (media_key, dedup_key, url, thumbnail_url, status)
        VALUES ('LEGACY_1', 'DEDUP_LEGACY_1', 'https://photos/1', 'https://lh3/1', 'analyzed');
        """
    )
    conn.commit()
    conn.close()

    with Database(legacy_db) as db:
        photo_cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(photos)").fetchall()}
        ap_cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(album_photos)").fetchall()}
        assert {
            "timezone_offset_ms",
            "uploaded_at_ms",
            "filename_parsed_ts_ms",
            "is_favorite",
            "is_live_photo",
            "source_hint",
            "sharpness_score",
        }.issubset(photo_cols)
        assert "taken_at_ms" in ap_cols

        # Existing analyzed row must stay intact
        row = db.conn.execute("SELECT status FROM photos WHERE media_key = 'LEGACY_1'").fetchone()
        assert row["status"] == "analyzed"

        # New upsert + metadata enrichment persists all Phase 1 fields
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="MK_NEW",
                    dedup_key="D_NEW",
                    thumbnail_url="https://lh3/new",
                    timezone_offset=10800000,
                    creation_timestamp=1747225000000,
                    is_favorite=True,
                    is_live_photo=True,
                )
            ]
        )
        db.update_photo_metadata_batch(
            [
                RpcBulkMediaInfo(
                    media_key="MK_NEW",
                    file_name="IMG-20250514-WA0012.jpg",
                    timestamp=1747224000000,
                    timezone_offset=10800000,
                    creation_timestamp=1747225000000,
                )
            ]
        )
        new_row = db.conn.execute(
            "SELECT is_favorite, is_live_photo, timezone_offset_ms, uploaded_at_ms, filename_parsed_ts_ms, source_hint "
            "FROM photos WHERE media_key = 'MK_NEW'"
        ).fetchone()
        assert new_row["is_favorite"] == 1
        assert new_row["is_live_photo"] == 1
        assert new_row["timezone_offset_ms"] == 10800000
        assert new_row["uploaded_at_ms"] == 1747225000000
        assert new_row["filename_parsed_ts_ms"] is not None
        assert new_row["source_hint"] == "live_camera"
