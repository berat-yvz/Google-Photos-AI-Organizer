"""Offline unit and integration tests for Architectural Upgrade #1 (Album Eligibility Guard)."""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.auth_and_scraper import run_sync_albums
from src.cluster_planner import run_plan
from src.config import AppConfig
from src.database import Database
from src.executor import run_execute
from src.models import (
    PlanActionItem,
    PlanDocument,
    RpcAlbum,
    RpcAlbumItem,
    RpcLibraryItem,
)
from src.safety import SafetyViolationError, is_existing_album_eligible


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


def test_is_existing_album_eligible_rules() -> None:
    assert is_existing_album_eligible("Doğa ve Kamp") is True
    assert is_existing_album_eligible("2022 Yazı") is False
    assert is_existing_album_eligible("14.07.2023 Antalya") is False
    assert is_existing_album_eligible("Temmuz 2024") is False
    assert is_existing_album_eligible("   ") is False

    # Allowlist overrides date exclusion
    assert (
        is_existing_album_eligible(
            "2022 Yazı",
            exclude_dated=True,
            allowlist=["  2022 yazı  "],
        )
        is True
    )

    # Blocklist overrides both thematic status and allowlist
    assert (
        is_existing_album_eligible(
            "Doğa ve Kamp",
            exclude_dated=True,
            blocklist=["doğa ve kamp"],
        )
        is False
    )
    assert (
        is_existing_album_eligible(
            "2022 Yazı",
            exclude_dated=True,
            allowlist=["2022 Yazı"],
            blocklist=["2022 yazı"],
        )
        is False
    )

    # Disabling exclude_dated permits dated titles unless blocklisted
    assert is_existing_album_eligible("2022 Yazı", exclude_dated=False) is True
    assert (
        is_existing_album_eligible(
            "2022 Yazı",
            exclude_dated=False,
            blocklist=["2022 Yazı"],
        )
        is False
    )


