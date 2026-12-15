"""Offline tests for Katman 2 interactive HTML preview report & run history."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from src.cluster_planner import pack_vector, run_plan
from src.config import AppConfig
from src.database import Database
from src.models import PlanActionItem, PlanDocument, RpcAlbum, RpcLibraryItem
from src.preview_report import build_preview_from_plan_file, generate_plan_preview_html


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


def test_generate_plan_preview_html_paths_escaping_and_groups(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    thumb_file = Path(cfg.paths.thumbnails_dir) / "sample_1.jpg"
    Image.new("RGB", (64, 64), (30, 140, 200)).save(thumb_file, format="JPEG")

    xss_summary = "Kahve fincanı </script><img src=x onerror=alert(1)> <!-- test"
    doc = PlanDocument(
        plan_run_id="plan_preview_01",
        generated_at="2026-12-06T20:00:00Z",
        total_photos=2,
        actions=[
            PlanActionItem(
                media_key="MK_1",
                dedup_key="DK_1",
                action_type="add_to_existing",
                target_album_title="Mutfak ve Kahve",
                target_album_key="ALB_1",
                similarity_score=0.912,
                reason="ABTT+CSLS eşleşmesi",
            ),
            PlanActionItem(
                media_key="MK_2",
                dedup_key="DK_2",
                action_type="unassigned_review",
                similarity_score=0.145,
                reason="Eşik altında kaldı",
            ),
        ],
    )

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="MK_1",
                    dedup_key="DK_1",
                    thumbnail_url="https://lh3/1",
                    location_name="Kadıköy",
                ),
                RpcLibraryItem(
                    media_key="MK_2",
                    dedup_key="DK_2",
                    thumbnail_url="https://lh3/2",
                    video_duration=8000,
                ),
            ]
        )
        db.update_photo_thumb_and_hash("MK_1", str(thumb_file), "abcd1234abcd1234")
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK_1",
                    "visual_summary": xss_summary,
                    "theme": "Mutfak",
                    "tags": ["kahve"],
                    "suggested_album": "Mutfak ve Kahve",
                    "matched_existing_album": "Mutfak ve Kahve",
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.96,
                    "model_used": "fake",
                }
            ]
        )

        out_html = Path(cfg.paths.plan_preview_path)
        result_path = generate_plan_preview_html(doc, db, out_html)

    assert result_path.exists()
    html_text = result_path.read_text(encoding="utf-8")

    # Relative POSIX path used and OWASP script-breakout characters are escaped inside embedded JSON
    assert "thumbs/sample_1.jpg" not in html_text
    assert "</script><img" not in html_text
    assert "\\u003c/script\\u003e" in html_text
    assert "getSafeExternalUrl(it.url || it.google_photos_url" in html_text

    match = re.search(r"const ITEMS = (\[.*?\]);", html_text, flags=re.DOTALL)
    assert match is not None
    parsed_items = json.loads(match.group(1))
    assert parsed_items[0]["visual_summary"] == xss_summary
    assert len(parsed_items) == 2
    assert parsed_items[0]["img_src"].startswith("data:image/jpeg;base64,")
    assert parsed_items[0]["included"] is True
    assert parsed_items[1]["is_video"] is True
    assert parsed_items[1]["included"] is False


def test_run_plan_auto_generates_sibling_html_preview(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.noise_policy = "separate_albums"

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key="ALB_1",
                    title="Doğa Yürüyüşleri",
                    url="https://photos.google.com/album/ALB_1",
                    item_count=5,
                    is_shared=False,
                )
            ]
        )
        vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        db.update_album_centroid("ALB_1", pack_vector(vec))
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="P1", dedup_key="D1", thumbnail_url="https://lh3/p1"),
            ]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "P1",
                    "visual_summary": "Orman patikası",
                    "theme": "Doğa",
                    "tags": ["orman"],
                    "suggested_album": "Doğa Yürüyüşleri",
                    "matched_existing_album": "Doğa Yürüyüşleri",
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "fake",
                }
            ]
        )
        db.update_photo_embeddings_batch([(pack_vector(vec), "P1")])

    custom_plan = tmp_path / "custom_plan.json"
    fake_client = SimpleNamespace(models=SimpleNamespace())
    run_plan(cfg, output_path=custom_plan, genai_client=fake_client)

    assert custom_plan.exists()
    sibling_html = tmp_path / "custom_plan.html"
    assert sibling_html.exists()
    assert "Doğa Yürüyüşleri" in sibling_html.read_text(encoding="utf-8")


def test_build_preview_from_plan_file_and_run_history(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)

    actions = [
        PlanActionItem(
            media_key="P1",
            dedup_key="D1",
            action_type="add_to_existing",
            target_album_title="Doğa",
            target_album_key="ALB_1",
        ),
        PlanActionItem(
            media_key="P2",
            dedup_key="D2",
            action_type="unassigned_review",
        ),
    ]
    doc = PlanDocument(
        plan_run_id="plan_hist_01",
        generated_at="2026-12-06T20:10:00Z",
        total_photos=2,
        actions=actions,
    )
    Path(cfg.paths.plan_path).write_text(doc.model_dump_json(indent=2), encoding="utf-8")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="P1", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="P2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            ]
        )
        db.replace_plan_actions("plan_hist_01", actions)
        db.mark_actions_completed(
            ["P1"],
            target_album_key="ALB_1",
            target_album_title="Doğa",
            dedup_map={"P1": "D1"},
        )
        history = db.get_completed_run_history(limit=5)
        assert len(history) == 1
        assert history[0]["plan_run_id"] == "plan_hist_01"
        assert history[0]["total_actions"] == 2
        assert history[0]["completed_actions"] == 1
        assert history[0]["pending_actions"] == 1
        assert history[0]["failed_actions"] == 0

    out_html = build_preview_from_plan_file(cfg)
    assert out_html == Path(cfg.paths.plan_preview_path).resolve()
    assert out_html.exists()
    assert "plan_hist_01" in out_html.read_text(encoding="utf-8")


def test_preview_html_includes_ux_controls_sidebar_undo_and_lightbox_nav(tmp_path: Path) -> None:
    import warnings

    preview_src_path = Path(__file__).resolve().parent.parent / "src" / "preview_report.py"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", SyntaxWarning)
        compile(preview_src_path.read_text(encoding="utf-8"), str(preview_src_path), "exec")
    assert [w for w in caught if issubclass(w.category, SyntaxWarning)] == []

    cfg = _make_test_config(tmp_path)
    doc = PlanDocument(
        plan_run_id="plan_ux_01",
        generated_at="2026-12-07T05:45:00Z",
        total_photos=2,
        actions=[
            PlanActionItem(
                media_key="UX_1",
                dedup_key="D_UX_1",
                action_type="create_and_add",
                target_album_title="Kapadokya Keşfi",
                archetype="travel_destination",
                similarity_score=0.91,
                reason="Gezi kümesi",
            ),
            PlanActionItem(
                media_key="UX_2",
                dedup_key="D_UX_2",
                action_type="unassigned_review",
                archetype="ongoing_theme",
                similarity_score=0.42,
                reason="Eşik altı",
            ),
        ],
    )

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="UX_1",
                    dedup_key="D_UX_1",
                    thumbnail_url="https://lh3/ux1",
                    location_name="Göreme",
                ),
                RpcLibraryItem(
                    media_key="UX_2",
                    dedup_key="D_UX_2",
                    thumbnail_url="https://lh3/ux2",
                ),
            ]
        )
        out_html = generate_plan_preview_html(doc, db, Path(cfg.paths.plan_preview_path))

    html_text = out_html.read_text(encoding="utf-8")
    for required_token in (
        "album-sidebar",
        "archetype-buttons",
        "sort-select",
        "density-select",
        "undo-btn",
        "theme-toggle",
        "PAGE_SIZE",
        "toast-container",
        "lb-prev",
        "lb-next",
    ):
        assert required_token in html_text

