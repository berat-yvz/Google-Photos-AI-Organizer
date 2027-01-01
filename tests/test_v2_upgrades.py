"""Regression tests for v2 upgrades: fallback tracking, O(N*W) burst, feedback loop, estimate, setup, selective execute, backup & compare-plans."""

from __future__ import annotations

import asyncio
import json
import threading
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import yaml
from PIL import Image
from typer.testing import CliRunner

import main as cli_main
from src.cluster_planner import _select_representative_summaries, run_plan
from src.config import AppConfig
from src.contact_sheet import assign_burst_groups
from src.database import Database
from src.embeddings import pack_vector
from src.executor import create_sqlite_backup, run_execute
from src.maintenance import compare_plan_files, run_estimate, run_setup
from src.models import (
    ClusterNamingResponse,
    ContactSheetResponse,
    GridCellAnalysis,
    PlanActionItem,
    PlanDocument,
    RpcAlbum,
    RpcLibraryItem,
)
from src.preview_report import (
    create_preview_http_server,
    generate_plan_preview_html,
    save_edited_plan_payload,
)
from src.vision_analyzer import run_analyze


def _make_cfg(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.browser.profile_dir = str(tmp_path / "chrome_profile")
    cfg.paths.db_path = str(tmp_path / "data" / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "data" / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "data" / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "data" / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "data" / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "data" / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "data" / "logs")
    cfg.vision.skip_in_albums = True
    cfg.vision.skip_videos = True
    cfg.ensure_directories()
    return cfg


def _unit(vals: list[float]) -> np.ndarray:
    arr = np.asarray(vals, dtype=np.float32)
    return (arr / max(float(np.linalg.norm(arr)), 1e-12)).astype(np.float32)


def test_fallback_model_logged_and_contact_sheets_autocleaned(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.vision.enrich_existing_albums = False
    cfg.vision.auto_clean_contact_sheets = True
    cfg.vision.enable_blur_prefilter = False
    cfg.vision.max_retries = 1
    cfg.vision.low_confidence_threshold = 0.5
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-key")

    thumb_path = Path(cfg.paths.thumbnails_dir) / "FB_1.jpg"
    Image.new("RGB", (96, 96), color=(60, 140, 200)).save(thumb_path, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="FB_1",
                    dedup_key="D_FB_1",
                    thumbnail_url="https://lh3/fb1",
                    is_owned=True,
                )
            ]
        )
        db.update_photo_thumb_and_hash("FB_1", str(thumb_path), "00ff00ff00ff00ff", 120.0)

    class _FallbackModels:
        def generate_content(self, *, model, contents, config):
            if model == cfg.vision.model:
                raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
            resp = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Kıyı yürüyüşü ve kayalıklar",
                        theme="Sahil Yürüyüşü",
                        tags=["sahil", "deniz"],
                        suggested_album="Sahil Yürüyüşleri",
                        confidence=0.91,
                    )
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    run_analyze(cfg, genai_client=SimpleNamespace(models=_FallbackModels()))

    # Contact sheet temporary file must be auto-deleted
    assert list(Path(cfg.paths.contact_sheets_dir).glob("*.jpg")) == []

    with Database(cfg.paths.db_path) as db:
        row = db.conn.execute(
            "SELECT model_used FROM vision_analyses WHERE media_key='FB_1'"
        ).fetchone()
        assert row["model_used"] == f"{cfg.vision.fallback_model}:grid"
        usage = db.get_api_usage_summary(hours=24)
        assert any(u["phase"] == "analyze" and u["fallbacks"] >= 1 for u in usage)


def test_sliding_window_burst_and_video_normalization(tmp_path: Path) -> None:
    # Two identical hashes within 60s -> same burst; third at +500s -> separate group
    entries = [
        ("K1", "ffffffffffffffff", 1_000_000, 100.0, False),
        ("K2", "ffffffffffffffff", 1_060_000, 150.0, False),
        ("K3", "ffffffffffffffff", 1_560_000, 90.0, False),
    ]
    groups = assign_burst_groups(entries, max_distance=5, max_time_gap_seconds=180.0)
    assert groups["K1"][0] == groups["K2"][0]
    assert groups["K2"][1] is True  # higher sharpness
    assert groups["K3"][0] != groups["K1"][0]

    cfg = _make_cfg(tmp_path)
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="LEGACY_VID",
                    dedup_key="D_LV1",
                    thumbnail_url="https://lh3/lv1",
                    video_duration=12000,
                    is_owned=True,
                )
            ]
        )
        stats = db.backfill_photo_metadata(skip_videos=True)
        assert stats["videos_normalized"] == 1
        row = db.conn.execute(
            "SELECT status FROM photos WHERE media_key='LEGACY_VID'"
        ).fetchone()
        assert row["status"] == "skipped_video"


