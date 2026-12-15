"""Regression tests for Phases 1-5: video exclusion, vectorized graph, providers, Preview 3.0 & CLIs."""

from __future__ import annotations

import asyncio
import json
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np
import pytest
import yaml
from PIL import Image
from typer.testing import CliRunner

import main as cli_main
from src.album_auditor import run_audit_albums
from src.auth_and_scraper import run_scan
from src.cluster_planner import run_plan
from src.clustering import _cluster_unmatched_vectors, build_multiview_similarity_matrix
from src.config import AppConfig
from src.database import Database
from src.embeddings import apply_abtt, pack_vector, unpack_vector
from src.maintenance import run_backfill_metadata, run_cleanup, run_doctor
from src.models import (
    ClusterNamingResponse,
    PlanActionItem,
    PlanDocument,
    RpcLibraryItem,
    TaxonomyBackfillItem,
    TaxonomyBackfillResponse,
)
from src.preview_report import (
    create_preview_http_server,
    generate_plan_preview_html,
    save_edited_plan_payload,
)
from src.safety import SafetyViolationError
from src.vision_analyzer import DailyQuotaExhaustedError, run_backfill_taxonomy


def _make_cfg(tmp_path: Path, *, language: str = "tr") -> AppConfig:
    cfg = AppConfig()
    cfg.browser.profile_dir = str(tmp_path / "chrome_profile")
    cfg.paths.db_path = str(tmp_path / "data" / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "data" / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "data" / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "data" / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "data" / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "data" / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "data" / "logs")
    cfg.vision.language = language
    cfg.vision.skip_in_albums = True
    cfg.vision.skip_videos = True
    cfg.ensure_directories()
    return cfg


def _unit(vals: list[float]) -> np.ndarray:
    arr = np.asarray(vals, dtype=np.float32)
    return (arr / max(float(np.linalg.norm(arr)), 1e-12)).astype(np.float32)


def test_skip_videos_across_scan_analyze_and_plan(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.scan.enable_geo_intelligence = False
    img_path = Path(cfg.paths.thumbnails_dir) / "IMG_1.jpg"
    Image.new("RGB", (64, 64), color=(80, 120, 160)).save(img_path, format="JPEG")

    class _FakeRpc:
        async def get_library_page(self, page_id=None, page_size=500, source="library"):
            return (
                [
                    RpcLibraryItem(
                        media_key="VID_1",
                        dedup_key="D_VID_1",
                        thumbnail_url="https://lh3/vid1",
                        video_duration=15000,
                        is_owned=True,
                    ),
                    RpcLibraryItem(
                        media_key="IMG_1",
                        dedup_key="D_IMG_1",
                        thumbnail_url="https://lh3/img1",
                        is_owned=True,
                    ),
                ],
                "",
                None,
            )

        async def get_batch_media_info(self, media_keys):
            return []

    monkeypatch.setenv("GEMINI_API_KEY", "dummy-key")

    stats = asyncio.run(run_scan(cfg, limit=10, sync_albums=False, rpc_client=_FakeRpc()))
    assert stats["skipped_video"] == 1
    assert stats["queued"] == 1

    with Database(cfg.paths.db_path) as db:
        v_row = db.conn.execute(
            "SELECT status, video_duration_ms, thumb_path FROM photos WHERE media_key='VID_1'"
        ).fetchone()
        assert v_row["status"] == "skipped_video"
        assert v_row["video_duration_ms"] == 15000
        assert v_row["thumb_path"] is None

        pending_skip = db.get_pending_photos_for_analysis(skip_videos=True)
        assert [r["media_key"] for r in pending_skip] == ["IMG_1"]

        # Even if a video somehow had an analysis row, skip_videos=True excludes it from planning
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "VID_1",
                    "visual_summary": "Video clip",
                    "theme": "Video",
                    "tags": ["clip"],
                    "suggested_album": "Clips",
                    "is_noise": False,
                    "confidence": 0.9,
                    "model_used": "fake",
                },
                {
                    "media_key": "IMG_1",
                    "visual_summary": "Dağ manzarası",
                    "theme": "Doğa",
                    "tags": ["doğa"],
                    "suggested_album": "Doğa",
                    "is_noise": False,
                    "confidence": 0.9,
                    "model_used": "fake",
                },
            ]
        )
        assert [r["media_key"] for r in db.get_analyzed_photos_for_planning(skip_videos=True)] == ["IMG_1"]
        assert {r["media_key"] for r in db.get_analyzed_photos_for_planning(skip_videos=False)} == {
            "VID_1",
            "IMG_1",
        }