def test_schema_migration_adds_column_to_legacy_db(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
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
        INSERT INTO albums (album_media_key, title, url, item_count, is_shared)
        VALUES ('A1', '2021 Tatili', 'https://photos.google.com/album/A1', 12, 0),
               ('A2', 'Kedi Dostlarım', 'https://photos.google.com/album/A2', 8, 0);
        """
    )
    conn.commit()
    conn.close()

    with Database(db_path) as db:
        cols = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(albums)").fetchall()
        }
        assert "is_thematic_eligible" in cols

        res = db.recompute_album_eligibility(exclude_dated=True)
        assert "A1" in res["updated"]
        assert res["eligible_owned_titles"] == ["Kedi Dostlarım"]
        assert res["frozen_owned_titles"] == ["2021 Tatili"]


def test_rename_invalidates_centroid_only_on_title_change(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    centroid_bytes = np.array([1.0, 0.0], dtype=np.float32).tobytes()

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="2023 Kamp",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=10,
                    is_shared=False,
                )
            ]
        )
        db.update_album_enrichment("ALB_1", '{"summary": "Çadır ve orman kampı"}')
        db.update_album_centroid("ALB_1", centroid_bytes)

        row_before = db.conn.execute(
            "SELECT is_thematic_eligible, centroid_blob, description_enriched FROM albums WHERE album_media_key = 'ALB_1'"
        ).fetchone()
        assert row_before["is_thematic_eligible"] == 0
        assert row_before["centroid_blob"] == centroid_bytes

        # Re-upserting with same title keeps centroid
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="2023 Kamp",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=11,
                    is_shared=False,
                )
            ]
        )
        row_same = db.conn.execute(
            "SELECT is_thematic_eligible, centroid_blob FROM albums WHERE album_media_key = 'ALB_1'"
        ).fetchone()
        assert row_same["centroid_blob"] == centroid_bytes

        # Renaming album clears centroid_blob, preserves enrichment, and flips eligibility
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Kamp ve Doğa",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=11,
                    is_shared=False,
                )
            ]
        )
        row_renamed = db.conn.execute(
            "SELECT title, is_thematic_eligible, centroid_blob, description_enriched FROM albums WHERE album_media_key = 'ALB_1'"
        ).fetchone()
        assert row_renamed["title"] == "Kamp ve Doğa"
        assert row_renamed["is_thematic_eligible"] == 1
        assert row_renamed["centroid_blob"] is None
        assert "Çadır" in row_renamed["description_enriched"]


def test_sync_albums_prunes_deleted_and_indexes_frozen_without_sampling(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="DELETED_ALB",
                    title="Eski Albüm",
                    url="https://photos.google.com/album/DELETED_ALB",
                    item_count=3,
                    is_shared=False,
                )
            ]
        )
        db.replace_album_photos(
            "DELETED_ALB",
            [RpcAlbumItem(album_item_media_key="IT_DEL", dedup_key="DEDUP_DELETED")],
        )

    class FakeSyncRpc:
        async def get_all_albums(self) -> list[RpcAlbum]:
            return [
                RpcAlbum(
                    album_media_key="ALB_LIVE",
                    title="Kamp ve Doğa",
                    url="https://photos.google.com/album/ALB_LIVE",
                    item_count=2,
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_FROZEN",
                    title="2021 Tatili",
                    url="https://photos.google.com/album/ALB_FROZEN",
                    item_count=2,
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_SHARED",
                    title="Ortak Aile",
                    url="https://photos.google.com/album/ALB_SHARED",
                    item_count=1,
                    is_shared=True,
                ),
            ]

        async def get_all_album_items(self, album_media_key: str, auth_key: str | None = None) -> list[RpcAlbumItem]:
            if album_media_key == "ALB_LIVE":
                return [
                    RpcAlbumItem(album_item_media_key="I1", dedup_key="D_LIVE_1", thumb_url="https://lh3/l1"),
                    RpcAlbumItem(album_item_media_key="I2", dedup_key="D_LIVE_2", thumb_url="https://lh3/l2"),
                ]
            if album_media_key == "ALB_FROZEN":
                return [
                    RpcAlbumItem(album_item_media_key="I3", dedup_key="D_FROZEN_1", thumb_url="https://lh3/f1"),
                    RpcAlbumItem(album_item_media_key="I4", dedup_key="D_FROZEN_2", thumb_url="https://lh3/f2"),
                ]
            return [
                RpcAlbumItem(album_item_media_key="I5", dedup_key="D_SHARED_1", thumb_url="https://lh3/s1"),
            ]

    summary = asyncio.run(run_sync_albums(cfg, rpc_client=FakeSyncRpc()))
    assert summary["albums_synced"] == 3
    assert summary["eligible_owned_albums"] == 1
    assert summary["frozen_owned_albums"] == 1
    assert summary["shared_albums"] == 1
    assert summary["frozen_titles"] == ["2021 Tatili"]

    with Database(cfg.paths.db_path) as db:
        assert db.get_album_by_key("DELETED_ALB") is None
        dedup_keys = db.get_all_albumed_dedup_keys()
        assert "DEDUP_DELETED" not in dedup_keys
        # Frozen and shared items remain protected against duplicate placement
        assert {"D_LIVE_1", "D_LIVE_2", "D_FROZEN_1", "D_FROZEN_2", "D_SHARED_1"} <= dedup_keys

        # Only living owned album has sample candidates flagged
        sample_rows = db.conn.execute(
            "SELECT DISTINCT album_media_key FROM album_photos WHERE is_sample = 1"
        ).fetchall()
        assert [r["album_media_key"] for r in sample_rows] == ["ALB_LIVE"]

        # Enrichment & planning queries only see ALB_LIVE
        assert [r["album_media_key"] for r in db.get_albums_needing_enrichment()] == ["ALB_LIVE"]
        assert [r["album_media_key"] for r in db.get_target_albums_for_planning()] == ["ALB_LIVE"]


def test_run_plan_excludes_frozen_album_targets_unless_allowlisted(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.min_album_size = 5
    cfg.clustering.existing_album_min_similarity = 0.70

    def _encode(text: str) -> list[float]:
        t = text.lower()
        if "kamp" in t or "çadır" in t:
            arr = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            return (arr / np.linalg.norm(arr)).tolist()
        arr = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        return (arr / np.linalg.norm(arr)).tolist()

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            return SimpleNamespace(embeddings=[SimpleNamespace(values=_encode(c)) for c in contents])

        def generate_content(self, *, model, contents, config):
            raise AssertionError("No naming call needed for single small cluster")

    fake_client = SimpleNamespace(models=FakeModels())

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_DATED_KAMP",
                    title="2024 Kamp",
                    url="https://photos.google.com/album/ALB_DATED_KAMP",
                    item_count=20,
                    is_shared=False,
                )
            ]
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="P1",
                    dedup_key="D1",
                    thumbnail_url="https://lh3/p1",
                    is_owned=True,
                ),
            ]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "P1",
                    "visual_summary": "Ormanda çadır kampı",
                    "theme": "Kamp",
                    "tags": ["kamp", "çadır"],
                    "suggested_album": "Orman Kampı",
                    "matched_existing_album": "2024 Kamp",
                    "is_noise": False,
                    "noise_type": None,
                    "confidence": 0.95,
                    "model_used": "fake",
                }
            ]
        )

    # With dated albums excluded, P1 cannot match '2024 Kamp' and stays unassigned_review (< min_album_size)
    doc_frozen = run_plan(cfg, min_album_size=5, genai_client=fake_client)
    assert doc_frozen.actions[0].action_type == "unassigned_review"
    assert doc_frozen.actions[0].target_album_key is None

    # Allowlisting '2024 Kamp' turns it into an eligible target again
    cfg.albums.allowlist_existing_albums = ["2024 Kamp"]
    doc_allowed = run_plan(cfg, min_album_size=5, genai_client=fake_client)
    assert doc_allowed.actions[0].action_type == "add_to_existing"
    assert doc_allowed.actions[0].target_album_key == "ALB_DATED_KAMP"


def test_run_execute_blocks_writes_to_frozen_and_blocklisted_albums(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)

    class SpyRpc:
        def __init__(self) -> None:
            self.writes = 0

        async def create_album(self, album_name: str) -> str:
            self.writes += 1
            return "NEW"

        async def add_items_to_album(self, media_keys: list[str], album_media_key: str) -> dict:
            self.writes += 1
            return {"ok": True}

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_FROZEN",
                    title="2023 Antalya",
                    url="https://photos.google.com/album/ALB_FROZEN",
                    item_count=5,
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_BLOCKED",
                    title="Doğa",
                    url="https://photos.google.com/album/ALB_BLOCKED",
                    item_count=5,
                    is_shared=False,
                ),
            ]
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="M1", dedup_key="D1", thumbnail_url="https://lh3/1", is_owned=True),
                RpcLibraryItem(media_key="M2", dedup_key="D2", thumbnail_url="https://lh3/2", is_owned=True),
            ]
        )

    # Case 1: target_album_key points to dated frozen album
    plan_frozen = PlanDocument(
        plan_run_id="plan_frozen",
        generated_at="2026-12-06T00:00:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="M1",
                dedup_key="D1",
                action_type="add_to_existing",
                target_album_title="2023 Antalya",
                target_album_key="ALB_FROZEN",
            )
        ],
    )
    Path(cfg.paths.plan_path).write_text(plan_frozen.model_dump_json(), encoding="utf-8")
    spy = SpyRpc()
    with pytest.raises(SafetyViolationError, match="Hariç tutulan"):
        asyncio.run(run_execute(cfg, execute=True, rpc_client=spy))
    assert spy.writes == 0

    # Case 2: new_album title matches an existing blocklisted album
    cfg.albums.blocklist_existing_albums = ["Doğa"]
    plan_blocked = PlanDocument(
        plan_run_id="plan_blocked",
        generated_at="2026-12-06T00:00:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="M2",
                dedup_key="D2",
                action_type="create_and_add",
                target_album_title="Doğa",
                target_album_key=None,
            )
        ],
    )
    Path(cfg.paths.plan_path).write_text(plan_blocked.model_dump_json(), encoding="utf-8")
    with pytest.raises(SafetyViolationError, match="Hariç tutulan"):
        asyncio.run(run_execute(cfg, execute=True, rpc_client=spy))
    assert spy.writes == 0