def test_medoid_diversity_sampling_and_user_feedback_loop(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.clustering.min_album_size = 5
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.enable_borderline_judge = False
    cfg.clustering.enable_session_smoothing = False
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-key")

    # Medoid sampling picks central vector summaries instead of arbitrary first 4 outliers
    vecs = {
        "M0": _unit([0.0, 1.0, 0.0, 0.0]),  # outlier first item
        "M1": _unit([1.0, 0.0, 0.0, 0.0]),
        "M2": _unit([0.99, 0.05, 0.0, 0.0]),
        "M3": _unit([0.98, 0.08, 0.0, 0.0]),
        "M4": _unit([0.97, -0.05, 0.0, 0.0]),
    }
    member_rows = [
        {"media_key": f"M{i}", "visual_summary": f"Summary {i}", "taken_at_ms": 1000 + i * 100}
        for i in range(5)
    ]
    picked = _select_representative_summaries(member_rows, vectors_by_key=vecs, max_samples=4)
    assert "Summary 1" in picked and "Summary 2" in picked

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_COFFEE",
                    title="Kahve ve Mekanlar",
                    url="https://photos.google.com/album/ALB_COFFEE",
                    item_count=10,
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_WORK",
                    title="Kampüs ve Çalışma",
                    url="https://photos.google.com/album/ALB_WORK",
                    item_count=10,
                    is_shared=False,
                ),
            ]
        )
        db.update_album_centroid(
            "ALB_COFFEE",
            pack_vector(_unit([1.0, 0.0, 0.0, 0.0])),
            embedding_model=cfg.vision.embedding_model,
            embedding_dim=4,
        )
        db.update_album_centroid(
            "ALB_WORK",
            pack_vector(_unit([0.0, 1.0, 0.0, 0.0])),
            embedding_model=cfg.vision.embedding_model,
            embedding_dim=4,
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="UF_MOVE", dedup_key="D_U1", thumbnail_url="https://lh3/u1", is_owned=True),
                RpcLibraryItem(media_key="UF_EXCL", dedup_key="D_U2", thumbnail_url="https://lh3/u2", is_owned=True),
            ]
        )
        with db.conn:
            db.conn.execute("UPDATE photos SET status = 'analyzed'")
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "UF_MOVE",
                    "visual_summary": "Kütüphanede kahve bardağı",
                    "theme": "Çalışma",
                    "tags": ["kahve", "ders"],
                    "suggested_album": "Kampüs ve Çalışma",
                    "is_noise": False,
                    "confidence": 0.9,
                    "model_used": "fake",
                },
                {
                    "media_key": "UF_EXCL",
                    "visual_summary": "Masa notu",
                    "theme": "Kahve",
                    "tags": ["kahve"],
                    "suggested_album": "Kahve",
                    "is_noise": False,
                    "confidence": 0.9,
                    "model_used": "fake",
                },
            ]
        )
        db.update_photo_embeddings_batch(
            [
                (pack_vector(_unit([1.0, 0.0, 0.0, 0.0])), "UF_MOVE"),
                (pack_vector(_unit([1.0, 0.0, 0.0, 0.0])), "UF_EXCL"),
            ],
            embedding_model=cfg.vision.embedding_model,
            embedding_dim=4,
        )

    # Initial plan puts both toward ALB_COFFEE
    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=lambda **kw: SimpleNamespace(
                parsed=ClusterNamingResponse(proposals=[]),
                text='{"proposals": []}',
            )
        )
    )
    doc1 = run_plan(cfg, genai_client=fake_client)
    by_k1 = {a.media_key: a for a in doc1.actions}
    assert by_k1["UF_MOVE"].target_album_key == "ALB_COFFEE"

    # Simulate user moving UF_MOVE -> ALB_WORK and excluding UF_EXCL in Preview
    edited_doc = doc1.model_copy(
        update={
            "actions": [
                PlanActionItem(
                    media_key="UF_MOVE",
                    dedup_key="D_U1",
                    action_type="add_to_existing",
                    target_album_title="Kampüs ve Çalışma",
                    target_album_key="ALB_WORK",
                    reason="Önizlemede manuel atandı",
                ),
                PlanActionItem(
                    media_key="UF_EXCL",
                    dedup_key="D_U2",
                    action_type="skip",
                    target_album_title=None,
                    target_album_key=None,
                    reason="Önizlemede çıkarıldı",
                ),
            ]
        }
    )
    save_edited_plan_payload(
        edited_doc.model_dump_json().encode("utf-8"),
        config=cfg,
        plan_path=Path(cfg.paths.plan_path),
    )

    # Next plan must honor user feedback automatically!
    doc2 = run_plan(cfg, genai_client=fake_client)
    by_k2 = {a.media_key: a for a in doc2.actions}
    assert by_k2["UF_MOVE"].target_album_key == "ALB_WORK"
    assert by_k2["UF_EXCL"].action_type == "skip"

    with Database(cfg.paths.db_path) as db:
        for title in ("Coffee", "Work", "Coffee"):
            db.record_user_feedback_batch([("UF_MOVE", "prefer_album", None, title)])
            if title == "Work":
                db.record_user_feedback_batch([("UF_MOVE", "reject_album", None, "Coffee")])
        preferred, rejected, excluded = db.get_user_feedback_maps()
        assert preferred["UF_MOVE"][1] == "Coffee" and "coffee" not in rejected["UF_MOVE"]
        assert "UF_EXCL" in excluded
        blob = pack_vector(_unit([1.0, 0.0, 0.0, 0.0]))
        db.update_photo_embeddings_batch([(blob, "UF_MOVE")], embedding_model="stable", embedding_dim=4)
        with db.conn:
            db.conn.execute("UPDATE photos SET status='organized' WHERE media_key='UF_MOVE'")
        assert db.organized_feedback_vectors("stable", 4) == {"UF_MOVE": blob}
        assert not db.organized_feedback_vectors("stable", 3)
        assert not db.organized_feedback_vectors("other", 4)
        with db.conn:
            db.conn.execute("UPDATE photos SET status='sensitive_excluded' WHERE media_key='UF_MOVE'")
        assert not db.organized_feedback_vectors("stable", 4)


