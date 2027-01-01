"""Offline tests for Katman 2 interactive HTML preview report & run history."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from patchright.sync_api import Error as BrowserError
from patchright.sync_api import sync_playwright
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
        "triage-priority-btn",
        "releaseContainerImages",
        "lazyImgObserver",
    ):
        assert required_token in html_text


def test_priority_review_negative_silhouette_flag_without_auto_move(tmp_path: Path) -> None:
    import numpy as np

    from src.embeddings import pack_vector

    cfg = _make_test_config(tmp_path)
    # 2 albums: Album A near [1, 0, 0, 0], Album B near [0, 1, 0, 0], plus 1 outlier in A pointing to B
    vectors = {
        "A1": np.array([0.99, 0.05, 0.0, 0.0], dtype=np.float32),
        "A2": np.array([0.98, 0.02, 0.0, 0.0], dtype=np.float32),
        "A_OUT": np.array([0.05, 0.99, 0.0, 0.0], dtype=np.float32),  # closer to Album B!
        "B1": np.array([0.02, 0.99, 0.0, 0.0], dtype=np.float32),
        "B2": np.array([0.04, 0.98, 0.0, 0.0], dtype=np.float32),
        "B3": np.array([0.01, 0.99, 0.0, 0.0], dtype=np.float32),
    }
    actions = [
        PlanActionItem(
            media_key=mk,
            dedup_key=f"D_{mk}",
            action_type="create_and_add",
            target_album_title="Doğa Yürüyüşü" if mk.startswith("A") else "Deniz Kıyısı",
            similarity_score=0.88,
            reason="Küme",
        )
        for mk in vectors
    ]
    doc = PlanDocument(
        plan_run_id="plan_sil_test",
        generated_at="2026-12-15T20:00:00+00:00",
        total_photos=len(actions),
        actions=actions,
    )
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key=mk, dedup_key=f"D_{mk}", thumbnail_url=f"https://lh3/{mk}")
                for mk in vectors
            ]
        )
        for mk, vec in vectors.items():
            db.conn.execute(
                """
                INSERT OR REPLACE INTO vision_analyses
                    (media_key, visual_summary, theme, tags_json, suggested_album, confidence,
                     embedding_blob, embedding_model, embedding_dim, model_used)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mk,
                    "Test",
                    "Test",
                    '["test"]',
                    "Doğa Yürüyüşü",
                    0.9,
                    pack_vector(vec),
                    "test-embed",
                    int(vec.size),
                    "test",
                ),
            )
        db.conn.commit()

        out_html = generate_plan_preview_html(doc, db, Path(cfg.paths.plan_preview_path))

    html_text = out_html.read_text(encoding="utf-8")
    match = re.search(r"const ITEMS = (\[.*?\]);", html_text, flags=re.DOTALL)
    assert match is not None
    items = {it["media_key"]: it for it in json.loads(match.group(1))}

    # Outlier is flagged for Priority Review WITHOUT being auto-moved
    outlier = items["A_OUT"]
    assert outlier["priority_review"] is True
    assert outlier["silhouette_score"] is not None and outlier["silhouette_score"] < 0.0
    assert outlier["nearest_alt_album"] == "Deniz Kıyısı"
    assert outlier["review_alternatives"][0]["title"] == "Deniz Kıyısı"
    assert outlier["review_alternatives"][0]["gain"] > 0
    assert items["A1"]["review_alternatives"] == []
    assert outlier["target_album_title"] == "Doğa Yürüyüşü"
    assert outlier["action_type"] == "create_and_add"

    # Well-matched members are NOT flagged
    assert items["A1"]["priority_review"] is False
    assert items["B1"]["priority_review"] is False


def test_priority_review_lightbox_follows_sorted_cards(tmp_path: Path) -> None:
    doc = PlanDocument(plan_run_id="review", generated_at="2026-12-15", total_photos=0)
    path = tmp_path / "review.html"
    with Database(tmp_path / "catalog.db") as db:
        generate_plan_preview_html(doc, db, path, language="en")

    items = [
        {
            "media_key": key,
            "dedup_key": key,
            "visual_summary": caption,
            "action_type": "create_and_add",
            "target_album_title": "Trail walks",
            "silhouette_score": score,
            "review_alternatives": [{"title": "Mountain light", "gain": .22}],
            "priority_review": True,
            "included": True,
        }
        for key, caption, score in (
            ("light", "Forest path", -0.1),
            ("strong", "Rocky summit", -0.7),
        )
    ]
    html = path.read_text(encoding="utf-8")
    path.write_text(html.replace("const ITEMS = [];", f"const ITEMS = {json.dumps(items)};"), encoding="utf-8")

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except BrowserError as exc:
            if "distribution 'chrome' is not found" in str(exc):
                pytest.skip("System Chrome is required for the offline browser regression test")
            raise
        try:
            page = browser.new_page(offline=True)
            page.set_default_timeout(5000)
            page.goto(path.as_uri())
            page.locator("#triage-priority-btn").click()
            assert page.locator(".card-caption").all_text_contents() == ["Rocky summit", "Forest path"]
            page.locator(".photo-frame").first.click()
            image = page.locator("#lb-img")
            assert image.get_attribute("alt") == "Rocky summit"
            page.locator("#lb-next").click()
            assert image.get_attribute("alt") == "Forest path"
            page.locator("#lb-prev").click()
            assert image.get_attribute("alt") == "Rocky summit"
            page.locator(".review-move").click()
            assert not page.locator(".review-move").count()
            page.locator("#lb-close").click()
            assert page.locator(".photo-card").count() == 1
            page.locator("#undo-btn").click()
            assert page.locator(".photo-card").count() == 2
        finally:
            browser.close()


