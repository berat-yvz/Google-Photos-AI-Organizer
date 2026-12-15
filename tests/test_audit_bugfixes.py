"""Regression tests for bugs identified and fixed during the full codebase audit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.backends.takeout_importer import TakeoutBackend
from src.cluster_planner import verify_cluster_title_faithfulness
from src.database import Database
from src.exporters import backup_sqlite_database, export_xmp_sidecars
from src.mcp_server import ReadOnlyMcpServer
from src.models import PlanActionItem, PlanDocument, RpcLibraryItem
from src.preview_report import generate_plan_preview_html


def test_country_toponym_grounding_uses_geo_country_name() -> None:
    rows = [
        {
            "media_key": f"AT{i}",
            "geo_city": "Salzburg" if i % 2 == 0 else "Innsbruck",
            "geo_country_name": "Avusturya",
            "location_name": "",
            "theme": "Dağ Manzarası",
            "suggested_album": "Avusturya Gezisi",
            "visual_summary": "Alp dağları ve tarihi sokaklar",
            "activity_label": "şehir gezisi",
            "primary_domain": "travel",
            "tags_json": '["dağ", "gezi"]',
        }
        for i in range(6)
    ]
    ok, reason = verify_cluster_title_faithfulness(
        "Avusturya Gezisi",
        rows,
        {"top_themes": ["Dağ Manzarası"], "top_suggested_albums": ["Avusturya Gezisi"]},
        arch_meta={"dominant_trip_country": "Avusturya"},
    )
    assert ok is True, reason


def test_db_queries_include_phash_quality_cols_fts_burst_and_completed_guard(tmp_path: Path) -> None:
    db_path = tmp_path / "audit.db"
    thumb = tmp_path / "t1.jpg"
    thumb.write_bytes(b"fake-jpg")

    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="M1",
                    dedup_key="D1",
                    thumbnail_url="https://lh3.googleusercontent.com/M1",
                    is_favorite=True,
                    res_width=4000,
                    res_height=3000,
                ),
                RpcLibraryItem(
                    media_key="M2",
                    dedup_key="D2",
                    thumbnail_url="https://lh3.googleusercontent.com/M2",
                ),
            ]
        )
        with db.write_transaction():
            db.conn.execute(
                "UPDATE photos SET thumb_path = ?, phash = ?, sharpness_score = ? WHERE media_key = 'M1'",
                (str(thumb), "abcdef0123456789", 142.5),
            )
            db.conn.execute(
                "UPDATE photos SET thumb_path = ?, phash = ?, sharpness_score = ? WHERE media_key = 'M2'",
                (str(thumb), "abcdef0123456788", 90.0),
            )
        db.update_burst_groups({"M1": ("B1", True), "M2": ("B1", False)})

        pending = db.get_pending_photos_for_analysis()
        assert len(pending) == 1
        assert pending[0]["phash"] == "abcdef0123456789"

        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "M1",
                    "visual_summary": "Kapadokya balon turu",
                    "theme": "Kapadokya",
                    "suggested_album": "Kapadokya Gezisi",
                    "tags": ["kapadokya", "balon"],
                    "primary_domain": "travel",
                    "social_context": "solo",
                    "activity_label": "balon izleme",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "gemini-3.5-flash-lite",
                }
            ]
        )
        propagated = db.propagate_burst_analyses()
        assert propagated == 1
        # Burst follower M2 must be searchable in FTS5 immediately
        hits = db.search_photos_fts("kapadokya")
        assert {h["media_key"] for h in hits} == {"M1", "M2"}

        analyzed = db.get_analyzed_photos_for_planning()
        by_key = {r["media_key"]: r for r in analyzed}
        assert by_key["M1"]["sharpness_score"] == pytest.approx(142.5)
        assert by_key["M1"]["is_favorite"] == 1
        assert by_key["M1"]["res_width"] == 4000

        # Completed plan_actions metadata must NOT be overwritten by a subsequent replace_plan_actions
        db.replace_plan_actions(
            "run_1",
            [
                PlanActionItem(
                    media_key="M1",
                    dedup_key="D1",
                    action_type="add_to_existing",
                    target_album_title="Eski Albüm",
                    target_album_key="ALB1",
                    similarity_score=0.91,
                    reason="ok",
                )
            ],
        )
        db.mark_actions_completed(["M1"], target_album_key="ALB1", target_album_title="Eski Albüm")
        db.replace_plan_actions(
            "run_2",
            [
                PlanActionItem(
                    media_key="M1",
                    dedup_key="D1",
                    action_type="create_and_add",
                    target_album_title="Yeni Albüm",
                    target_album_key=None,
                    similarity_score=0.50,
                    reason="replan",
                )
            ],
        )
        row = db.conn.execute(
            "SELECT plan_run_id, target_album_title, execution_status FROM plan_actions WHERE media_key = 'M1'"
        ).fetchone()
        assert row["plan_run_id"] == "run_1"
        assert row["target_album_title"] == "Eski Albüm"
        assert row["execution_status"] == "completed"


def test_backup_sqlite_rejects_same_path_and_xmp_sanitizes_filenames(tmp_path: Path) -> None:
    db_path = tmp_path / "live.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="MK:bad*key",
                    dedup_key="DMK",
                    thumbnail_url="https://lh3.googleusercontent.com/1",
                    file_name='IMG:2026?*<"bad">.jpg',
                )
            ],
            status_override_map={"MK:bad*key": "analyzed"},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK:bad*key",
                    "visual_summary": "Test summary",
                    "theme": "Test",
                    "suggested_album": "Test",
                    "tags": ["test"],
                    "primary_domain": "other",
                    "social_context": "none",
                    "activity_label": "",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.9,
                    "model_used": "test",
                }
            ]
        )
        xmp_dir = tmp_path / "xmp_out"
        res = export_xmp_sidecars(db, xmp_dir)
        assert res["exported_count"] == 1
        files = list(xmp_dir.glob("*.xmp"))
        assert len(files) == 1

    with pytest.raises(ValueError):
        backup_sqlite_database(db_path, db_path)
    assert db_path.exists()


def test_mcp_server_handles_quotes_and_non_dict_json(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.db"
    with Database(db_path):
        pass
    srv = ReadOnlyMcpServer(db_path)

    bad_req = srv.handle_request(["not", "an", "object"])
    assert bad_req is not None and bad_req["error"]["code"] == -32600

    bad_params = srv.handle_request({"id": 1, "method": "tools/call", "params": "invalid"})
    assert bad_params is not None and bad_params["error"]["code"] == -32602

    quoted = srv.handle_request(
        {"id": 2, "method": "tools/call", "params": {"name": "search_photos", "arguments": {"query": 'foo "bar" * baz'}}}
    )
    assert quoted is not None and quoted["result"]["isError"] is False


def test_takeout_importer_falls_back_from_null_island_geodataexif(tmp_path: Path) -> None:
    img = tmp_path / "IMG_001.jpg"
    img.write_bytes(b"\xff\xd8\xff\xd9")
    sidecar = tmp_path / "IMG_001.jpg.json"
    sidecar.write_text(
        json.dumps(
            {
                "photoTakenTime": {"timestamp": "1700000000"},
                "geoDataExif": {"latitude": 0.0, "longitude": 0.0},
                "geoData": {"latitude": 41.0082, "longitude": 28.9784},
            }
        ),
        encoding="utf-8",
    )
    items = TakeoutBackend(tmp_path).list_photos()
    assert len(items) == 1
    assert items[0].geo_lat == pytest.approx(41.0082)
    assert items[0].geo_lon == pytest.approx(28.9784)


def test_preview_html_single_pass_prevents_inline_js_template_injection(tmp_path: Path) -> None:
    db_path = tmp_path / "preview.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="INJ1",
                    dedup_key="DINJ1",
                    thumbnail_url="https://lh3.googleusercontent.com/INJ1",
                    file_name="__INLINE_JS__.jpg",
                )
            ],
            status_override_map={"INJ1": "analyzed"},
        )
        doc = PlanDocument(
            plan_run_id="plan_inj",
            generated_at="2026-01-01T00:00:00Z",
            total_photos=1,
            actions=[
                PlanActionItem(
                    media_key="INJ1",
                    dedup_key="DINJ1",
                    action_type="create_and_add",
                    target_album_title="Safe Album",
                    target_album_key=None,
                    similarity_score=0.9,
                    reason="__INLINE_JS__ literal text",
                )
            ],
        )
        out_html = tmp_path / "preview.html"
        generate_plan_preview_html(doc, db, out_html, serve_mode=True, csrf_token="tok", csp_nonce="nc1")
        html = out_html.read_text(encoding="utf-8")
        # The literal string should remain intact inside JSON, NOT expanded to JS code twice
        assert html.count("const I18N = {") == 1
        assert "__INLINE_JS__ literal text" in html
