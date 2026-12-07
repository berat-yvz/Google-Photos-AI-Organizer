"""Phase 4 tests: catch-all album shield, taxonomy schema migration, unbiased hints/embeddings, and MRL config."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

from src.cluster_planner import GeminiPlannerService, _build_photo_semantic_text
from src.config import AppConfig
from src.database import Database
from src.models import GridCellAnalysis, RpcLibraryItem
from src.safety import explain_existing_album_eligibility, is_catchall_album_title
from src.vision_analyzer import _analysis_to_record, _format_photo_hint


def test_catchall_album_shield_and_allowlist_override():
    for title in ("Arşiv albümüm", "Karışık", "My Archive", "Misc", "Genel Anılar"):
        assert is_catchall_album_title(title) is True
        ok, reason = explain_existing_album_eligibility(title, exclude_catchall=True)
        assert ok is False
        assert "torba" in reason.lower()

    # Allowlist overrides catch-all exclusion
    ok_allow, _ = explain_existing_album_eligibility(
        "Arşiv albümüm",
        exclude_catchall=True,
        allowlist=["Arşiv albümüm"],
    )
    assert ok_allow is True

    # Normal thematic album remains eligible
    ok_norm, _ = explain_existing_album_eligibility("Doğa Yürüyüşleri", exclude_catchall=True)
    assert ok_norm is True


def test_taxonomy_migration_persistence_and_burst_inheritance(tmp_path: Path):
    db_path = tmp_path / "legacy_vision.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE albums (
            album_media_key TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            item_count INTEGER DEFAULT 0,
            is_shared INTEGER NOT NULL DEFAULT 0,
            is_thematic_eligible INTEGER NOT NULL DEFAULT 1,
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
            status TEXT NOT NULL DEFAULT 'pending',
            error_message TEXT,
            discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE vision_analyses (
            media_key TEXT PRIMARY KEY REFERENCES photos(media_key),
            visual_summary TEXT NOT NULL,
            theme TEXT NOT NULL,
            tags_json TEXT NOT NULL,
            suggested_album TEXT NOT NULL,
            matched_existing_album TEXT,
            is_noise INTEGER NOT NULL DEFAULT 0,
            noise_type TEXT NOT NULL DEFAULT 'none',
            confidence REAL NOT NULL,
            embedding_blob BLOB,
            model_used TEXT,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
    conn.close()

    with Database(db_path) as db:
        cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(vision_analyses)").fetchall()}
        assert {"primary_domain", "social_context", "activity_label"}.issubset(cols)

        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="REP_1", dedup_key="D_R1", thumbnail_url="https://lh3/r1"),
                RpcLibraryItem(media_key="FOL_1", dedup_key="D_F1", thumbnail_url="https://lh3/f1"),
            ]
        )
        db.update_burst_groups({"REP_1": ("B1", True), "FOL_1": ("B1", False)})

        cell = GridCellAnalysis(
            cell="A1",
            visual_summary="Orman patikasında arkadaşlarla yürüyüş",
            primary_domain="nature",
            social_context="friends_group",
            activity_label="orman patikası yürüyüşü",
            theme="Doğa Yürüyüşü",
            tags=["orman", "patika"],
            suggested_album="Orman Patikası Keşifleri",
            confidence=0.92,
        )
        rec = _analysis_to_record(
            "REP_1",
            cell,
            existing_album_titles=set(),
            model_used="gemini-3.5-flash-lite:grid",
        )
        db.save_vision_analyses_batch([rec])
        inherited = db.propagate_burst_analyses(skip_in_albums=False)
        assert inherited == 1

        fol_row = db.conn.execute(
            "SELECT primary_domain, social_context, activity_label FROM vision_analyses WHERE media_key = 'FOL_1'"
        ).fetchone()
        assert fol_row["primary_domain"] == "nature"
        assert fol_row["social_context"] == "friends_group"
        assert fol_row["activity_label"] == "orman patikası yürüyüşü"


def test_format_photo_hint_home_vs_trip_and_people():
    home_city_row = {
        "location_name": "İstanbul",
        "geo_city": "İstanbul",
        "geo_country_name": "Türkiye",
        "mobility_state": "home_base",
        "description": None,
        "file_name": "PXL_20250514_120000.jpg",
        "source_hint": "camera",
        "is_video": 0,
    }
    home_hint = _format_photo_hint(home_city_row)
    assert "mekan=İstanbul" not in home_hint
    assert "kaynak=camera" in home_hint

    home_venue_row = dict(home_city_row, location_name="Yıldız Parkı")
    venue_hint = _format_photo_hint(home_venue_row)
    assert "mekan=Yıldız Parkı" in venue_hint

    trip_row = {
        "location_name": "Schönbrunn Palace",
        "geo_city": "Vienna",
        "geo_country_name": "Austria",
        "mobility_state": "international_trip",
        "description": None,
        "file_name": "IMG-20250514-WA0001.jpg",
        "source_hint": "whatsapp",
        "is_video": 0,
    }
    trip_hint = _format_photo_hint(trip_row, people_hint="PERSON_01")
    assert "gezi_yeri=Vienna (Austria)" in trip_hint
    assert "mekan=Schönbrunn Palace" in trip_hint
    assert "kişiler=PERSON_01" in trip_hint
    assert "kaynak=whatsapp" in trip_hint


def test_build_photo_semantic_text_suppresses_generic_anchored_titles():
    row = {
        "theme": "Seyahat",
        "suggested_album": "Seyahat ve Geziler",
        "visual_summary": "Tarihi meydanda katedral önünde yürüyüş",
        "activity_label": "şehir meydanı yürüyüşü",
        "primary_domain": "travel",
        "social_context": "couple",
        "mobility_state": "international_trip",
        "geo_city": "Vienna",
        "geo_country_name": "Austria",
        "location_name": "Vienna",
        "tags_json": '["katedral", "meydan"]',
    }
    txt = _build_photo_semantic_text(row, people_labels=["PERSON_01"])
    assert "Öneri: Seyahat ve Geziler" not in txt
    assert "Özet: Tarihi meydanda katedral önünde yürüyüş" in txt
    assert "Aktivite: şehir meydanı yürüyüşü" in txt
    assert "Alan: travel" in txt
    assert "Sosyal: couple" in txt
    assert "Gezi: Vienna Austria" in txt
    assert "Kişiler: PERSON_01" in txt


def test_embedding_config_supports_gemini_embedding_2_and_mrl():
    seen_configs: list[tuple[str, object]] = []

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            seen_configs.append((model, config))
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=[1.0, 0.0, 0.0, 0.0]) for _ in contents]
            )

    cfg2 = AppConfig()
    cfg2.vision.embedding_model = "gemini-embedding-2"
    cfg2.vision.embedding_output_dim = 768
    svc2 = GeminiPlannerService(cfg2, genai_client=SimpleNamespace(models=FakeModels()))
    svc2.embed_texts(["test embedding"])

    cfg1 = AppConfig()
    cfg1.vision.embedding_model = "gemini-embedding-001"
    cfg1.vision.embedding_output_dim = None
    svc1 = GeminiPlannerService(cfg1, genai_client=SimpleNamespace(models=FakeModels()))
    svc1.embed_texts(["test embedding 1"])

    assert seen_configs[0][0] == "gemini-embedding-2"
    assert getattr(seen_configs[0][1], "task_type", None) is None
    assert getattr(seen_configs[0][1], "output_dimensionality", None) == 768

    assert seen_configs[1][0] == "gemini-embedding-001"
    assert getattr(seen_configs[1][1], "task_type", None) == "CLUSTERING"
    assert getattr(seen_configs[1][1], "output_dimensionality", None) is None
