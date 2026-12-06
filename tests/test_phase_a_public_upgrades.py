"""Offline unit and integration tests for Phase A public-ready upgrades."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from src.album_auditor import audit_existing_albums
from src.auth_and_scraper import run_scan, run_sync_albums
from src.cluster_planner import run_plan
from src.config import AppConfig
from src.contact_sheet import compute_ui_flatness_ratio
from src.database import Database
from src.gphotos_rpc import parse_albums_page, parse_search_page
from src.models import (
    BorderlineJudgeResponse,
    BorderlineMatchDecision,
    ContactSheetResponse,
    GridCellAnalysis,
    RpcAlbum,
    RpcAlbumItem,
    RpcBulkMediaInfo,
    RpcLibraryItem,
)
from src.safety import (
    is_existing_album_eligible,
    is_noise_album_title,
    validate_thematic_album_title,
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


def test_single_event_titles_vs_holiday_exceptions_and_narrow_event_span() -> None:
    # Single-event titles blocked
    for title in ("YTÜ Kampüs Günü", "İstanbul Sahil & Buluşma Günü", "Bahar Haftası", "Kapadokya Hafta Sonu"):
        ok, _ = validate_thematic_album_title(title)
        assert ok is False, f"Expected '{title}' to be frozen"

    # Celebration / holiday exceptions preserved
    for title in ("Doğum Günü", "Anneler Günü", "Mezuniyet Günü", "Birthday Party", "Wedding Day"):
        ok, _ = validate_thematic_album_title(title)
        assert ok is True, f"Expected '{title}' to remain eligible"

    # Narrow-span old existing album (2-day trip 60 days ago, 15 items) -> frozen
    now_ms = int(time.time() * 1000)
    day_ms = 86_400_000
    assert (
        is_existing_album_eligible(
            "Eskişehir Gezisi",
            source="existing",
            item_count=15,
            start_ts_ms=now_ms - 62 * day_ms,
            end_ts_ms=now_ms - 60 * day_ms,
            exclude_narrow_event_albums=True,
            narrow_event_max_span_days=4.0,
            narrow_event_min_age_days=30.0,
            narrow_event_min_items=10,
            now_ts_ms=now_ms,
        )
        is False
    )

    # Multi-month ongoing thematic album (90-day span) -> stays eligible
    assert (
        is_existing_album_eligible(
            "Doğa Yürüyüşleri ve Kamp",
            source="existing",
            item_count=45,
            start_ts_ms=now_ms - 120 * day_ms,
            end_ts_ms=now_ms - 30 * day_ms,
            exclude_narrow_event_albums=True,
            now_ts_ms=now_ms,
        )
        is True
    )


def test_whatsapp_aspect_prefilter_catches_flat_ui_and_preserves_textured_camera_photo(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.enrich_existing_albums = False
    cfg.vision.enable_blur_prefilter = False

    # 1. Flat UI WhatsApp screenshot (945x2048 -> aspect 2.167, large solid background + small text bars)
    wa_ui_path = Path(cfg.paths.thumbnails_dir) / "wa_ui.jpg"
    ui_img = Image.new("RGB", (236, 512), (242, 245, 248))
    draw = ImageDraw.Draw(ui_img)
    for y in range(60, 420, 70):
        draw.rectangle([20, y, 200, y + 36], fill=(220, 238, 224))
    ui_img.save(wa_ui_path, format="JPEG", quality=95)
    assert compute_ui_flatness_ratio(wa_ui_path) >= 0.22

    # 2. Real 20:9 camera photo shared via WhatsApp (high pixel texture everywhere -> low flatness)
    wa_photo_path = Path(cfg.paths.thumbnails_dir) / "wa_cam.jpg"
    rng = np.random.default_rng(42)
    noisy_rgb = rng.integers(20, 235, size=(512, 236, 3), dtype=np.uint8)
    Image.fromarray(noisy_rgb, mode="RGB").save(wa_photo_path, format="JPEG", quality=95)
    assert compute_ui_flatness_ratio(wa_photo_path) < 0.15

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="WA_UI",
                    dedup_key="D_UI",
                    thumbnail_url="https://lh3/ui",
                    res_width=945,
                    res_height=2048,
                ),
                RpcLibraryItem(
                    media_key="WA_CAM",
                    dedup_key="D_CAM",
                    thumbnail_url="https://lh3/cam",
                    res_width=945,
                    res_height=2048,
                ),
            ]
        )
        db.update_photo_metadata_batch(
            [
                RpcBulkMediaInfo(media_key="WA_UI", file_name="IMG-20261205-WA0028.jpg"),
                RpcBulkMediaInfo(media_key="WA_CAM", file_name="IMG-20261205-WA0029.jpg"),
            ]
        )
        db.update_photo_thumb_and_hash("WA_UI", str(wa_ui_path), "1111222233334444")
        db.update_photo_thumb_and_hash("WA_CAM", str(wa_photo_path), "aaaa222233334444")

    seen_calls = 0

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            nonlocal seen_calls
            seen_calls += 1
            resp = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Sokak ve bina dokusu",
                        theme="Şehir Keşifleri",
                        tags=["sokak"],
                        suggested_album="Şehir ve Mimari Keşifleri",
                        confidence=0.92,
                    )
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    stats = run_analyze(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert seen_calls == 1
    assert stats["prefiltered_aspect"] == 1
    assert stats["gemini_analyzed"] == 1

    with Database(cfg.paths.db_path) as db:
        ui_va = db.conn.execute("SELECT model_used, noise_type FROM vision_analyses WHERE media_key='WA_UI'").fetchone()
        assert ui_va["model_used"] == "aspect_prefilter"
        assert ui_va["noise_type"] == "screenshot"

        cam_va = db.conn.execute("SELECT is_noise FROM vision_analyses WHERE media_key='WA_CAM'").fetchone()
        assert cam_va["is_noise"] == 0


def test_z5xsfc_timestamps_modified_delta_and_ezklib_server_noise_index(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.enrich_existing_albums = False

    albums_raw = [
        [
            [
                "ALB_1",
                ["https://lh3/cover"],
                None,
                None,
                None,
                None,
                ["ACT1"],
                {
                    "72930366": [
                        None,
                        "Doğa ve Kamp",
                        [None, None, None, None, 1_700_000_000, 1_700_010_000, 1_700_100_000, None, None, 1_710_000_000],
                        1,
                        False,
                    ]
                },
            ]
        ],
        None,
    ]
    parsed_albums, _ = parse_albums_page(albums_raw)
    assert parsed_albums[0].start_ts_ms == 1_700_010_000_000
    assert parsed_albums[0].end_ts_ms == 1_700_100_000_000
    assert parsed_albums[0].modified_ts_ms == 1_710_000_000_000

    search_raw = [
        [["MK_SRV", ["https://lh3/srv", 1080, 2400], 1_720_000_000_000, "D_SRV"]],
        None,
    ]
    s_items, s_next = parse_search_page(search_raw)
    assert s_next is None
    assert len(s_items) == 1 and s_items[0].media_key == "MK_SRV"

    # Delta sync must re-fetch if modified_ts_ms changes even when item_count stays 1
    mod_ts = 1_710_000_000_000
    fetched: list[str] = []

    class FakeRpc:
        async def get_all_albums(self):
            return [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Doğa ve Kamp",
                    item_count=1,
                    is_shared=False,
                    modified_ts_ms=mod_ts,
                )
            ]

        async def get_all_album_items(self, album_media_key: str, auth_key: str | None = None):
            fetched.append(album_media_key)
            return [RpcAlbumItem(album_item_media_key="IT1", dedup_key="D_A1", thumb_url="https://lh3/a1")]

        async def get_library_page(self, *, page_id=None, page_size=500, source="library"):
            return ([RpcLibraryItem(media_key="MK_SRV", dedup_key="D_SRV", thumbnail_url="https://lh3/srv")], None, None)

        async def get_batch_media_info(self, media_keys):
            return [RpcBulkMediaInfo(media_key=k, file_name="20261205_112233.jpg") for k in media_keys]

        async def search_library_keys(self, query: str, *, max_pages: int = 6):
            if query == "Screenshots":
                return {"MK_SRV"}, {"D_SRV"}
            return set(), set()

    rpc = FakeRpc()
    res_sync_1 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res_sync_1["albums_delta_skipped"] == 0

    sample_file = Path(cfg.paths.album_samples_dir) / "ALB_1_1.jpg"
    sample_file.write_bytes(b"jpg")
    with Database(cfg.paths.db_path) as db:
        db.update_album_sample_paths("ALB_1", {"D_A1": str(sample_file)})

    fetched.clear()
    res_sync_2 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res_sync_2["albums_delta_skipped"] == 1

    # Bump modified_ts_ms without changing item_count -> must NOT skip!
    mod_ts = 1_720_000_000_000
    fetched.clear()
    res_sync_3 = asyncio.run(run_sync_albums(cfg, rpc_client=rpc))
    assert res_sync_3["albums_delta_skipped"] == 0
    assert fetched == ["ALB_1"]

    # run_scan applies EzkLib server_noise_hint -> zero-token prefilter in run_analyze!
    asyncio.run(run_scan(cfg, limit=5, sync_albums=False, rpc_client=rpc))
    fake_thumb = Path(cfg.paths.thumbnails_dir) / "MK_SRV.jpg"
    Image.new("RGB", (64, 64), (10, 10, 10)).save(fake_thumb, format="JPEG")
    with Database(cfg.paths.db_path) as db:
        db.update_photo_thumb_and_hash("MK_SRV", str(fake_thumb), "1111111111111111")

    class MustNotCallVision:
        def generate_content(self, **kwargs):
            raise AssertionError("Server-indexed screenshot should not consume Gemini Vision quota")

    ana_stats = run_analyze(cfg, genai_client=SimpleNamespace(models=MustNotCallVision()))
    assert ana_stats["prefiltered_server_index"] == 1
    assert ana_stats["gemini_analyzed"] == 0


def test_noise_album_isolation_model_fallback_and_audit_albums(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.model = "gemini-3.5-flash-lite"
    cfg.vision.fallback_model = "gemma-4-31b-it"
    cfg.vision.text_model = "gemma-4-31b-it"
    cfg.vision.max_retries = 1
    cfg.vision.enrich_existing_albums = False
    cfg.clustering.min_album_size = 5

    assert is_noise_album_title("Ekran Görüntüleri") is True
    assert is_noise_album_title("Bulanık ve Hatalı Çekimler") is True
    assert is_noise_album_title("Doğa Yürüyüşleri ve Kamp") is False

    thumb = Path(cfg.paths.thumbnails_dir) / "p1.jpg"
    img = Image.new("RGB", (128, 128), (30, 80, 120))
    draw = ImageDraw.Draw(img)
    for x in range(10, 118, 12):
        draw.line([(x, 10), (x, 118)], fill=(255, 255, 255), width=2)
    img.save(thumb, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(album_media_key="ALB_NOISE", title="Ekran Görüntüleri", item_count=200),
                RpcAlbum(album_media_key="ALB_YTU_MAIN", title="Yıldız Teknik Üniversitesi", item_count=60),
                RpcAlbum(album_media_key="ALB_BOSNA", title="Bosna Hersek Gezisi", item_count=100),
                RpcAlbum(album_media_key="ALB_BOSNIA", title="Bosnia", item_count=20),
                RpcAlbum(album_media_key="ALB_FROZEN", title="Kampüs Günü", item_count=30),
            ]
        )
        # Semantic catalogs must exclude noise albums
        catalog_titles = [a["title"] for a in db.get_owned_albums_catalog()]
        assert "Ekran Görüntüleri" not in catalog_titles
        assert "Kampüs Günü" not in catalog_titles
        assert "Yıldız Teknik Üniversitesi" in catalog_titles

        db.upsert_photos_batch(
            [RpcLibraryItem(media_key="P1", dedup_key="D1", thumbnail_url="https://lh3/p1")]
        )
        db.update_photo_thumb_and_hash("P1", str(thumb), "abcdef0123456789")

    # 1. Vision 429 quota error on primary -> falls back to gemma-4-31b-it + schema-in-prompt JSON
    seen_models: list[str] = []

    class FallbackVisionModels:
        def generate_content(self, *, model, contents, config):
            seen_models.append(model)
            if model == "gemini-3.5-flash-lite":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: daily quota exceeded")
            if getattr(config, "response_schema", None) is not None:
                raise RuntimeError("400 INVALID_ARGUMENT: response_schema not supported")
            payload = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Ekran görüntüsü sohbet akışı",
                        theme="Ekran Görüntüleri",
                        tags=["sohbet"],
                        suggested_album="Ekran Görüntüleri",
                        is_noise=True,
                        noise_type="screenshot",
                        confidence=0.95,
                    )
                ]
            ).model_dump_json()
            return SimpleNamespace(parsed=None, text=f"```json\n{payload}\n```")

    run_analyze(cfg, genai_client=SimpleNamespace(models=FallbackVisionModels()))
    assert seen_models[:2] == ["gemini-3.5-flash-lite", "gemma-4-31b-it"]

    # Stage 1 still routes noise photos to existing 'Ekran Görüntüleri' album even though excluded from semantic catalog
    class FakeEmbedModels:
        def embed_content(self, *, model, contents, config):
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=[1.0, 0.0, 0.0, 0.0]) for _ in contents]
            )

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakeEmbedModels()))
    assert doc.actions[0].action_type == "add_to_existing"
    assert doc.actions[0].target_album_key == "ALB_NOISE"

    # Audit detects overlapping Bosna / Bosnia pair and frozen 'Kampüs Günü'
    audit = audit_existing_albums(cfg)
    assert any(a["title"] == "Ekran Görüntüleri" for a in audit["noise_albums"])
    assert any(a["title"] == "Kampüs Günü" for a in audit["frozen_albums"])
    assert audit["suggested_canonical_map"].get("Bosnia") == "Bosna Hersek Gezisi"
