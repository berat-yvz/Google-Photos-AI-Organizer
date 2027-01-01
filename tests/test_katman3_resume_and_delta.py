"""Offline unit and integration tests for Katman 3 (`scan --resume` & incremental album delta sync)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from src.auth_and_scraper import run_scan, run_sync_albums
from src.config import AppConfig
from src.database import Database
from src.models import RpcAlbum, RpcAlbumItem, RpcBulkMediaInfo, RpcLibraryItem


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


def test_incremental_album_sync_skips_unchanged_and_refetches_changed(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)

    album_counts = {"ALB_1": 2, "ALB_2": 1}
    fetched_calls: list[str] = []

    class FakeDeltaRpc:
        async def get_all_albums(self) -> list[RpcAlbum]:
            return [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Doğa ve Kamp",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=album_counts["ALB_1"],
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_2",
                    title="2021 Tatili",
                    url="https://photos.google.com/album/ALB_2",
                    item_count=album_counts["ALB_2"],
                    is_shared=False,
                ),
            ]

        async def get_all_album_items(
            self, album_media_key: str, auth_key: str | None = None
        ) -> list[RpcAlbumItem]:
            fetched_calls.append(album_media_key)
            return [
                RpcAlbumItem(
                    album_item_media_key=f"{album_media_key}_IT_{i}",
                    dedup_key=f"{album_media_key}_D_{i}",
                    thumb_url=f"https://lh3/{album_media_key}/{i}",
                )
                for i in range(album_counts[album_media_key])
            ]

    rpc = FakeDeltaRpc()

    # Run 1: empty DB -> fetches both albums
    res1 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res1["albums_delta_skipped"] == 0
    assert fetched_calls == ["ALB_1", "ALB_2"]

    # Seed sample_thumb_path for ALB_1 so eligible album passes cached-sample check
    sample_file = Path(cfg.paths.album_samples_dir) / "ALB_1_1.jpg"
    sample_file.write_bytes(b"fakejpg")
    with Database(cfg.paths.db_path) as db:
        db.update_album_sample_paths("ALB_1", {"ALB_1_D_0": str(sample_file)})

    # Run 2: nothing changed -> both skipped cleanly without calling get_all_album_items
    fetched_calls.clear()
    res2 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res2["albums_delta_skipped"] == 2
    assert fetched_calls == []

    # Run 3: ALB_2 item_count increments -> only ALB_2 is refetched; ALB_1 skipped
    album_counts["ALB_2"] = 2
    fetched_calls.clear()
    res3 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res3["albums_delta_skipped"] == 1
    assert fetched_calls == ["ALB_2"]

    # Run 4: force_full=True bypasses delta cache and refetches both
    fetched_calls.clear()
    res4 = asyncio.run(run_sync_albums(cfg, force_full=True, rpc_client=rpc))
    assert res4["albums_delta_skipped"] == 0
    assert fetched_calls == ["ALB_1", "ALB_2"]


def test_run_scan_resume_cursor_and_protected_skip(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.scan.page_size = 2

    pages_seen: list[str | None] = []
    pages = {
        None: (
            [
                RpcLibraryItem(media_key="M1", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="M2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            ],
            "CURSOR_1",
            None,
        ),
        "CURSOR_1": (
            [
                RpcLibraryItem(media_key="M3", dedup_key="D3", thumbnail_url="https://lh3/3"),
                RpcLibraryItem(media_key="M4", dedup_key="D4", thumbnail_url="https://lh3/4"),
            ],
            "CURSOR_2",
            None,
        ),
        "CURSOR_2": (
            [
                RpcLibraryItem(media_key="M5", dedup_key="D5", thumbnail_url="https://lh3/5"),
            ],
            None,
            None,
        ),
    }

    class FakeScanRpc:
        async def get_library_page(
            self,
            *,
            page_id: str | None = None,
            page_size: int = 500,
            source: str = "library",
        ):
            pages_seen.append(page_id)
            return pages[page_id]

        async def get_batch_media_info(self, media_keys: list[str]) -> list[RpcBulkMediaInfo]:
            return [RpcBulkMediaInfo(media_key=k, file_name=f"{k}.jpg") for k in media_keys]

    rpc = FakeScanRpc()

    # Seed M1 as already organized (protected) so a fresh scan must skip M1 without counting it toward limit
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [RpcLibraryItem(media_key="M1", dedup_key="D1", thumbnail_url="https://lh3/1")],
            status_override_map={"M1": "organized"},
        )

    # Scan 1 (from start, limit=2): skips protected M1, queues M2 (page 1) + M3 (page 2), breaks mid-page -> saves CURSOR_1
    res1 = asyncio.run(
        run_scan(cfg, limit=2, sync_albums=False, resume=True, rpc_client=rpc)
    )
    assert pages_seen == [None, "CURSOR_1"]
    assert res1["skipped_already_processed"] == 1
    assert res1["queued"] == 2
    assert res1["saved_cursor"] == "CURSOR_1"

    # Mark M2, M3 protected as if analyzed/organized, then resume from CURSOR_1 (must NOT revisit page None!)
    pages_seen.clear()
    with Database(cfg.paths.db_path) as db:
        db.conn.execute("UPDATE photos SET status = 'analyzed' WHERE media_key IN ('M2', 'M3')")
        db.conn.commit()

    res2 = asyncio.run(
        run_scan(cfg, limit=2, sync_albums=False, resume=True, rpc_client=rpc)
    )
    assert pages_seen == ["CURSOR_1", "CURSOR_2"]
    assert res2["queued"] == 2  # M4 and M5 queued; M3 skipped as protected
    assert res2["saved_cursor"] == ""  # reached end of library cleanly

    # Explicit reset_cursor starts back at None
    pages_seen.clear()
    res3 = asyncio.run(
        run_scan(cfg, limit=1, sync_albums=False, reset_cursor=True, rpc_client=rpc)
    )
    assert pages_seen[0] is None
    assert res3["skipped_already_processed"] == 3
    assert res3["queued"] == 1  # Re-queues M4 (pending) after skipping M1..M3 (protected)


def test_failed_scan_does_not_advance_cursor_or_commit_rows(tmp_path, monkeypatch):
    import pytest

    cfg = _make_test_config(tmp_path)
    key = f"library_scan_cursor:{cfg.scan.library_source}"

    class Scan:
        async def get_library_page(self, **kwargs):
            return [RpcLibraryItem(media_key="photo", dedup_key="key", thumbnail_url="")], "next", None

    original = Database.set_scan_state

    def fail(db, name, value):
        original(db, name, value)
        if name == key:
            raise RuntimeError("injected interruption")

    monkeypatch.setattr(Database, "set_scan_state", fail)
    with pytest.raises(RuntimeError, match="injected interruption"):
        asyncio.run(run_scan(cfg, limit=1, sync_albums=False, resume=True, rpc_client=Scan()))
    with Database(cfg.paths.db_path) as db:
        assert db.get_scan_state(key) is None
        assert db.conn.execute("SELECT count(*) FROM photos").fetchone()[0] == 0
