"""Offline tests for SQLite PRAGMA user_version gate, 200K+ indexes, BEGIN IMMEDIATE, atomic I/O, and drain."""

from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

import pytest

from src.atomic_io import (
    PipelineLock,
    PipelineLockedError,
    atomic_write_text,
    inspect_pipeline_lock,
)
from src.config import AppConfig
from src.database import Database
from src.db_schema import CURRENT_SCHEMA_VERSION, apply_schema_migrations
from src.executor import run_execute
from src.maintenance import run_doctor
from src.models import PlanActionItem, PlanDocument, RpcAlbum, RpcLibraryItem


def test_ascii_and_turkish_search_folding() -> None:
    from src.db_schema import fold_turkish_search_text

    assert fold_turkish_search_text("ISTANBUL I/2") == "istanbul i/2"
    assert fold_turkish_search_text("İSTANBUL Çığ") == "istanbul cig"


def test_sqlite_user_version_fast_path_and_legacy_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "organizer.db"

    # First open initializes schema and advances PRAGMA user_version
    with Database(db_path) as db:
        assert db.schema_version == CURRENT_SCHEMA_VERSION
        busy_timeout = db.conn.execute("PRAGMA busy_timeout").fetchone()[0]
        assert int(busy_timeout) == 30000
        # Calling apply_schema_migrations again must short-circuit via fast-path
        assert apply_schema_migrations(db.conn) is False

    # Re-opening must skip full-table migration UPDATEs (returns False)
    with Database(db_path) as db2:
        assert db2._ensure_schema_migrations() is False

    # Verify legacy v0 database migrates idempotently and heals E7 coords
    legacy_path = tmp_path / "legacy_v0.db"
    conn = sqlite3.connect(str(legacy_path))
    conn.row_factory = sqlite3.Row
    with Database(db_path) as _:
        pass
    conn.executescript(
        """
        CREATE TABLE albums (album_media_key TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL);
        CREATE TABLE album_photos (album_media_key TEXT NOT NULL, dedup_key TEXT NOT NULL, PRIMARY KEY (album_media_key, dedup_key));
        CREATE TABLE photos (
            media_key TEXT PRIMARY KEY,
            dedup_key TEXT NOT NULL,
            url TEXT NOT NULL,
            thumbnail_url TEXT NOT NULL,
            burst_group_id TEXT,
            is_video INTEGER NOT NULL DEFAULT 0,
            in_existing_album INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            geo_lat REAL,
            geo_lon REAL
        );
        CREATE TABLE vision_analyses (
            media_key TEXT PRIMARY KEY,
            visual_summary TEXT NOT NULL,
            theme TEXT NOT NULL,
            tags_json TEXT NOT NULL,
            suggested_album TEXT NOT NULL,
            is_noise INTEGER NOT NULL DEFAULT 0,
            confidence REAL NOT NULL
        );
        INSERT INTO photos (media_key, dedup_key, url, thumbnail_url, geo_lat, geo_lon)
        VALUES ('P_E7', 'D_E7', 'https://u', 'https://t', 410082000, 289784000);
        PRAGMA user_version = 0;
        """
    )
    conn.commit()
    conn.close()

    with Database(legacy_path) as upgraded:
        assert upgraded.schema_version == CURRENT_SCHEMA_VERSION
        row = upgraded.conn.execute(
            "SELECT geo_lat, geo_lon FROM photos WHERE media_key = 'P_E7'"
        ).fetchone()
        assert abs(float(row["geo_lat"]) - 41.0082) < 1e-4
        assert abs(float(row["geo_lon"]) - 28.9784) < 1e-4


def test_explain_query_plan_uses_200k_composite_indexes(tmp_path: Path) -> None:
    db_path = tmp_path / "scale.db"
    with Database(db_path) as db:
        plans = {
            "photos_queue": db.conn.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT media_key FROM photos
                WHERE status = 'pending' AND is_video = 0 AND in_existing_album = 0
                ORDER BY taken_at_ms
                """
            ).fetchall(),
            "vision_lookup": db.conn.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT media_key FROM vision_analyses
                WHERE is_noise = 0 AND embedding_model = 'gemini-embedding-001'
                """
            ).fetchall(),
            "api_usage": db.conn.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT phase, model_name FROM api_usage_log
                WHERE created_at >= '2026-01-01'
                """
            ).fetchall(),
            "plan_actions": db.conn.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT media_key FROM plan_actions
                WHERE plan_run_id = 'run_1' AND execution_status = 'pending'
                """
            ).fetchall(),
        }

    for name, rows in plans.items():
        details = " | ".join(str(r["detail"]) for r in rows)
        assert "USING INDEX" in details or "USING COVERING INDEX" in details, (
            f"Query '{name}' fell back to full table scan: {details}"
        )