def test_compact_panel_pages_undo_and_lightbox(tmp_path):
    path = tmp_path / "large.html"
    doc = PlanDocument(
        plan_run_id="large", generated_at="2026-01-01", total_photos=4500,
        actions=[
            PlanActionItem(media_key=f"k{i}", dedup_key=f"d{i}", action_type="create_and_add",
                           target_album_title=f"Garden {i // 500}", reason="İz 🌿 </script> & <tag>")
            for i in range(4500)
        ],
    )
    with Database(tmp_path / "panel.db") as db:
        for i, color in ((0, "red"), (64, "green"), (4240, "blue")):
            thumb = tmp_path / f"thumb{i}.jpg"
            Image.new("RGB", (20, 20), color).save(thumb)
            db.upsert_photos_batch([RpcLibraryItem(media_key=f"k{i}", dedup_key=f"d{i}", thumbnail_url="")])
            with db.conn:
                db.conn.execute("UPDATE photos SET thumb_path=? WHERE media_key=?", (str(thumb), f"k{i}"))
        generate_plan_preview_html(doc, db, path, language="en")
        live = tmp_path / "live.html"
        generate_plan_preview_html(doc, db, live, serve_mode=True, csp_nonce="testnonce")
        served = live.read_text(encoding="utf-8")
        assert 'id="jpeg-' not in served and "thumb4240.jpg" in served
        assert 'nonce="testnonce" type="application/json"' in served
    html = path.read_text(encoding="utf-8")
    assert "</script> & <tag>" not in html and "k4499" in html
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome")
        except BrowserError as exc:
            if "distribution 'chrome' is not found" in str(exc):
                pytest.skip("Requires local Chrome")
            raise
        try:
            page = browser.new_page(offline=True)
            page.set_default_timeout(5000)
            page.goto(path.as_uri())
            assert page.locator("script.plan-rows").count() == 0
            assert page.locator("#jpeg-1").count() == 1
            image_src = page.locator("#jpeg-66").text_content()
            assert image_src.startswith("data:image/jpeg;base64,")
            page.locator("#folio-switch").click()
            assert page.locator(".photo-card").count() == 384
            page.locator(".sheet-pages").first.locator("button").last.click()
            assert page.locator(".album-title").all_text_contents() == ["Garden 8"]
            page.get_by_text("Browse pages", exact=True).click()
            page.locator("section .sheet-pages button").last.click()
            assert page.locator(".photo-card").count() == 240
            page.locator(".card-include-btn").first.click()
            assert page.locator(".photo-card.excluded").count() == 1
            page.locator("#undo-btn").click()
            assert page.locator(".photo-card.excluded").count() == 0
            page.locator(".photo-frame").first.click()
            assert page.locator("#lb-link").get_attribute("href").endswith("/k4240")
            assert page.locator("#lb-img").get_attribute("src") == image_src
            assert "İz 🌿 </script> & <tag>" in page.locator("#lightbox").text_content()
        finally:
            browser.close()


def test_large_silhouette_keeps_outlier_and_nearest_album(tmp_path):
    from src.preview_report import compute_plan_silhouette_scores

    actions = []
    with Database(tmp_path / "large.db") as db:
        from benchmarks.round2 import populate

        populate(db, 4002, 2, True)
        a, b = np.eye(2, dtype=np.float32)
        blobs = []
        for i in range(4002):
            key = f"m{i:06}"
            actions.append(PlanActionItem(media_key=key, dedup_key=key, action_type="create_and_add",
                                          target_album_title="A" if i < 2001 else "B"))
            blobs.append(((a if 0 < i < 2001 else b).tobytes(), key))
        db.update_photo_embeddings_batch(blobs)
        doc = PlanDocument(plan_run_id="s", generated_at="now", total_photos=len(actions), actions=actions)
        scores = compute_plan_silhouette_scores(doc, db)
        assert scores["m000000"] == (-1.0, "B")
        assert scores["m004001"] == (1.0, "A")
