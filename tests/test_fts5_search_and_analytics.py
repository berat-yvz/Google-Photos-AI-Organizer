"""Offline tests for WP-3.2: Turkish-safe external-content FTS5, typo fallback, Health Score & /api/search + /api/analytics."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import urllib.request
from pathlib import Path

from src.config import AppConfig
from src.database import Database
from src.db_schema import CURRENT_SCHEMA_VERSION
from src.maintenance import compute_library_health_score, run_cleanup, run_doctor
from src.models import RpcLibraryItem
from src.preview_report import build_heatmap_svg, create_preview_http_server


def _make_cfg(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    return cfg


def test_fts5_turkish_folding_triggers_integrity_and_typo_fallback(tmp_path: Path) -> None:
    db_path = tmp_path / "fts.db"
    now_ms = int(time.time() * 1000)

    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="TR1",
                    dedup_key="DTR1",
                    thumbnail_url="https://lh3.googleusercontent.com/TR1",
                    timestamp=now_ms,
                    location_name="İstanbul Boğazı",
                ),
                RpcLibraryItem(
                    media_key="TR2",
                    dedup_key="DTR2",
                    thumbnail_url="https://lh3.googleusercontent.com/TR2",
                    timestamp=now_ms - 86_400_000,
                    location_name="Göreme",
                ),
            ],
            status_override_map={"TR1": "analyzed", "TR2": "analyzed"},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "TR1",
                    "visual_summary": "İstanbul Boğazı'nda gün batımı ve sıcak ısı yayılımı",
                    "theme": "Boğaz Gün Batımı",
                    "suggested_album": "İstanbul Boğazı",
                    "tags": ["istanbul", "ısı", "vapur"],
                    "primary_domain": "travel",
                    "social_context": "solo",
                    "activity_label": "vapur gezisi",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.94,
                    "model_used": "gemini-3.5-flash-lite",
                },
                {
                    "media_key": "TR2",
                    "visual_summary": "Kapadokya vadisinde sıcak hava balonları",
                    "theme": "Kapadokya Balonları",
                    "suggested_album": "Kapadokya Keşifleri",
                    "tags": ["kapadokya", "balon", "göreme"],
                    "primary_domain": "travel",
                    "social_context": "solo",
                    "activity_label": "balon izleme",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.96,
                    "model_used": "local_prefilter",
                },
            ]
        )

        # Turkish dotless ı / dotted İ queries resolve identically
        hits_isi = db.search_photos_fts("isi")
        assert [h["media_key"] for h in hits_isi] == ["TR1"]
        assert hits_isi[0]["match_mode"] == "fts5_bm25"

        hits_ist = db.search_photos_fts("ISTANBUL bogazi")
        assert [h["media_key"] for h in hits_ist] == ["TR1"]

        hits_kap = db.search_photos_fts("Kapadokya")
        assert [h["media_key"] for h in hits_kap] == ["TR2"]

        # Typo-tolerant fallback ("kapadoka" -> "kapadokya")
        hits_typo = db.search_photos_fts("kapadoka")
        assert [h["media_key"] for h in hits_typo] == ["TR2"]
        assert hits_typo[0]["match_mode"] == "fuzzy_typo"

        # UPDATE and DELETE trigger synchronization + FTS5 integrity-check
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "TR1",
                    "visual_summary": "Galata Kulesi akşam ışıkları",
                    "theme": "Galata Akşamı",
                    "suggested_album": "Galata Sokakları",
                    "tags": ["galata", "kule"],
                    "primary_domain": "architecture",
                    "social_context": "solo",
                    "activity_label": "şehir yürüyüşü",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "gemini-3.5-flash-lite",
                }
            ]
        )
        assert [h["media_key"] for h in db.search_photos_fts("galata")] == ["TR1"]
        assert db.search_photos_fts("vapur") == []

        with db.write_transaction():
            db.conn.execute("DELETE FROM vision_analyses WHERE media_key = 'TR2'")
        assert db.search_photos_fts("kapadokya") == []

        maint = db.maintain_fts_index(merge_pages=64)
        assert maint["fts_integrity_ok"] is True


def test_library_health_score_and_search_analytics_endpoints(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    now_ms = int(time.time() * 1000)

    with Database(Path(cfg.paths.db_path)) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="P1",
                    dedup_key="D1",
                    thumbnail_url="https://lh3.googleusercontent.com/P1",
                    timestamp=now_ms,
                    location_name="Kadıköy",
                ),
                RpcLibraryItem(
                    media_key="P2",
                    dedup_key="D2",
                    thumbnail_url="https://lh3.googleusercontent.com/P2",
                    timestamp=None,
                ),
            ],
            status_override_map={"P1": "organized", "P2": "pending"},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "P1",
                    "visual_summary": "Kadıköy sahilinde gün batımı yürüyüşü",
                    "theme": "Sahil Yürüyüşü",
                    "suggested_album": "Kadıköy Sahili",
                    "tags": ["kadıköy", "sahil"],
                    "primary_domain": "nature",
                    "social_context": "solo",
                    "activity_label": "sahil yürüyüşü",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.92,
                    "model_used": "local_prefilter",
                }
            ]
        )
        health = compute_library_health_score(db)
        assert 0 <= health["score"] <= 100
        assert health["fts_integrity_ok"] is True
        assert 1 <= len(health["recommendations"]) <= 3

    doc_diag = run_doctor(cfg)
    assert 0 <= doc_diag["health_score"] <= 100
    assert doc_diag["fts_integrity_ok"] is True

    cleanup_res = run_cleanup(cfg, execute=False)
    assert cleanup_res["fts_integrity_ok"] is True

    # Test /api/search and /api/analytics endpoints over live loopback server
    server, _, _ = create_preview_http_server(cfg, port=0, config_path=tmp_path / "config.yaml")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        base = f"http://127.0.0.1:{port}"

        with urllib.request.urlopen(f"{base}/api/search?q=kadikoy", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["ok"] is True
            assert data["count"] == 1
            assert data["results"][0]["media_key"] == "P1"

        with urllib.request.urlopen(f"{base}/api/analytics", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["ok"] is True
            analytics = data["analytics"]
            assert len(analytics["heatmap_days"]) == 371
            assert analytics["saved_api_calls"] == 1
            assert "<svg " in analytics["heatmap_svg"]
            assert 0 <= analytics["health"]["score"] <= 100
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)

    svg = build_heatmap_svg([{"date": "2026-01-01", "count": 5}])
    assert "<rect " in svg and "2026-01-01: 5" in svg


def test_fts5_migration_on_populated_legacy_database(tmp_path: Path) -> None:
    """Upgrading a pre-v3 DB with existing vision_analyses rows must NOT raise 'database disk image is malformed'."""
    legacy_db = tmp_path / "legacy_populated.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE photos (
            media_key TEXT PRIMARY KEY,
            dedup_key TEXT,
            thumbnail_url TEXT,
            thumb_path TEXT,
            file_name TEXT,
            url TEXT,
            status TEXT DEFAULT 'analyzed',
            in_existing_album INTEGER DEFAULT 0,
            is_video INTEGER DEFAULT 0,
            burst_group_id TEXT
        );
        CREATE TABLE vision_analyses (
            media_key TEXT PRIMARY KEY,
            visual_summary TEXT,
            theme TEXT,
            suggested_album TEXT,
            tags_json TEXT,
            is_noise INTEGER DEFAULT 0,
            noise_type TEXT DEFAULT 'none',
            confidence REAL DEFAULT 0.9,
            model_used TEXT DEFAULT 'gemini-2.5-flash'
        );
        INSERT INTO photos (media_key, dedup_key, thumbnail_url, status)
        VALUES ('LEG1', 'DLEG1', 'https://lh3.googleusercontent.com/LEG1', 'analyzed');
        INSERT INTO vision_analyses (media_key, visual_summary, theme, suggested_album, tags_json)
        VALUES ('LEG1', 'İzmir Kordon gün batımı yürüyüşü', 'İzmir Sahili', 'İzmir Anıları', '["izmir", "kordon", "sahil"]');
        PRAGMA user_version = 0;
        """
    )
    conn.commit()
    conn.close()

    with Database(legacy_db) as db:
        assert db.schema_version == CURRENT_SCHEMA_VERSION
        hits = db.search_photos_fts("izmir kordon")
        assert [h["media_key"] for h in hits] == ["LEG1"]
        maint = db.maintain_fts_index(merge_pages=16)
        assert maint["fts_integrity_ok"] is True