def test_hdbscan_precomputed_and_multiview_scale_and_abtt_randomized_svd() -> None:
    rng = np.random.default_rng(42)

    # ABTT with >64 dims exercises randomized_svd cleanly
    p_mat = rng.normal(size=(150, 128)).astype(np.float32) + 2.5
    a_mat = rng.normal(size=(10, 128)).astype(np.float32) + 2.5
    p_abtt, a_abtt = apply_abtt(p_mat, a_mat, n_components=2)
    assert p_abtt.shape == (150, 128)
    assert a_abtt is not None and a_abtt.shape == (10, 128)
    assert np.allclose(np.linalg.norm(p_abtt, axis=1), 1.0, atol=1e-4)

    # Vectorized N=1500 multi-view similarity matrix benchmark & correctness
    vecs_1500 = rng.normal(size=(1500, 32)).astype(np.float32)
    vecs_1500 /= np.linalg.norm(vecs_1500, axis=1, keepdims=True)
    rows_1500 = [
        {
            "media_key": f"M_{i}",
            "mobility_state": "international_trip" if i < 20 else "home_base",
            "geo_city": "Viyana" if i < 10 else ("Prag" if i < 20 else "İstanbul"),
            "geo_country_code": "AT" if i < 10 else ("CZ" if i < 20 else "TR"),
            "geo_lat": 48.2082 if i < 10 else (50.0755 if i < 20 else 41.0082),
            "geo_lon": 16.3738 if i < 10 else (14.4378 if i < 20 else 28.9784),
        }
        for i in range(1500)
    ]
    moments = {f"M_{i}": "mom_0" for i in range(5)}
    trips = {f"M_{i}": "trip_vienna" for i in range(10)}
    people = {"M_0": {"p1", "p2"}, "M_1": {"p1", "p2"}}

    t0 = time.perf_counter()
    sim_1500, cl_1500 = build_multiview_similarity_matrix(
        vecs_1500,
        rows_1500,
        moment_id_by_media=moments,
        trip_id_by_media=trips,
        people_sets_by_media=people,
    )
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0
    assert bool(cl_1500[0, 12]) is True
    assert float(sim_1500[0, 12]) == pytest.approx(-1.0)
    assert bool(cl_1500[0, 1]) is False

    # HDBSCAN precomputed mode respects cannot_link across distant trip groups
    v_a = _unit([1.0, 0.0, 0.0, 0.0])
    v_b = _unit([0.98, 0.15, 0.0, 0.0])
    rows_small = [
        {
            "media_key": f"A_{i}",
            "mobility_state": "international_trip",
            "geo_city": "Viyana",
            "geo_country_code": "AT",
            "geo_lat": 48.2,
            "geo_lon": 16.37,
        }
        for i in range(5)
    ] + [
        {
            "media_key": f"B_{i}",
            "mobility_state": "international_trip",
            "geo_city": "Prag",
            "geo_country_code": "CZ",
            "geo_lat": 50.07,
            "geo_lon": 14.43,
        }
        for i in range(5)
    ]
    mat_small = np.stack([v_a] * 5 + [v_b] * 5)
    sim_small, cl_small = build_multiview_similarity_matrix(
        mat_small,
        rows_small,
        moment_id_by_media={},
        trip_id_by_media={},
        people_sets_by_media={},
    )
    labels = _cluster_unmatched_vectors(
        mat_small,
        algorithm="hdbscan",
        hdbscan_min_cluster_size=4,
        hdbscan_min_samples=2,
        sim_matrix=sim_small,
        rows=rows_small,
        cannot_link=cl_small,
    )
    assert set(labels[:5]).isdisjoint(set(labels[5:]))