def test_estimate_setup_selective_execute_backup_compare_and_preview_pro(
    tmp_path: Path, monkeypatch
) -> None:
    cfg = _make_cfg(tmp_path)
    cfg_path = tmp_path / "config.yaml"
    env_path = tmp_path / ".env"
    cfg_path.write_text(yaml.safe_dump(cfg.model_dump(), sort_keys=False), encoding="utf-8")

    # Setup wizard (non-interactive)
    setup_res = run_setup(
        config_path=cfg_path,
        env_path=env_path,
        api_key="AIzaDummySetupKey123",
        language="en",
        embedding_provider="local_tfidf",
        skip_videos=True,
        non_interactive=True,
    )
    assert setup_res["language"] == "en"
    assert setup_res["embedding_provider"] == "local_tfidf"
    assert setup_res["api_key_ready"] is True
    assert "GEMINI_API_KEY=AIzaDummySetupKey123" in env_path.read_text(encoding="utf-8")

    # Estimate offline
    e_thumb1 = Path(cfg.paths.thumbnails_dir) / "E1.jpg"
    e_thumb2 = Path(cfg.paths.thumbnails_dir) / "E2.jpg"
    Image.new("RGB", (32, 32), color=(50, 100, 150)).save(e_thumb1, format="JPEG")
    Image.new("RGB", (32, 32), color=(50, 100, 150)).save(e_thumb2, format="JPEG")
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="E1", dedup_key="D_E1", thumbnail_url="https://lh3/e1", is_owned=True),
                RpcLibraryItem(media_key="E2", dedup_key="D_E2", thumbnail_url="https://lh3/e2", is_owned=True),
            ]
        )
        db.update_photo_thumb_and_hash("E1", str(e_thumb1), "aaaa", 100.0)
        db.update_photo_thumb_and_hash("E2", str(e_thumb2), "bbbb", 100.0)
        with db.conn:
            db.conn.execute("UPDATE photos SET file_name='Screenshot_1.png' WHERE media_key='E1'")
    est = run_estimate(cfg)
    assert est["prefilter_free"] == 1
    assert est["vision_needed"] == 1
    assert est["vision_api_calls"] == 1
    local = cfg.model_copy(deep=True)
    local.vision.provider = "ollama"
    local.vision.embedding_provider = "gemini"
    local_est = run_estimate(local)
    assert local_est["cloud_vision_calls"] == 0
    assert local_est["embedding_provider"] == "local_tfidf"
    with Database(cfg.paths.db_path) as db, db.conn:
        db.conn.execute("UPDATE photos SET file_name='passport.png' WHERE media_key='E2'")
    assert run_estimate(cfg)["vision_needed"] == 0

    # Preview Pro HTML features + /api/status
    plan_a_path = Path(cfg.paths.plan_path)
    doc_a = PlanDocument(
        plan_run_id="plan_a",
        generated_at="2026-12-09T12:00:00Z",
        total_photos=2,
        actions=[
            PlanActionItem(
                media_key="E1",
                dedup_key="D_E1",
                action_type="create_and_add",
                target_album_title="Alpha Album",
                similarity_score=0.81,
                reason="LLM Hakem onaylı",
            ),
            PlanActionItem(
                media_key="E2",
                dedup_key="D_E2",
                action_type="create_and_add",
                target_album_title="Beta Album",
                similarity_score=0.95,
                reason="Yüksek güven",
            ),
        ],
    )
    plan_a_path.write_text(doc_a.model_dump_json(indent=2), encoding="utf-8")

    with Database(cfg.paths.db_path) as db:
        html_out = generate_plan_preview_html(
            doc_a, db, Path(cfg.paths.plan_preview_path), language="tr", serve_mode=True
        )
    html_txt = html_out.read_text(encoding="utf-8")
    assert "toggle-low-sim" in html_txt
    assert "toggle-judge" in html_txt
    assert "shortcuts-modal" in html_txt
    assert "group-avg-sim" in html_txt

    server, _, _ = create_preview_http_server(cfg, plan_path=plan_a_path, port=0)
    port = int(server.server_address[1])
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as r:
            body = json.loads(r.read().decode("utf-8"))
            assert body["ok"] is True
            assert body["stats"]["total_photos"] == 2
    finally:
        server.shutdown()
        server.server_close()
        th.join(timeout=2)

    # Compare plans
    plan_b_path = tmp_path / "plan_b.json"
    doc_b = doc_a.model_copy(
        update={
            "plan_run_id": "plan_b",
            "actions": [
                doc_a.actions[0],
                doc_a.actions[1].model_copy(
                    update={"action_type": "unassigned_review", "target_album_title": None}
                ),
            ],
        }
    )
    plan_b_path.write_text(doc_b.model_dump_json(indent=2), encoding="utf-8")
    cmp_res = compare_plan_files(plan_a_path, plan_b_path)
    assert cmp_res["plan_a"]["writable"] == 2
    assert cmp_res["plan_b"]["unassigned_review"] == 1

    # Selective execute (--only-album "Alpha Album") + rolling DB backup
    called_albums: list[str] = []

    class _FakeExecRpc:
        async def create_album(self, title):
            called_albums.append(title)
            return "NEW_ALB_ALPHA"

        async def add_items_to_album(self, media_keys, album_key):
            return {"added": len(media_keys)}

    exec_res = asyncio.run(
        run_execute(
            cfg,
            plan_path=plan_a_path,
            execute=True,
            only_albums=["Alpha Album"],
            jitter_range=(0.0, 0.0),
            rpc_client=_FakeExecRpc(),
        )
    )
    assert exec_res["organized"] == 1
    assert called_albums == ["Alpha Album"]
    backups = list((Path(cfg.paths.db_path).parent / "backups").glob("organizer_*.db"))
    assert len(backups) == 1

    # CLI compare-plans & estimate smoke
    runner = CliRunner()
    res_cmp = runner.invoke(cli_main.app, ["compare-plans", str(plan_a_path), str(plan_b_path)])
    assert res_cmp.exit_code == 0, res_cmp.output
    res_est = runner.invoke(cli_main.app, ["estimate", "--config", str(cfg_path)])
    assert res_est.exit_code == 0, res_est.output

    # create_sqlite_backup prunes beyond keep=2
    bak_dir = tmp_path / "baks_prune"
    for i in range(3):
        p = bak_dir / f"organizer_2026010{i}_000000.db"
        bak_dir.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"old")
    create_sqlite_backup(Path(cfg.paths.db_path), bak_dir, keep=2)
    assert len(list(bak_dir.glob("organizer_*.db"))) == 2