def test_album_enrichment_and_rename_invalidate_centroid_provenance(tmp_path: Path) -> None:
    db_path = tmp_path / "albums.db"
    with Database(db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="A1",
                    title="Doğa Yürüyüşü",
                    url="https://photos.google.com/album/A1",
                    item_count=10,
                )
            ]
        )
        db.update_album_centroid("A1", b"\x01\x02\x03\x04", embedding_model="gemini-embedding-001", embedding_dim=1)
        db.update_album_enrichment("A1", '{"summary":"orman"}')
        row = db.conn.execute(
            "SELECT centroid_blob, embedding_model, embedding_dim FROM albums WHERE album_media_key = 'A1'"
        ).fetchone()
        assert row["centroid_blob"] is None
        assert row["embedding_model"] is None
        assert row["embedding_dim"] is None

        # Re-populate centroid, then rename album -> provenance must also clear
        db.update_album_centroid("A1", b"\x01\x02\x03\x04", embedding_model="gemini-embedding-001", embedding_dim=1)
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="A1",
                    title="Dağ ve Orman",
                    url="https://photos.google.com/album/A1",
                    item_count=10,
                )
            ]
        )
        row2 = db.conn.execute(
            "SELECT centroid_blob, embedding_model, embedding_dim FROM albums WHERE album_media_key = 'A1'"
        ).fetchone()
        assert row2["centroid_blob"] is None
        assert row2["embedding_model"] is None
        assert row2["embedding_dim"] is None


def test_atomic_write_text_retries_permission_error_and_pipeline_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "plan.json"
    real_replace = os.replace
    attempts = {"count": 0}

    def flaky_replace(src, dst):
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise PermissionError("simulated AV scanner lock")
        return real_replace(src, dst)

    monkeypatch.setattr(os, "replace", flaky_replace)
    atomic_write_text(target, '{"ok": true}')
    assert attempts["count"] == 3
    assert target.read_text(encoding="utf-8") == '{"ok": true}'

    # Cross-process OS kernel lock contention + doctor probe
    lock_file = tmp_path / ".pipeline.lock"
    with PipelineLock(lock_file, phase="plan"):
        probe = inspect_pipeline_lock(lock_file)
        assert probe["locked"] is True
        assert probe["holder_phase"] == "plan"
        assert probe["holder_pid"] == os.getpid()

        with pytest.raises(PipelineLockedError) as exc_info, PipelineLock(lock_file, phase="execute"):
            pass
        assert exc_info.value.holder_phase == "plan"

    assert inspect_pipeline_lock(lock_file)["locked"] is False


@pytest.mark.asyncio
async def test_executor_graceful_shutdown_drain_commits_active_batch_and_doctor_reports(
    tmp_path: Path,
) -> None:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "cs")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.albums.write_batch_size = 2
    cfg.ensure_directories()

    actions = [
        PlanActionItem(
            media_key=f"MK_{i}",
            dedup_key=f"DK_{i}",
            action_type="add_to_existing",
            target_album_title="Doğa Yürüyüşü",
            target_album_key="ALB_1",
        )
        for i in range(4)
    ]
    doc = PlanDocument(
        plan_run_id="plan_drain_01",
        generated_at="2026-12-13T20:00:00Z",
        total_photos=4,
        actions=actions,
    )
    atomic_write_text(cfg.paths.plan_path, doc.model_dump_json(indent=2))

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Doğa Yürüyüşü",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=5,
                )
            ]
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key=f"MK_{i}",
                    dedup_key=f"DK_{i}",
                    thumbnail_url=f"https://lh3/{i}",
                )
                for i in range(4)
            ]
        )

    stop_event = threading.Event()
    calls: list[list[str]] = []

    class _DrainingRpc:
        async def add_items_to_album(self, media_keys: list[str], album_key: str):
            del album_key
            calls.append(list(media_keys))
            # Trigger graceful drain after first batch completes
            stop_event.set()
            return {"ok": True}

    summary = await run_execute(
        cfg,
        execute=True,
        jitter_range=(0.0, 0.0),
        rpc_client=_DrainingRpc(),
        stop_event=stop_event,
    )
    assert summary["interrupted"] == 1
    assert summary["organized"] == 2
    assert len(calls) == 1

    # Doctor must report the remaining 2 pending checkpoint items
    diag = run_doctor(cfg, config_path=tmp_path / "config.yaml")
    assert diag["schema_version"] == CURRENT_SCHEMA_VERSION
    assert diag["pipeline_locked"] is False
    assert diag["unfinished_plan_pending"] == 2


def test_bulk_analysis_fts_chunk_boundary_and_transaction_rollback(tmp_path):
    from benchmarks.round2 import populate

    with Database(tmp_path / "batch.db") as db:
        with pytest.raises(RuntimeError, match="abort"), db.write_transaction():
            populate(db, 129, 8, True)
            raise RuntimeError("abort")
        assert db.get_scan_state("cursor") is None
        assert db.conn.execute("SELECT count(*) FROM photos").fetchone()[0] == 0
        populate(db, 129, 8, True)
        assert db.conn.execute("SELECT count(*) FROM vision_fts WHERE vision_fts MATCH 'yuruyus'").fetchone()[0] == 129
        record = dict(media_key="m000064", visual_summary="Işık", theme="gece", tags=[],
                      suggested_album="Sokak", confidence=0.8)
        db.save_vision_analyses_batch([record, dict(record, visual_summary="Köprü")])
        assert db.conn.execute("SELECT count(*) FROM vision_fts WHERE vision_fts MATCH 'kopru'").fetchone()[0] == 1
        assert db.conn.execute("SELECT count(*) FROM vision_fts WHERE vision_fts MATCH 'yuruyus'").fetchone()[0] == 128
        assert db.conn.execute("SELECT count(*) FROM vision_analyses WHERE embedding_blob IS NULL").fetchone()[0] == 1
