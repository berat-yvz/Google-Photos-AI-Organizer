"""Offline unit and integration tests for Phase 4 executor.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import AppConfig
from src.database import Database
from src.executor import run_execute
from src.gphotos_rpc import ApiRequestError
from src.models import PlanActionItem, PlanDocument, RpcAlbum, RpcLibraryItem
from src.safety import SafetyViolationError


class FakeRpcClient:
    """In-memory fake RPC client recording create_album and add_items calls."""

    def __init__(self, *, reject_keys: set[str] | None = None) -> None:
        self.created_albums: list[tuple[str, str]] = []
        self.added_batches: list[tuple[str, list[str], bool]] = []
        self.reject_keys = reject_keys or set()
        self._seq = 1

    async def create_album(self, album_name: str) -> str:
        key = f"NEW_ALB_{self._seq}"
        self._seq += 1
        self.created_albums.append((key, album_name))
        return key

    async def add_items_to_album(self, media_keys: list[str], album_media_key: str) -> dict:
        if any(k in self.reject_keys for k in media_keys):
            raise ApiRequestError("Rejected item", rpcid="E1Cajb", code=3, retryable=False)
        self.added_batches.append((album_media_key, list(media_keys), False))
        return {"ok": True}

    async def add_items_to_shared_album(self, media_keys: list[str], album_media_key: str) -> dict:
        if any(k in self.reject_keys for k in media_keys):
            raise ApiRequestError("Rejected shared item", rpcid="laUYf", code=3, retryable=False)
        self.added_batches.append((album_media_key, list(media_keys), True))
        return {"ok": True}


def _make_test_config(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.ensure_directories()
    return cfg


def _seed_photos_and_plan(cfg: AppConfig, actions: list[PlanActionItem], albums: list[RpcAlbum] | None = None) -> None:
    with Database(cfg.paths.db_path) as db:
        if albums:
            db.upsert_albums(albums)
        items = [
            RpcLibraryItem(media_key=a.media_key, dedup_key=a.dedup_key, thumbnail_url="https://lh3/x")
            for a in actions
        ]
        db.upsert_photos_batch(items)
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": a.media_key,
                    "visual_summary": "Örnek",
                    "theme": "Doğa",
                    "tags": ["doğa"],
                    "suggested_album": "Doğa Yürüyüşleri",
                    "matched_existing_album": None,
                    "is_noise": a.action_type in {"skip", "noise_album"},
                    "noise_type": "screenshot" if a.action_type in {"skip", "noise_album"} else "none",
                    "confidence": 0.9,
                    "model_used": "test",
                }
                for a in actions
            ]
        )
        db.replace_plan_actions("plan_test_1", actions)

    doc = PlanDocument(
        plan_run_id="plan_test_1",
        generated_at="2026-12-06T12:00:00Z",
        total_photos=len(actions),
        actions=actions,
        unassigned_review=[],
    )
    Path(cfg.paths.plan_path).write_text(doc.model_dump_json(indent=2), encoding="utf-8")


@pytest.mark.asyncio
async def test_dry_run_makes_zero_rpc_calls(tmp_path: Path, monkeypatch):
    cfg = _make_test_config(tmp_path)
    actions = [
        PlanActionItem(
            media_key="MK_1",
            dedup_key="D1",
            action_type="create_and_add",
            target_album_title="Doğa Yürüyüşleri",
        )
    ]
    _seed_photos_and_plan(cfg, actions)
    fake_rpc = FakeRpcClient()

    summary = await run_execute(cfg, execute=False, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary["dry_run_pending"] == 1
    monkeypatch.setenv("GPAO_APPROVED_PLAN_SHA256", "0" * 64)
    with pytest.raises(RuntimeError, match="Approved plan changed"):
        await run_execute(cfg, execute=True, rpc_client=fake_rpc)
    assert fake_rpc.created_albums == []
    assert fake_rpc.added_batches == []

    with Database(cfg.paths.db_path) as db:
        status = db.conn.execute("SELECT status FROM photos WHERE media_key='MK_1'").fetchone()["status"]
        assert status == "planned"


@pytest.mark.asyncio
async def test_full_execution_and_idempotent_resume(tmp_path: Path):
    cfg = _make_test_config(tmp_path)
    actions = [
        PlanActionItem(
            media_key="MK_EXIST",
            dedup_key="D1",
            action_type="add_to_existing",
            target_album_title="Kamp",
            target_album_key="ALB_KAMP",
        ),
        PlanActionItem(
            media_key="MK_NEW_1",
            dedup_key="D2",
            action_type="create_and_add",
            target_album_title="Mimari Keşifler",
        ),
        PlanActionItem(
            media_key="MK_NEW_2",
            dedup_key="D3",
            action_type="create_and_add",
            target_album_title="Mimari Keşifler",
        ),
        PlanActionItem(
            media_key="MK_SKIP",
            dedup_key="D4",
            action_type="skip",
        ),
        PlanActionItem(
            media_key="MK_REVIEW",
            dedup_key="D5",
            action_type="unassigned_review",
        ),
    ]
    _seed_photos_and_plan(
        cfg,
        actions,
        albums=[RpcAlbum(album_media_key="ALB_KAMP", title="Kamp", item_count=5, is_shared=False)],
    )
    fake_rpc = FakeRpcClient()

    summary = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary["albums_created"] == 1
    assert summary["organized"] == 3
    assert summary["failed"] == 0
    assert summary["skipped"] == 1
    assert summary["unassigned_review"] == 1
    assert fake_rpc.created_albums == [("NEW_ALB_1", "Mimari Keşifler")]

    with Database(cfg.paths.db_path) as db:
        rows = {
            r["media_key"]: r["status"]
            for r in db.conn.execute("SELECT media_key, status FROM photos").fetchall()
        }
        assert rows["MK_EXIST"] == "organized"
        assert rows["MK_NEW_1"] == "organized"
        assert rows["MK_NEW_2"] == "organized"
        assert rows["MK_SKIP"] == "skipped"
        assert rows["MK_REVIEW"] == "planned"
        ap = db.conn.execute(
            "SELECT COUNT(*) FROM album_photos WHERE album_media_key='NEW_ALB_1'"
        ).fetchone()[0]
        assert ap == 2

    # Second run on same plan -> 0 new RPC calls (100% resumable)
    prev_created = len(fake_rpc.created_albums)
    prev_batches = len(fake_rpc.added_batches)
    summary2 = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary2["already_completed"] == 4  # 3 organized + 1 skipped
    assert len(fake_rpc.created_albums) == prev_created
    assert len(fake_rpc.added_batches) == prev_batches

    # New pending photo targeting the already-created album reuses NEW_ALB_1 without calling create_album!
    new_act = PlanActionItem(
        media_key="MK_NEW_3",
        dedup_key="D6",
        action_type="create_and_add",
        target_album_title="Mimari Keşifler",
    )
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch([RpcLibraryItem(media_key="MK_NEW_3", dedup_key="D6", thumbnail_url="https://lh3/6")])
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK_NEW_3",
                    "visual_summary": "Müze",
                    "theme": "Mimari",
                    "tags": ["mimari"],
                    "suggested_album": "Mimari Keşifler",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.9,
                    "model_used": "test",
                }
            ]
        )
        db.replace_plan_actions("plan_test_2", [new_act])
    doc2 = PlanDocument(
        plan_run_id="plan_test_2",
        generated_at="2026-12-06T12:05:00Z",
        total_photos=1,
        actions=[new_act],
        unassigned_review=[],
    )
    Path(cfg.paths.plan_path).write_text(doc2.model_dump_json(indent=2), encoding="utf-8")

    summary3 = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary3["albums_created"] == 0
    assert summary3["organized"] == 1
    assert fake_rpc.added_batches[-1] == ("NEW_ALB_1", ["MK_NEW_3"], False)


@pytest.mark.asyncio
async def test_bisection_isolates_rejected_item(tmp_path: Path):
    cfg = _make_test_config(tmp_path)
    actions = [
        PlanActionItem(
            media_key=f"MK_{i}",
            dedup_key=f"D_{i}",
            action_type="add_to_existing",
            target_album_title="Kamp",
            target_album_key="ALB_KAMP",
        )
        for i in range(5)
    ]
    _seed_photos_and_plan(
        cfg,
        actions,
        albums=[RpcAlbum(album_media_key="ALB_KAMP", title="Kamp", item_count=0, is_shared=False)],
    )
    fake_rpc = FakeRpcClient(reject_keys={"MK_3"})

    summary = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary["organized"] == 4
    assert summary["failed"] == 1

    with Database(cfg.paths.db_path) as db:
        bad = db.conn.execute(
            "SELECT execution_status, error_log FROM plan_actions WHERE media_key='MK_3'"
        ).fetchone()
        assert bad["execution_status"] == "failed"
        assert "Rejected" in bad["error_log"]
        ok_count = db.conn.execute(
            "SELECT COUNT(*) FROM photos WHERE status='organized'"
        ).fetchone()[0]
        assert ok_count == 4


@pytest.mark.asyncio
async def test_shared_album_write_blocked_by_safety_guard(tmp_path: Path):
    cfg = _make_test_config(tmp_path)
    cfg.albums.allow_shared_album_writes = False
    actions = [
        PlanActionItem(
            media_key="MK_S1",
            dedup_key="D_S1",
            action_type="add_to_existing",
            target_album_title="Paylaşılan Albüm",
            target_album_key="ALB_SHARED",
        )
    ]
    _seed_photos_and_plan(
        cfg,
        actions,
        albums=[RpcAlbum(album_media_key="ALB_SHARED", title="Paylaşılan Albüm", item_count=2, is_shared=True)],
    )
    fake_rpc = FakeRpcClient()

    with pytest.raises(SafetyViolationError):
        await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert fake_rpc.created_albums == []
    assert fake_rpc.added_batches == []


@pytest.mark.asyncio
async def test_album_item_overflow_splits_sequential_albums(tmp_path: Path):
    cfg = _make_test_config(tmp_path)
    cfg.albums.album_item_limit = 3
    cfg.albums.write_batch_size = 250
    actions = [
        PlanActionItem(
            media_key=f"MK_{i}",
            dedup_key=f"D_{i}",
            action_type="create_and_add",
            target_album_title="Doğa",
        )
        for i in range(5)
    ]
    _seed_photos_and_plan(cfg, actions)
    fake_rpc = FakeRpcClient()

    summary = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=fake_rpc)
    assert summary["albums_created"] == 2
    assert summary["organized"] == 5
    assert fake_rpc.created_albums == [("NEW_ALB_1", "Doğa"), ("NEW_ALB_2", "Doğa (2)")]
    assert fake_rpc.added_batches == [
        ("NEW_ALB_1", ["MK_0", "MK_1", "MK_2"], False),
        ("NEW_ALB_2", ["MK_3", "MK_4"], False),
    ]