def test_backfill_photo_metadata_and_taxonomy_backfill(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-key")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="BF_1",
                    dedup_key="D_BF_1",
                    thumbnail_url="https://lh3/bf1",
                    is_owned=True,
                ),
                RpcLibraryItem(
                    media_key="BF_2",
                    dedup_key="D_BF_2",
                    thumbnail_url="https://lh3/bf2",
                    is_owned=True,
                ),
            ]
        )
        # Simulate legacy DB rows that have file_name populated but NULL timestamps/source_hint
        with db.conn:
            db.conn.execute(
                "UPDATE photos SET file_name = 'IMG_20240512_143000.jpg', filename_parsed_ts_ms = NULL, taken_at_ms = NULL, source_hint = NULL WHERE media_key = 'BF_1'"
            )
            db.conn.execute(
                "UPDATE photos SET file_name = 'IMG-20240601-WA0005.jpg', filename_parsed_ts_ms = NULL, taken_at_ms = NULL, source_hint = NULL WHERE media_key = 'BF_2'"
            )
            db.conn.execute("UPDATE photos SET status = 'analyzed'")
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "BF_1",
                    "visual_summary": "Eiffel Kulesi önünde yürüyüş",
                    "theme": "Paris Gezisi",
                    "tags": ["paris", "seyahat"],
                    "suggested_album": "Paris Keşifleri",
                    "is_noise": False,
                    "confidence": 0.9,
                    "primary_domain": "other",
                    "social_context": "none",
                    "activity_label": "",
                    "model_used": "fake",
                }
            ]
        )

    from types import SimpleNamespace

    bf_stats = run_backfill_metadata(cfg)
    assert bf_stats["taken_at_recovered"] == 2
    assert bf_stats["source_hint_filled"] == 2
    assert bf_stats["remaining_missing_taken_at"] == 0

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            assert config.response_schema is TaxonomyBackfillResponse
            payload = TaxonomyBackfillResponse(
                items=[
                    TaxonomyBackfillItem(
                        media_key="BF_1",
                        primary_domain="travel",
                        social_context="friends_group",
                        activity_label="city_sightseeing",
                    )
                ]
            )
            return SimpleNamespace(text=payload.model_dump_json(), parsed=payload)

    fake_client = SimpleNamespace(models=FakeModels())
    tax_stats = run_backfill_taxonomy(cfg, genai_client=fake_client)
    assert tax_stats["updated"] == 1

    with Database(cfg.paths.db_path) as db:
        row = db.conn.execute(
            "SELECT primary_domain, social_context, activity_label FROM vision_analyses WHERE media_key='BF_1'"
        ).fetchone()
        assert row["primary_domain"] == "travel"
        assert row["social_context"] == "friends_group"
        assert row["activity_label"] == "city_sightseeing"


def test_embedding_provenance_invalidation_and_providers(tmp_path: Path, monkeypatch) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.clustering.min_album_size = 3
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.enable_borderline_judge = False
    cfg.clustering.enable_session_smoothing = False
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-key")

    with Database(cfg.paths.db_path) as db:
        items = []
        analyses = []
        blobs = []
        for i in range(4):
            mk = f"PRV_{i}"
            items.append(
                RpcLibraryItem(
                    media_key=mk,
                    dedup_key=f"D_{mk}",
                    thumbnail_url=f"https://lh3/{mk}",
                    is_owned=True,
                )
            )
            analyses.append(
                {
                    "media_key": mk,
                    "visual_summary": f"Kahve fincanı ve kruvasan kahvaltı masası {i}",
                    "theme": "Kahve ve Kahvaltı",
                    "tags": ["kahve", "kahvaltı"],
                    "suggested_album": "Kahve Keyfi",
                    "primary_domain": "food",
                    "activity_label": "coffee_break",
                    "is_noise": False,
                    "confidence": 0.9,
                    "model_used": "fake",
                }
            )
            blobs.append((pack_vector(_unit([1.0, 0.0, 0.0, 0.0])), mk))
        db.upsert_photos_batch(items)
        with db.conn:
            db.conn.execute("UPDATE photos SET status = 'analyzed'")
        db.save_vision_analyses_batch(analyses)
        db.update_photo_embeddings_batch(
            blobs,
            embedding_model="gemini-embedding-2-preview",
            embedding_dim=4,
        )

    from types import SimpleNamespace

    class _FakeNamingModels:
        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(proposals=[])
            return SimpleNamespace(text=resp.model_dump_json(), parsed=resp)

    fake_genai = SimpleNamespace(models=_FakeNamingModels())

    # 1. local_tfidf computes in-memory vectors cleanly & preserves Gemini blobs in SQLite
    doc_tfidf = run_plan(cfg, embedding_provider="local_tfidf", genai_client=fake_genai)
    assert doc_tfidf.total_photos == 4
    with Database(cfg.paths.db_path) as db:
        row = db.conn.execute(
            "SELECT embedding_model, embedding_dim, embedding_blob FROM vision_analyses WHERE media_key='PRV_0'"
        ).fetchone()
        assert row["embedding_model"] == "gemini-embedding-2-preview"
        assert row["embedding_dim"] == 4
        assert unpack_vector(row["embedding_blob"]).shape == (4,)

    # 2. ollama invalidates Gemini-cached vectors and stores ollama:bge-m3 provenance
    ollama_calls: list[list[str]] = []

    def _fake_urlopen(req, timeout=60.0):
        body = json.loads(req.data.decode("utf-8"))
        ollama_calls.append(body["input"])
        embs = [[0.0, 1.0, 0.0, 0.0, 0.0, 0.0] for _ in body["input"]]
        raw = json.dumps({"embeddings": embs}).encode("utf-8")

        class _Resp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return raw

        return _Resp()

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    doc_ollama = run_plan(cfg, embedding_provider="ollama", genai_client=fake_genai)
    assert doc_ollama.total_photos == 4
    assert len(ollama_calls) >= 1
    with Database(cfg.paths.db_path) as db:
        row = db.conn.execute(
            "SELECT embedding_model, embedding_dim FROM vision_analyses WHERE media_key='PRV_0'"
        ).fetchone()
        assert row["embedding_model"] == "ollama:bge-m3"
        assert row["embedding_dim"] == 6


