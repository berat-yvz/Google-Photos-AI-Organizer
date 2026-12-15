"""Unit and offline integration tests for Phase 2 contact-sheet builder and Gemini Vision engine."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from google.genai import types
from PIL import Image, ImageDraw

from src.config import AppConfig
from src.contact_sheet import build_album_sample_sheet, build_contact_sheet, choose_grid_dimensions
from src.database import Database
from src.models import (
    AlbumEnrichmentBatchResponse,
    AlbumRowEnrichment,
    ContactSheetResponse,
    GridCellAnalysis,
    RpcAlbum,
    RpcAlbumItem,
    RpcBulkMediaInfo,
    RpcLibraryItem,
)
from src.safety import validate_thematic_album_title
from src.vision_analyzer import (
    is_unambiguous_screenshot_filename,
    run_analyze,
    sanitize_hint_text,
    sanitize_thematic_title,
)


def _create_test_jpg(path: Path, color: tuple[int, int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (384, 384), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 340, 340], outline=(255, 255, 255), width=6)
    img.save(path, format="JPEG")
    return path


def test_contact_sheet_and_album_sample_sheet_rendering(tmp_path: Path):
    items = [
        ("MK_1", _create_test_jpg(tmp_path / "1.jpg", (200, 60, 60)), False),
        ("MK_2", _create_test_jpg(tmp_path / "2.jpg", (60, 180, 90)), True),
        ("MK_3", _create_test_jpg(tmp_path / "3.jpg", (60, 90, 200)), False),
        ("MK_4", _create_test_jpg(tmp_path / "4.jpg", (200, 180, 40)), False),
    ]
    rows, cols = choose_grid_dimensions(len(items))
    assert (rows, cols) == (2, 2)

    sheet_path = tmp_path / "grid.jpg"
    coord_map = build_contact_sheet(items, sheet_path, rows=3, cols=3)
    assert coord_map == {"A1": "MK_1", "A2": "MK_2", "A3": "MK_3", "B1": "MK_4"}
    assert sheet_path.exists()
    with Image.open(sheet_path) as out:
        assert out.size == (3 * 384 + 4 * 8, 3 * (384 + 34) + 4 * 8)

    album_sheet = tmp_path / "albums.jpg"
    row_map = build_album_sample_sheet(
        [
            ("ALB1", "Kamp ve Doğa", [tmp_path / "1.jpg", tmp_path / "2.jpg"]),
            ("ALB2", "Şehir Gezileri", [tmp_path / "3.jpg"]),
        ],
        album_sheet,
    )
    assert row_map == {"R1": "ALB1", "R2": "ALB2"}
    assert album_sheet.exists()


def test_filename_prefilter_and_hint_and_title_sanitizers():
    assert is_unambiguous_screenshot_filename("Screenshot_20261206_112255.png") is True
    assert is_unambiguous_screenshot_filename("Ekran Görüntüsü (12).png") is True
    assert is_unambiguous_screenshot_filename("20261206_112255.jpg") is False
    assert is_unambiguous_screenshot_filename("IMG_4521.jpg") is False

    assert sanitize_hint_text("20261206_112255.jpg") == ""
    assert sanitize_hint_text("IMG_20250514.jpg") == ""
    assert sanitize_hint_text("Yıldız Teknik Üniversitesi") == "Yıldız Teknik Üniversitesi"

    cleaned = sanitize_thematic_title("Mayıs 2025 Doğa Gezisi", "Doğa")
    assert cleaned == "Doğa Gezisi"
    ok, _ = validate_thematic_album_title(cleaned)
    assert ok is True

    fallback = sanitize_thematic_title("Ocak 2026", "Kamp ve Doğa")
    assert fallback == "Kamp ve Doğa"


def test_google_genai_structured_config_compatibility():
    cfg1 = types.GenerateContentConfig(
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=ContactSheetResponse,
        media_resolution=types.MediaResolution.MEDIA_RESOLUTION_HIGH,
    )
    cfg2 = types.GenerateContentConfig(
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=AlbumEnrichmentBatchResponse,
        media_resolution=types.MediaResolution.MEDIA_RESOLUTION_MEDIUM,
    )
    assert cfg1.response_schema is ContactSheetResponse
    assert cfg2.response_schema is AlbumEnrichmentBatchResponse


def test_run_analyze_end_to_end_with_mocked_gemini(tmp_path: Path):
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.ensure_directories()

    s1 = _create_test_jpg(tmp_path / "album_samples" / "a1.jpg", (50, 120, 60))
    s2 = _create_test_jpg(tmp_path / "album_samples" / "a2.jpg", (80, 80, 160))

    t_screen = _create_test_jpg(tmp_path / "thumbs" / "MK_SCREEN.jpg", (240, 240, 240))
    t_in_alb = _create_test_jpg(tmp_path / "thumbs" / "MK_INALB.jpg", (10, 10, 10))
    t_lowconf = _create_test_jpg(tmp_path / "thumbs" / "MK_1_LOWCONF.jpg", (120, 100, 90))
    t_burst_rep = _create_test_jpg(tmp_path / "thumbs" / "MK_2_REP.jpg", (30, 150, 80))
    t_burst_dup = _create_test_jpg(tmp_path / "thumbs" / "MK_4_DUP.jpg", (32, 150, 80))
    t_date_bad = _create_test_jpg(tmp_path / "thumbs" / "MK_3_DATE.jpg", (70, 130, 210))

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(album_media_key="ALB_OWN_1", title="Kamp ve Doğa", item_count=10, is_shared=False),
                RpcAlbum(album_media_key="ALB_OWN_2", title="Üniversite Hayatı", item_count=8, is_shared=False),
                RpcAlbum(album_media_key="ALB_SHARED", title="Ortak Albüm", item_count=5, is_shared=True),
            ]
        )
        db.replace_album_photos(
            "ALB_OWN_1",
            [RpcAlbumItem(album_item_media_key="AI1", dedup_key="D_A1", thumb_url="https://lh3/a1")],
            sample_dedup_keys={"D_A1"},
            sample_paths={"D_A1": str(s1)},
        )
        db.replace_album_photos(
            "ALB_OWN_2",
            [RpcAlbumItem(album_item_media_key="AI2", dedup_key="D_A2", thumb_url="https://lh3/a2")],
            sample_dedup_keys={"D_A2"},
            sample_paths={"D_A2": str(s2)},
        )
        db.replace_album_photos(
            "ALB_SHARED",
            [RpcAlbumItem(album_item_media_key="AI3", dedup_key="D_S1", thumb_url="https://lh3/s1")],
        )

        albumed = db.get_all_albumed_dedup_keys()
        lib_items = [
            RpcLibraryItem(media_key="MK_SCREEN", dedup_key="D_SCR", thumbnail_url="https://lh3/scr"),
            RpcLibraryItem(media_key="MK_INALB", dedup_key="D_A1", thumbnail_url="https://lh3/ina"),
            RpcLibraryItem(media_key="MK_1_LOWCONF", dedup_key="D_LOW", thumbnail_url="https://lh3/low"),
            RpcLibraryItem(media_key="MK_2_REP", dedup_key="D_REP", thumbnail_url="https://lh3/rep", location_name="Bolu"),
            RpcLibraryItem(media_key="MK_4_DUP", dedup_key="D_DUP", thumbnail_url="https://lh3/dup", location_name="Bolu"),
            RpcLibraryItem(media_key="MK_3_DATE", dedup_key="D_DAT", thumbnail_url="https://lh3/dat"),
        ]
        db.upsert_photos_batch(lib_items, albumed_dedup_keys=albumed)
        db.update_photo_metadata_batch(
            [
                RpcBulkMediaInfo(media_key="MK_SCREEN", file_name="Screenshot_20261206_110000.png"),
                RpcBulkMediaInfo(media_key="MK_1_LOWCONF", file_name="20261206_112255.jpg"),
                RpcBulkMediaInfo(media_key="MK_2_REP", file_name="20261206_112300.jpg"),
                RpcBulkMediaInfo(media_key="MK_4_DUP", file_name="20261206_112301.jpg"),
                RpcBulkMediaInfo(media_key="MK_3_DATE", file_name="20261206_112305.jpg"),
            ]
        )
        for mk, tp in [
            ("MK_SCREEN", t_screen),
            ("MK_INALB", t_in_alb),
            ("MK_1_LOWCONF", t_lowconf),
            ("MK_2_REP", t_burst_rep),
            ("MK_4_DUP", t_burst_dup),
            ("MK_3_DATE", t_date_bad),
        ]:
            db.update_photo_thumb_and_hash(mk, str(tp), "abcdef0123456789")
        db.update_burst_groups(
            {
                "MK_2_REP": ("burst_MK_REP", True),
                "MK_4_DUP": ("burst_MK_REP", False),
            }
        )

    calls: list[str] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            schema = config.response_schema
            if schema is AlbumEnrichmentBatchResponse:
                calls.append("enrich")
                parsed = AlbumEnrichmentBatchResponse(
                    albums=[
                        AlbumRowEnrichment(
                            row_id="R1",
                            visual_themes=["kamp", "doğa"],
                            sample_summaries=["Ormanda çadır ve kamp ateşi"],
                            enriched_summary="Doğa yürüyüşü ve kamp etkinlikleri",
                        ),
                        AlbumRowEnrichment(
                            row_id="R2",
                            visual_themes=["üniversite", "kampüs"],
                            sample_summaries=["Kampüs bahçesinde öğrenciler"],
                            enriched_summary="Üniversite ve kampüs yaşamı",
                        ),
                    ]
                )
                return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json())

            prompt_text = "\n".join(c for c in contents if isinstance(c, str))
            if 'cell: "SINGLE"' in prompt_text:
                calls.append("single")
                parsed = ContactSheetResponse(
                    grid_evaluations=[
                        GridCellAnalysis(
                            cell="SINGLE",
                            visual_summary="Beyaz tahta üzerinde matematiksel formüller görünüyor",
                            theme="Akademik Notlar",
                            tags=["tahta", "ders", "formül"],
                            suggested_album="Tahta ve Slayt Çekimleri",
                            matched_existing_album="",
                            is_noise=True,
                            noise_type="slide_board",
                            confidence=0.91,
                        )
                    ]
                )
                return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json())

            calls.append("grid")
            parsed = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Belirsiz bulanık yazı yüzeyi",
                        theme="Belirsiz",
                        tags=["yazı"],
                        suggested_album="Genel Anılar",
                        matched_existing_album="",
                        is_noise=False,
                        noise_type="none",
                        confidence=0.45,
                    ),
                    GridCellAnalysis(
                        cell="A2",
                        visual_summary="Ormanlık alanda kamp çadırı ve doğa manzarası",
                        theme="Doğa ve Kamp",
                        tags=["kamp", "orman", "doğa"],
                        suggested_album="Doğa Yürüyüşleri ve Kamp",
                        matched_existing_album="Kamp ve Doğa",
                        is_noise=False,
                        noise_type="none",
                        confidence=0.92,
                    ),
                    GridCellAnalysis(
                        cell="B1",
                        visual_summary="Sahil yürüyüş yolunda gün batımı manzarası",
                        theme="Doğa",
                        tags=["sahil", "yürüyüş"],
                        suggested_album="Mayıs 2025 Doğa Gezisi",
                        matched_existing_album="",
                        is_noise=False,
                        noise_type="none",
                        confidence=0.88,
                    ),
                ]
            )
            return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json())

    fake_client = SimpleNamespace(models=FakeModels())
    summary = run_analyze(cfg, genai_client=fake_client)

    assert summary["enriched_albums"] == 2
    assert summary["prefiltered_screenshots"] == 1
    assert summary["gemini_analyzed"] == 3  # MK_LOWCONF, MK_REP, MK_DATE
    assert summary["low_conf_reverified"] == 1  # MK_LOWCONF re-verified singly
    assert summary["burst_inherited"] == 1  # MK_DUP inherited from MK_REP
    assert summary["noise_detected"] == 2  # MK_SCREEN + MK_LOWCONF
    assert calls == ["enrich", "grid", "single"]

    with Database(cfg.paths.db_path) as db:
        # Shared album must NOT be enriched
        shared_desc = db.conn.execute(
            "SELECT description_enriched FROM albums WHERE album_media_key='ALB_SHARED'"
        ).fetchone()["description_enriched"]
        assert shared_desc is None

        own1_desc = json.loads(
            db.conn.execute("SELECT description_enriched FROM albums WHERE album_media_key='ALB_OWN_1'").fetchone()[
                "description_enriched"
            ]
        )
        assert own1_desc["sample_summaries"] == ["Ormanda çadır ve kamp ateşi"]

        # MK_INALB must remain pending (skipped by skip_in_albums=True)
        assert (
            db.conn.execute("SELECT status FROM photos WHERE media_key='MK_INALB'").fetchone()["status"]
            == "pending"
        )

        # MK_1_LOWCONF re-verified to slide_board
        low_va = db.conn.execute("SELECT * FROM vision_analyses WHERE media_key='MK_1_LOWCONF'").fetchone()
        assert low_va["is_noise"] == 1
        assert low_va["noise_type"] == "slide_board"
        assert low_va["confidence"] == 0.91

        # MK_4_DUP inherited from MK_2_REP
        dup_va = db.conn.execute("SELECT * FROM vision_analyses WHERE media_key='MK_4_DUP'").fetchone()
        assert dup_va["matched_existing_album"] == "Kamp ve Doğa"
        assert str(dup_va["model_used"]).startswith("burst_inherit:")

        # MK_3_DATE title sanitized from "Mayıs 2025 Doğa Gezisi" -> "Doğa Gezisi"
        date_va = db.conn.execute("SELECT * FROM vision_analyses WHERE media_key='MK_3_DATE'").fetchone()
        assert date_va["suggested_album"] == "Doğa Gezisi"
        ok, _ = validate_thematic_album_title(date_va["suggested_album"])
        assert ok is True
