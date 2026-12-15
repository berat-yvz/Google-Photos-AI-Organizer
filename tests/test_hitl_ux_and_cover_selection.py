"""Offline tests for WP-3.4: Guided Triage UX, Top-3 shared popover, XAI breakdown, Auto-Draft, feedback_count & cover selection."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.cluster_planner import select_album_cover
from src.config import AppConfig
from src.database import Database
from src.embeddings import normalize_vector
from src.models import PlanActionItem, PlanDocument, RpcLibraryItem
from src.preview_report import generate_plan_preview_html, save_edited_plan_payload


def _make_cfg(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    return cfg


def test_select_album_cover_prefers_sharp_favorite_camera_landscape_photo() -> None:
    v_center = normalize_vector(np.array([1.0, 0.0, 0.0], dtype=np.float32))
    v_edge = normalize_vector(np.array([0.4, 0.9, 0.0], dtype=np.float32))

    rows = [
        {
            "media_key": "VID_BLUR",
            "is_video": 1,
            "is_favorite": 0,
            "source_hint": "whatsapp",
            "sharpness_score": 20.0,
            "res_width": 600,
            "res_height": 1200,
        },
        {
            "media_key": "HERO_CAM",
            "is_video": 0,
            "is_favorite": 1,
            "source_hint": "camera",
            "sharpness_score": 480.0,
            "res_width": 4000,
            "res_height": 2667,  # 1.50 landscape
        },
        {
            "media_key": "PLAIN_SHOT",
            "is_video": 0,
            "is_favorite": 0,
            "source_hint": "other",
            "sharpness_score": 150.0,
            "res_width": 1080,
            "res_height": 1920,
        },
    ]
    vecs = {"VID_BLUR": v_edge, "HERO_CAM": v_center, "PLAIN_SHOT": v_center}
    assert select_album_cover(rows, vectors_by_key=vecs) == "HERO_CAM"


def test_preview_html_embeds_guided_triage_top3_xai_pending_micro_and_wcag(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    with Database(Path(cfg.paths.db_path)) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="MK1",
                    dedup_key="DK1",
                    thumbnail_url="https://lh3.googleusercontent.com/MK1",
                )
            ],
            status_override_map={"MK1": "planned"},
        )
        db.replace_pending_micro_clusters(
            "run_wp34",
            [
                {
                    "cluster_sig": "sig_1",
                    "archetype": "ongoing_theme",
                    "primary_domain": "food",
                    "suggested_title": "Kahve Molaları",
                    "member_keys": ["MK1", "MK2", "MK3"],
                    "member_count": 3,
                    "target_min_size": 18,
                    "centroid_blob": None,
                }
            ],
        )

        doc = PlanDocument(
            plan_run_id="run_wp34",
            generated_at=datetime.now(UTC).isoformat(),
            total_photos=1,
            actions=[
                PlanActionItem(
                    media_key="MK1",
                    dedup_key="DK1",
                    action_type="add_to_existing",
                    target_album_title="Doğa Yürüyüşleri",
                    target_album_key="ALB1",
                    similarity_score=0.91,
                    reason="Mevcut albüm eşleşmesi (ABTT+CSLS yüksek güven)",
                    archetype="ongoing_theme",
                    score_breakdown={"raw_cosine": 0.91, "csls": 0.24, "vision_confidence": 0.95},
                    candidate_albums=[
                        {"title": "Doğa Yürüyüşleri", "album_key": "ALB1", "score": 0.91},
                        {"title": "Orman Patikaları", "album_key": "ALB2", "score": 0.84},
                    ],
                )
            ],
        )
        out_html = generate_plan_preview_html(
            doc,
            db,
            Path(cfg.paths.plan_preview_path),
            language="tr",
            serve_mode=True,
            csrf_token="tok_wp34",
            csp_nonce="nonce_wp34",
        )

    html = out_html.read_text(encoding="utf-8")
    # 3-Step Guided Triage + Pending micro-cluster pill
    assert 'id="guided-triage-bar"' in html
    assert 'data-triage="step1_new"' in html
    assert 'data-triage="step2_review"' in html
    assert 'data-triage="step3_summary"' in html
    assert "Kahve Molaları" in html
    # Shared single Top-3 popover + Auto-Draft recovery banner
    assert 'id="shared-album-popover"' in html
    assert 'id="sap-top3-wrap"' in html
    assert 'id="draft-recovery-banner"' in html
    # Embedded XAI score_breakdown and candidate_albums
    assert '"raw_cosine": 0.91' in html
    assert '"Orman Patikaları"' in html
    # Perceived performance + WCAG 2.2 AA
    assert 'decoding = "async"' in html
    assert 'fetchPriority = "high"' in html
    assert "content-visibility: auto" in html
    assert ":focus-visible" in html
    assert "scroll-padding-top: 72px" in html
    assert "forced-colors: active" in html
    assert 'role="grid"' in html


def test_save_edited_plan_payload_reports_feedback_count(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    plan_path = Path(cfg.paths.plan_path)
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    orig = PlanDocument(
        plan_run_id="run_fb",
        generated_at=datetime.now(UTC).isoformat(),
        total_photos=2,
        actions=[
            PlanActionItem(
                media_key="K1",
                dedup_key="D1",
                action_type="add_to_existing",
                target_album_title="Doğa",
                target_album_key="A1",
            ),
            PlanActionItem(
                media_key="K2",
                dedup_key="D2",
                action_type="add_to_existing",
                target_album_title="Doğa",
                target_album_key="A1",
            ),
        ],
    )
    plan_path.write_text(orig.model_dump_json(indent=2), encoding="utf-8")
    with Database(Path(cfg.paths.db_path)) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="K1", dedup_key="D1", thumbnail_url="https://lh3.googleusercontent.com/K1"),
                RpcLibraryItem(media_key="K2", dedup_key="D2", thumbnail_url="https://lh3.googleusercontent.com/K2"),
            ],
            status_override_map={"K1": "planned", "K2": "planned"},
        )

    # User moves K1 to "Şehir Sokakları" and excludes K2 -> feedback_count > 0!
    edited = orig.model_copy(
        update={
            "actions": [
                PlanActionItem(
                    media_key="K1",
                    dedup_key="D1",
                    action_type="create_and_add",
                    target_album_title="Şehir Sokakları",
                    target_album_key=None,
                ),
                PlanActionItem(
                    media_key="K2",
                    dedup_key="D2",
                    action_type="skip",
                    target_album_title=None,
                    target_album_key=None,
                ),
            ]
        }
    )
    res = save_edited_plan_payload(
        json.dumps(edited.model_dump()).encode("utf-8"),
        config=cfg,
        plan_path=plan_path,
    )
    assert res["feedback_count"] >= 2