def test_preview_en_i18n_multiselect_and_http_save_server(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path, language="en")
    thumb_file = Path(cfg.paths.thumbnails_dir) / "sample_prev.jpg"
    Image.new("RGB", (32, 32), color=(40, 180, 90)).save(thumb_file, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="PV_1",
                    dedup_key="D_PV_1",
                    thumbnail_url="https://lh3/pv1",
                    is_owned=True,
                )
            ]
        )
        db.update_photo_thumb_and_hash("PV_1", str(thumb_file), "abcd", None)

    doc = PlanDocument(
        plan_run_id="plan_srv_01",
        generated_at="2026-12-09T10:00:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="PV_1",
                dedup_key="D_PV_1",
                action_type="create_and_add",
                target_album_title="Coastal Walks",
                reason="Coastal scene",
            )
        ],
    )
    plan_path = Path(cfg.paths.plan_path)
    plan_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")

    html_out = Path(cfg.paths.plan_preview_path)
    with Database(cfg.paths.db_path) as db:
        generate_plan_preview_html(doc, db, html_out, language="en", serve_mode=True)
    html_text = html_out.read_text(encoding="utf-8")
    assert '<html lang="en">' in html_text
    assert 'const UI_LANG = "en";' in html_text
    assert "const SERVE_MODE = true;" in html_text
    assert "multi-select-bar" in html_text
    assert "save-server-btn" in html_text

    # Safety validation rejects date-containing new album title
    bad_doc = doc.model_copy(
        update={
            "actions": [
                doc.actions[0].model_copy(update={"target_album_title": "Yaz Tatili 2025"})
            ]
        }
    )
    with pytest.raises(SafetyViolationError):
        save_edited_plan_payload(bad_doc.model_dump_json().encode("utf-8"), config=cfg, plan_path=plan_path)

    # Start live loopback preview server and test GET + POST + path traversal protection
    server, _, _ = create_preview_http_server(cfg, plan_path=plan_path, port=0)
    port = int(server.server_address[1])
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            assert r.status == 200
            assert "Plan Preview" in r.read().decode("utf-8")

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/thumbs/sample_prev.jpg", timeout=5) as r:
            assert r.status == 200
            assert len(r.read()) > 10

        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/../config.yaml", timeout=5)
        assert exc_info.value.code == 404

        good_doc = doc.model_copy(
            update={
                "actions": [
                    doc.actions[0].model_copy(update={"target_album_title": "Aegean Trails"})
                ]
            }
        )
        post_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/save-plan",
            data=good_doc.model_dump_json().encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-CSRF-Token": server.csrf_token,
            },
            method="POST",
        )
        with urllib.request.urlopen(post_req, timeout=5) as r:
            body = json.loads(r.read().decode("utf-8"))
            assert body["ok"] is True

        saved = PlanDocument.model_validate_json(plan_path.read_text(encoding="utf-8"))
        assert saved.actions[0].target_album_title == "Aegean Trails"
    finally:
        server.shutdown()
        server.server_close()
        th.join(timeout=2)


