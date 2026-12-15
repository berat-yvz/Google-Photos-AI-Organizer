"""Offline tests for similar-album analysis and cross-album photo rebalancing."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

from src.album_rebalancer import (
    analyze_similar_albums_and_reassignments,
    apply_rebalance_plan_updates,
)
from src.config import AppConfig
from src.database import Database
from src.embeddings import normalize_vector, pack_vector
from src.models import PlanActionItem, PlanDocument, RpcLibraryItem
from src.preview_report import create_preview_http_server
from src.safety import SafetyViolationError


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


def _seed_food_overlap_scenario(cfg: AppConfig) -> PlanDocument:
    """Seed two overlapping food albums where 2 photos are misplaced across them."""
    cafe_proto = normalize_vector(np.array([0.82, 0.55, 0.15, 0.05], dtype=np.float32))
    home_proto = normalize_vector(np.array([0.55, 0.82, 0.15, 0.05], dtype=np.float32))

    # 4 cafe photos + 1 misplaced home-cooking photo inside "Lezzet Durakları ve Cafeler"
    # 4 home-cooking photos + 1 misplaced cafe photo inside "Ev Yemekleri ve Mutfak Hazırlıkları"
    specs = [
        ("C1", "Lezzet Durakları ve Cafeler", cafe_proto, "Kafede latte ve kruvasan", ["kahve", "kafe", "yemek"]),
        ("C2", "Lezzet Durakları ve Cafeler", cafe_proto, "Restoranda akşam yemeği", ["restoran", "kafe", "yemek"]),
        ("C3", "Lezzet Durakları ve Cafeler", cafe_proto, "Butik kahvecide tatlı", ["kahve", "tatlı", "yemek"]),
        ("C4", "Lezzet Durakları ve Cafeler", cafe_proto, "Kafe masasında kahvaltı", ["kafe", "kahvaltı", "yemek"]),
        ("MIS_HOME", "Lezzet Durakları ve Cafeler", home_proto, "Ev mutfağında tencere yemeği hazırlığı", ["mutfak", "ev", "yemek"]),
        ("H1", "Ev Yemekleri ve Mutfak Hazırlıkları", home_proto, "Evde börek ve hamur açma", ["mutfak", "ev", "yemek"]),
        ("H2", "Ev Yemekleri ve Mutfak Hazırlıkları", home_proto, "Mutfak tezgahında salata hazırlığı", ["mutfak", "ev", "yemek"]),
        ("H3", "Ev Yemekleri ve Mutfak Hazırlıkları", home_proto, "Ev yapımı çorba tenceresi", ["mutfak", "ev", "yemek"]),
        ("H4", "Ev Yemekleri ve Mutfak Hazırlıkları", home_proto, "Fırından yeni çıkmış ev keki", ["mutfak", "ev", "yemek"]),
        ("MIS_CAFE", "Ev Yemekleri ve Mutfak Hazırlıkları", cafe_proto, "Kafede espresso ve pasta sunumu", ["kahve", "kafe", "yemek"]),
    ]

    with Database(Path(cfg.paths.db_path)) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key=mk,
                    dedup_key=f"D_{mk}",
                    thumbnail_url=f"https://lh3.googleusercontent.com/{mk}",
                )
                for mk, *_ in specs
            ],
            status_override_map={mk: "analyzed" for mk, *_ in specs},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": mk,
                    "visual_summary": summary,
                    "theme": album,
                    "suggested_album": album,
                    "tags": tags,
                    "primary_domain": "food",
                    "social_context": "solo",
                    "activity_label": "yemek",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.92,
                    "model_used": "test",
                    "embedding_blob": pack_vector(vec),
                    "embedding_model": "gemini-embedding-001",
                    "embedding_dim": 4,
                }
                for mk, album, vec, summary, tags in specs
            ]
        )
        with db.write_transaction():
            db.conn.executemany(
                "UPDATE vision_analyses SET embedding_blob = ?, embedding_model = ?, embedding_dim = ? WHERE media_key = ?",
                [(pack_vector(vec), "gemini-embedding-001", 4, mk) for mk, _, vec, _, _ in specs],
            )

    doc = PlanDocument(
        plan_run_id="plan_food_test",
        generated_at="2026-01-01T00:00:00Z",
        total_photos=len(specs),
        actions=[
            PlanActionItem(
                media_key=mk,
                dedup_key=f"D_{mk}",
                action_type="create_and_add",
                target_album_title=album,
                target_album_key=None,
                similarity_score=0.80,
                reason="initial",
            )
            for mk, album, *_ in specs
        ],
    )
    plan_path = Path(cfg.paths.plan_path)
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    return doc


def test_detects_similar_food_albums_and_misplaced_photos(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    doc = _seed_food_overlap_scenario(cfg)

    with Database(Path(cfg.paths.db_path)) as db:
        report = analyze_similar_albums_and_reassignments(db, doc)

    assert report["analyzed_albums"] == 2
    assert len(report["similar_pairs"]) == 1
    pair = report["similar_pairs"][0]
    assert pair["same_domain"] is True
    assert pair["dominant_domain"] == "food"
    assert pair["centroid_sim"] > 0.80

    moves_by_key = {m["media_key"]: m for m in report["reassignments"]}
    assert set(moves_by_key.keys()) == {"MIS_HOME", "MIS_CAFE"}
    assert moves_by_key["MIS_HOME"]["to_album"] == "Ev Yemekleri ve Mutfak Hazırlıkları"
    assert moves_by_key["MIS_CAFE"]["to_album"] == "Lezzet Durakları ve Cafeler"
    assert moves_by_key["MIS_HOME"]["delta"] > 0.04


def test_apply_rebalance_moves_merges_and_records_feedback(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    _seed_food_overlap_scenario(cfg)
    plan_path = Path(cfg.paths.plan_path)

    res = apply_rebalance_plan_updates(
        cfg,
        plan_path=plan_path,
        moves=[
            {
                "media_key": "MIS_HOME",
                "to_album": "Ev Yemekleri ve Mutfak Hazırlıkları",
                "to_action_type": "create_and_add",
            }
        ],
    )
    assert res["ok"] is True
    assert res["moved_count"] == 1
    assert res["feedback_count"] == 1

    updated = PlanDocument.model_validate(json.loads(plan_path.read_text(encoding="utf-8")))
    by_key = {a.media_key: a for a in updated.actions}
    assert by_key["MIS_HOME"].target_album_title == "Ev Yemekleri ve Mutfak Hazırlıkları"

    # Now merge the two albums into one
    res_merge = apply_rebalance_plan_updates(
        cfg,
        plan_path=plan_path,
        merges=[
            {
                "source_album": "Ev Yemekleri ve Mutfak Hazırlıkları",
                "target_album": "Lezzet Durakları ve Cafeler",
                "target_action_type": "create_and_add",
            }
        ],
    )
    assert res_merge["merged_photo_count"] == 6
    merged_doc = PlanDocument.model_validate(json.loads(plan_path.read_text(encoding="utf-8")))
    assert all(a.target_album_title == "Lezzet Durakları ve Cafeler" for a in merged_doc.actions)


def test_apply_rebalance_rejects_date_banned_target_title(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    _seed_food_overlap_scenario(cfg)

    with pytest.raises(SafetyViolationError):
        apply_rebalance_plan_updates(
            cfg,
            plan_path=Path(cfg.paths.plan_path),
            moves=[
                {
                    "media_key": "MIS_HOME",
                    "to_album": "2025 Ev Yemekleri",
                    "to_action_type": "create_and_add",
                }
            ],
        )


def test_rebalance_http_endpoints_and_ui_markup(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    _seed_food_overlap_scenario(cfg)

    server, _, _ = create_preview_http_server(cfg, port=0, config_path=tmp_path / "config.yaml")
    csrf = server.csrf_token  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        base = f"http://127.0.0.1:{port}"

        with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert 'id="rebalance-btn"' in html
            assert 'id="rebalance-modal"' in html

        with urllib.request.urlopen(f"{base}/api/rebalance-analyze", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data["ok"] is True
            assert len(data["similar_pairs"]) == 1
            assert len(data["reassignments"]) == 2

        # POST without CSRF token must be rejected (403)
        bad_req = urllib.request.Request(
            f"{base}/api/rebalance-apply",
            data=json.dumps({"moves": data["reassignments"], "merges": []}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "Origin": base, "Sec-Fetch-Site": "same-origin"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 403

        # POST with valid CSRF applies moves cleanly
        ok_req = urllib.request.Request(
            f"{base}/api/rebalance-apply",
            data=json.dumps({"moves": data["reassignments"], "merges": []}).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Origin": base,
                "Sec-Fetch-Site": "same-origin",
                "X-CSRF-Token": csrf,
            },
        )
        with urllib.request.urlopen(ok_req, timeout=5) as resp:
            applied = json.loads(resp.read().decode("utf-8"))
            assert applied["ok"] is True
            assert applied["moved_count"] == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)