def test_audit_apply_cleanup_doctor_and_cli_orchestrator(tmp_path: Path, monkeypatch) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg = _make_cfg(tmp_path)
    cfg_dict = cfg.model_dump()
    cfg_path.write_text(yaml.safe_dump(cfg_dict, sort_keys=False), encoding="utf-8")

    # Seed overlapping albums + organized/pending thumbs + contact sheets
    cs_dir = Path(cfg.paths.contact_sheets_dir)
    cs_dir.mkdir(parents=True, exist_ok=True)
    cs_file = cs_dir / "batch_0.jpg"
    cs_file.write_bytes(b"fake-contact-sheet")

    org_thumb = Path(cfg.paths.thumbnails_dir) / "org_1.jpg"
    org_thumb.write_bytes(b"org-thumb")
    pend_thumb = Path(cfg.paths.thumbnails_dir) / "pend_1.jpg"
    pend_thumb.write_bytes(b"pend-thumb")

    from src.models import RpcAlbum

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Viyana Seçmeler",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=50,
                    is_shared=False,
                ),
                RpcAlbum(
                    album_media_key="ALB_2",
                    title="viyana vlog",
                    url="https://photos.google.com/album/ALB_2",
                    item_count=10,
                    is_shared=False,
                ),
            ]
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="ORG_1", dedup_key="D_ORG_1", thumbnail_url="https://lh3/o1", is_owned=True),
                RpcLibraryItem(media_key="PEND_1", dedup_key="D_PEND_1", thumbnail_url="https://lh3/p1", is_owned=True),
            ]
        )
        db.update_photo_thumb_and_hash("ORG_1", str(org_thumb), "aaaa", None)
        db.update_photo_thumb_and_hash("PEND_1", str(pend_thumb), "bbbb", None)
        with db.conn:
            db.conn.execute("UPDATE photos SET status = 'organized' WHERE media_key = 'ORG_1'")

    run_audit_albums(cfg, apply_to_config=True, config_path=cfg_path)
    bak_path = Path(f"{cfg_path}.bak")
    assert bak_path.exists()
    updated_yaml = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert "viyana vlog" in updated_yaml["albums"]["blocklist_existing_albums"]
    assert updated_yaml["albums"]["canonical_album_map"]["viyana vlog"] == "Viyana Seçmeler"

    dry_cln = run_cleanup(cfg, delete_contact_sheets=True, delete_completed_thumbs=True, execute=False)
    assert dry_cln["contact_sheet_files"] == 1
    assert dry_cln["completed_thumb_files"] == 1
    assert cs_file.exists() and org_thumb.exists()

    exec_cln = run_cleanup(cfg, delete_contact_sheets=True, delete_completed_thumbs=True, execute=True)
    assert exec_cln["deleted_contact_sheets"] == 1
    assert exec_cln["deleted_completed_thumbs"] == 1
    assert not cs_file.exists()
    assert not org_thumb.exists()
    assert pend_thumb.exists()

    doc_report = run_doctor(cfg, config_path=cfg_path)
    assert doc_report["sqlite_integrity"] == "ok"
    assert doc_report["pending_count"] == 1

    # CLI orchestrator `run` invokes scan -> analyze -> plan and auto-falls back on RPD exhaustion
    call_log: list[str] = []

    async def _fake_scan(config, **kwargs):
        call_log.append(f"scan:{kwargs.get('limit')}:{kwargs.get('skip_videos')}")
        return {}

    def _fake_analyze(config, **kwargs):
        call_log.append(f"analyze:{kwargs.get('skip_videos')}")
        return {}

    def _fake_plan(config, **kwargs):
        only_cached = bool(kwargs.get("only_cached_embeddings"))
        call_log.append(f"plan:{kwargs.get('cluster_algorithm')}:{only_cached}")
        if not only_cached:
            raise DailyQuotaExhaustedError("RPD exhausted")
        return PlanDocument(
            plan_run_id="plan_cli_01",
            generated_at="2026-12-09T12:00:00Z",
            total_photos=0,
            actions=[],
        )

    monkeypatch.setattr(cli_main, "run_scan", _fake_scan)
    monkeypatch.setattr(cli_main, "run_analyze", _fake_analyze)
    monkeypatch.setattr(cli_main, "run_plan", _fake_plan)

    runner = CliRunner()
    res = runner.invoke(
        cli_main.app,
        ["run", "--limit", "50", "--config", str(cfg_path)],
    )
    assert res.exit_code == 0, res.output
    assert call_log == [
        "scan:50:None",
        "analyze:None",
        "plan:None:False",
        "plan:hdbscan:True",
    ]
