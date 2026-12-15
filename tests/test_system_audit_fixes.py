"""Offline regression tests for the full-system audit fixes."""

from __future__ import annotations

import asyncio
import io
import sqlite3
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.auth_and_scraper import run_scan, run_sync_albums
from src.cluster_planner import pack_vector, run_plan
from src.config import AppConfig
from src.database import Database
from src.executor import run_execute
from src.geo_intelligence import OfflineGeoResolver, _download_geonames_cities15000
from src.gphotos_rpc import parse_library_item, parse_library_timeline_page
from src.models import (
    ClusterNameProposal,
    ClusterNamingResponse,
    GridCellAnalysis,
    PlanActionItem,
    PlanDocument,
    RpcAlbum,
    RpcAlbumItem,
    RpcBulkMediaInfo,
    RpcLibraryItem,
)
from src.preview_report import generate_plan_preview_html
from src.safety import SafetyViolationError
from src.vision_analyzer import _analysis_to_record, sanitize_thematic_title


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


def _unit_vec(vals: list[float]) -> np.ndarray:
    arr = np.asarray(vals, dtype=np.float32)
    return (arr / np.maximum(np.linalg.norm(arr), 1e-12)).astype(np.float32)


def test_rpc_normalizes_epoch_seconds_and_nested_timeline_ts_and_db_heals_legacy(tmp_path: Path) -> None:
    raw_entry = [
        "MK_SEC",
        ["https://lh3/sec", "1200", "800"],
        1747200000,  # Unix seconds -> must normalize to ms
        "DK_SEC",
        "10800",
        [1747200100],
        None,
        [],
        None,
        None,
        None,
        None,
        None,
        False,
    ]
    item = parse_library_item(raw_entry)
    assert item is not None
    assert item.timestamp == 1_747_200_000_000
    assert item.creation_timestamp == 1_747_200_100_000
    assert item.timezone_offset == 10800
    assert item.res_width == 1200
    assert item.res_height == 800

    items, next_cursor, last_ts = parse_library_timeline_page([[raw_entry], "NEXT_1", [1747200000, 10800]])
    assert len(items) == 1
    assert next_cursor == "NEXT_1"
    assert last_ts == 1747200000

    # Legacy DB healing: real Unix seconds (>= 100_000_000) scale to ms, small synthetic ints stay untouched
    db_path = tmp_path / "legacy_ts.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="MK_SMALL", dedup_key="D1", thumbnail_url="https://lh3/1", timestamp=1000),
                RpcLibraryItem(media_key="MK_REAL", dedup_key="D2", thumbnail_url="https://lh3/2", timestamp=1747200000),
            ]
        )
    raw = sqlite3.connect(str(db_path))
    raw.execute("UPDATE photos SET taken_at_ms = 1747200000 WHERE media_key = 'MK_REAL'")
    raw.execute("PRAGMA user_version = 0")
    raw.commit()
    raw.close()

    with Database(db_path) as db:
        rows = {
            r["media_key"]: r["taken_at_ms"]
            for r in db.conn.execute("SELECT media_key, taken_at_ms FROM photos").fetchall()
        }
        assert rows["MK_SMALL"] == 1000
        assert rows["MK_REAL"] == 1_747_200_000_000


def test_skipped_status_protected_on_rescan_and_consecutive_resume_skips_ready_pending(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.scan.page_size = 2

    # Seed existing thumbnail for M1 and mark M0 as 'skipped'
    m1_thumb = Path(cfg.paths.thumbnails_dir) / "M1.jpg"
    m1_thumb.write_bytes(b"cached_jpg")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="M0", dedup_key="D0", thumbnail_url="https://lh3/0"),
                RpcLibraryItem(media_key="M1", dedup_key="D1", thumbnail_url="https://lh3/1"),
            ],
            status_override_map={"M0": "skipped"},
        )
        db.update_photo_thumb_and_hash("M1", str(m1_thumb), "0000111122223333")
        # Rescanning M0 must keep status='skipped'
        db.upsert_photos_batch([RpcLibraryItem(media_key="M0", dedup_key="D0", thumbnail_url="https://lh3/0")])
        assert db.conn.execute("SELECT status FROM photos WHERE media_key='M0'").fetchone()["status"] == "skipped"

    pages = {
        None: (
            [
                RpcLibraryItem(media_key="M0", dedup_key="D0", thumbnail_url="https://lh3/0"),
                RpcLibraryItem(media_key="M1", dedup_key="D1", thumbnail_url="https://lh3/1"),
            ],
            "CUR_2",
            None,
        ),
        "CUR_2": (
            [
                RpcLibraryItem(media_key="M2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            ],
            None,
            None,
        ),
    }

    class FakeRpc:
        async def get_library_page(self, *, page_id=None, page_size=500, source="library"):
            return pages[page_id]

        async def get_batch_media_info(self, media_keys):
            return [RpcBulkMediaInfo(media_key=k, file_name=f"{k}.jpg") for k in media_keys]

    res = asyncio.run(run_scan(cfg, limit=1, sync_albums=False, resume=True, rpc_client=FakeRpc()))
    assert res["skipped_already_processed"] == 2
    assert res["queued"] == 1


def test_sync_albums_preserves_created_by_tool_narrow_event_eligibility(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    old_start = 1_650_000_000_000
    old_end = old_start + 86_400_000  # 1-day span, > 30 days old

    with Database(cfg.paths.db_path) as db:
        db.register_created_album("ALB_TOOL", "Viyana Seçmeler")

    class FakeRpc:
        async def get_all_albums(self):
            return [
                RpcAlbum(
                    album_media_key="ALB_TOOL",
                    title="Viyana Seçmeler",
                    item_count=15,
                    is_shared=False,
                    start_ts_ms=old_start,
                    end_ts_ms=old_end,
                )
            ]

        async def get_all_album_items(self, album_media_key, auth_key=None):
            return [
                RpcAlbumItem(
                    album_item_media_key=f"IT_{i}",
                    dedup_key=f"DK_{i}",
                    thumb_url=f"https://lh3/tool/{i}",
                )
                for i in range(15)
            ]

    asyncio.run(run_sync_albums(cfg, rpc_client=FakeRpc()))
    with Database(cfg.paths.db_path) as db:
        alb = db.get_album_by_key("ALB_TOOL")
        assert alb is not None
        assert alb["source"] == "created_by_tool"
        assert alb["is_thematic_eligible"] == 1
        sample_cnt = db.conn.execute(
            "SELECT COUNT(*) FROM album_photos WHERE album_media_key='ALB_TOOL' AND is_sample=1"
        ).fetchone()[0]
        assert sample_cnt == 5


def test_geonames_filters_pplx_neighborhoods_and_merges_localized_seeds(monkeypatch, tmp_path: Path) -> None:
    tsv_lines = "\n".join(
        [
            "101\tMerter Keresteciler\tMerter Keresteciler\t\t41.01295\t28.88593\tP\tPPLX\tTR\t\t34\t0\t\t\t0",
            "102\tIstanbul\tIstanbul\t\t41.01384\t28.94966\tP\tPPLA\tTR\t\t34\t0\t\t\t14804116",
            "103\tSalzburg\tSalzburg\t\t47.80950\t13.05500\tP\tPPLA\tAT\t\t05\t0\t\t\t150000",
            "104\tHallstatt\tHallstatt\t\t47.56220\t13.64930\tP\tPPL\tAT\t\t04\t0\t\t\t800",
        ]
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("cities15000.txt", tsv_lines.encode("utf-8"))
    zip_bytes = buf.getvalue()

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return zip_bytes

    monkeypatch.setattr("src.geo_intelligence.urllib.request.urlopen", lambda req, timeout=15: _FakeResp())

    cache_file = tmp_path / "geonames_cities15000_v2.tsv.gz"
    _download_geonames_cities15000(cache_file)

    resolver = OfflineGeoResolver.from_cache_or_seed(tmp_path, auto_download=False)
    ist_place = resolver.resolve(41.01295, 28.88593)
    assert ist_place is not None
    assert ist_place.city == "İstanbul"  # Seed Turkish spelling preserved; PPLX Merter Keresteciler filtered!

    hallstatt = resolver.resolve(47.5622, 13.6493)
    assert hallstatt is not None
    assert hallstatt.city == "Hallstatt"


def test_embedding_deduplication_and_reanalysis_invalidates_stale_embedding(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.min_album_size = 3

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="MK_1", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="MK_2", dedup_key="D2", thumbnail_url="https://lh3/2"),
                RpcLibraryItem(media_key="MK_3", dedup_key="D3", thumbnail_url="https://lh3/3"),
                RpcLibraryItem(media_key="MK_REP", dedup_key="D4", thumbnail_url="https://lh3/4"),
                RpcLibraryItem(media_key="MK_FOL", dedup_key="D5", thumbnail_url="https://lh3/5"),
            ]
        )
        db.update_burst_groups({"MK_REP": ("B1", True), "MK_FOL": ("B1", False)})
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": mk,
                    "visual_summary": "Kamp alanında çadır ve ateş",
                    "theme": "Kamp",
                    "tags": ["kamp", "çadır"],
                    "suggested_album": "Doğa ve Kamp",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.92,
                    "model_used": "test",
                }
                for mk in ("MK_1", "MK_2", "MK_3", "MK_REP")
            ]
        )
        db.update_photo_embeddings_batch([(pack_vector(_unit_vec([1.0, 0.0, 0.0, 0.0])), "MK_REP")])
        inherited = db.propagate_burst_analyses(skip_in_albums=False)
        assert inherited == 1
        fol_blob = db.conn.execute(
            "SELECT embedding_blob FROM vision_analyses WHERE media_key='MK_FOL'"
        ).fetchone()["embedding_blob"]
        assert fol_blob is not None

    embed_inputs: list[list[str]] = []

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            embed_inputs.append(list(contents))
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=[1.0, 0.0, 0.0, 0.0]) for _ in contents]
            )

        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Doğa ve Kamp")]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert doc.total_photos == 5
    # Only 1 uncached unique text had to be embedded? Wait: MK_REP already had the exact same text cached,
    # so MK_1, MK_2, MK_3 reuse MK_REP's vector with ZERO embed_content API calls!
    assert embed_inputs == []

    # Re-analyzing MK_1 must invalidate its old embedding_blob
    with Database(cfg.paths.db_path) as db:
        assert db.conn.execute(
            "SELECT embedding_blob FROM vision_analyses WHERE media_key='MK_1'"
        ).fetchone()["embedding_blob"] is not None
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK_1",
                    "visual_summary": "Farklı bir sahil karesi",
                    "theme": "Sahil",
                    "tags": ["deniz"],
                    "suggested_album": "Sahil Gezileri",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.90,
                    "model_used": "test",
                }
            ]
        )
        assert db.conn.execute(
            "SELECT embedding_blob FROM vision_analyses WHERE media_key='MK_1'"
        ).fetchone()["embedding_blob"] is None


def test_stage3_micro_merge_respects_away_trip_cannot_link_and_canonical_map(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.enable_borderline_judge = False
    cfg.clustering.enable_cohesion_guard = False
    cfg.clustering.enable_archetype_sizing = True
    cfg.clustering.min_album_size = 35
    cfg.clustering.min_trip_album_size = 5
    cfg.clustering.merge_min_similarity = 0.80
    cfg.albums.canonical_album_map = {"viyana vlog": "Viyana Seçmeler"}

    t0 = 1_747_200_000_000
    items: list[RpcLibraryItem] = []
    analyses: list[dict] = []

    # 5 Vienna trip photos -> form umbrella cluster U1
    for i in range(5):
        mk = f"VIE_{i}"
        items.append(RpcLibraryItem(media_key=mk, dedup_key=f"DV_{i}", thumbnail_url="https://lh3/v", timestamp=t0 + i * 60_000))
        analyses.append(
            {
                "media_key": mk,
                "visual_summary": f"Viyana meydanı {i}",
                "theme": "Viyana",
                "tags": ["viyana"],
                "suggested_album": "Viyana",
                "is_noise": False,
                "noise_type": "none",
                "confidence": 0.9,
                "model_used": "test",
            }
        )
    # 2 Rome trip photos with identical semantic vector -> micro-cluster must NOT merge into Vienna!
    for i in range(2):
        mk = f"ROM_{i}"
        items.append(RpcLibraryItem(media_key=mk, dedup_key=f"DR_{i}", thumbnail_url="https://lh3/r", timestamp=t0 + 10 * 86_400_000 + i * 60_000))
        analyses.append(
            {
                "media_key": mk,
                "visual_summary": f"Roma meydanı {i}",
                "theme": "Roma",
                "tags": ["roma"],
                "suggested_album": "Roma",
                "is_noise": False,
                "noise_type": "none",
                "confidence": 0.9,
                "model_used": "test",
            }
        )

    # 1 photo matching secondary album "viyana vlog" (not blocklisted) -> canonical_album_map redirects to "Viyana Seçmeler"
    items.append(RpcLibraryItem(media_key="CANON_1", dedup_key="DC_1", thumbnail_url="https://lh3/c", timestamp=t0 + 20 * 86_400_000))
    analyses.append(
        {
            "media_key": "CANON_1",
            "visual_summary": "Viyana sokak yürüyüşü",
            "theme": "Viyana",
            "tags": ["viyana"],
            "suggested_album": "Viyana",
            "matched_existing_album": None,
            "is_noise": False,
            "noise_type": "none",
            "confidence": 0.95,
            "model_used": "test",
        }
    )

    trip_vec = _unit_vec([1.0, 0.0, 0.0, 0.0])
    canon_vec = _unit_vec([0.0, 1.0, 0.0, 0.0])

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(album_media_key="ALB_CANON", title="Viyana Seçmeler", item_count=30),
                RpcAlbum(album_media_key="ALB_ALIAS", title="viyana vlog", item_count=10),
            ]
        )
        db.update_album_centroid("ALB_CANON", pack_vector(_unit_vec([0.0, 0.85, 0.52, 0.0])))
        db.update_album_centroid("ALB_ALIAS", pack_vector(canon_vec))
        db.upsert_photos_batch(items)
        db.save_vision_analyses_batch(analyses)
        db.update_photo_embeddings_batch(
            [(pack_vector(trip_vec), f"VIE_{i}") for i in range(5)]
            + [(pack_vector(trip_vec), f"ROM_{i}") for i in range(2)]
            + [(pack_vector(canon_vec), "CANON_1")]
        )
        with db.conn:
            db.conn.execute(
                "UPDATE photos SET mobility_state='international_trip', geo_city='Vienna', geo_country_code='AT' WHERE media_key LIKE 'VIE_%'"
            )
            db.conn.execute(
                "UPDATE photos SET mobility_state='international_trip', geo_city='Rome', geo_country_code='IT' WHERE media_key LIKE 'ROM_%'"
            )

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Viyana Keşifleri")]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    by_key = {a.media_key: a for a in doc.actions}
    assert by_key["ROM_0"].action_type == "unassigned_review"
    assert by_key["ROM_1"].action_type == "unassigned_review"
    assert by_key["CANON_1"].action_type == "add_to_existing"
    assert by_key["CANON_1"].target_album_key == "ALB_CANON"
    assert by_key["CANON_1"].target_album_title == "Viyana Seçmeler"


def test_only_cached_embeddings_preserves_existing_plan_when_nothing_ready(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    existing_doc = PlanDocument(
        plan_run_id="plan_keep_me",
        generated_at="2026-12-06T00:00:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="MK_OLD",
                dedup_key="D_OLD",
                action_type="create_and_add",
                target_album_title="Doğa Yürüyüşleri",
            )
        ],
    )
    Path(cfg.paths.plan_path).write_text(existing_doc.model_dump_json(indent=2), encoding="utf-8")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="MK_OLD", dedup_key="D_OLD", thumbnail_url="https://lh3/old"),
                RpcLibraryItem(media_key="MK_UNCACHED", dedup_key="D_NEW", thumbnail_url="https://lh3/new"),
            ]
        )
        db.replace_plan_actions("plan_keep_me", existing_doc.actions)
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK_UNCACHED",
                    "visual_summary": "Kahve masası",
                    "theme": "Kahve",
                    "tags": ["kahve"],
                    "suggested_album": "Kahve Keyfi",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.9,
                    "model_used": "test",
                }
            ]
        )

    out_doc = run_plan(cfg, only_cached_embeddings=True)
    assert out_doc.total_photos == 0
    persisted = PlanDocument.model_validate_json(Path(cfg.paths.plan_path).read_text(encoding="utf-8"))
    assert persisted.plan_run_id == "plan_keep_me"
    assert len(persisted.actions) == 1
    with Database(cfg.paths.db_path) as db:
        row = db.conn.execute("SELECT plan_run_id FROM plan_actions WHERE media_key='MK_OLD'").fetchone()
        assert row is not None and row["plan_run_id"] == "plan_keep_me"


@pytest.mark.asyncio
async def test_execute_skips_browser_when_no_writable_syncs_edited_plan_and_blocks_unknown_key_blocklist(
    monkeypatch, tmp_path: Path
) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.albums.blocklist_existing_albums = ["Engelli Albüm"]

    def _fail_browser(*args, **kwargs):
        raise AssertionError("Browser must NOT be launched when there are no writable actions")

    monkeypatch.setattr("src.executor.open_browser_session", _fail_browser)

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="MK_SKIP_EDIT", dedup_key="D1", thumbnail_url="https://lh3/1"),
            ]
        )
        db.replace_plan_actions(
            "plan_orig",
            [
                PlanActionItem(
                    media_key="MK_SKIP_EDIT",
                    dedup_key="D1",
                    action_type="create_and_add",
                    target_album_title="Doğa",
                )
            ],
        )

    edited_doc = PlanDocument(
        plan_run_id="plan_orig",
        generated_at="2026-12-07T10:00:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="MK_SKIP_EDIT",
                dedup_key="D1",
                action_type="skip",
                reason="Önizlemede çıkarıldı",
            )
        ],
    )
    Path(cfg.paths.plan_path).write_text(edited_doc.model_dump_json(indent=2), encoding="utf-8")

    summary = await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=None)
    assert summary["skipped"] == 1
    assert summary["organized"] == 0

    with Database(cfg.paths.db_path) as db:
        pa = db.conn.execute(
            "SELECT action_type, target_album_title, execution_status FROM plan_actions WHERE media_key='MK_SKIP_EDIT'"
        ).fetchone()
        assert pa["action_type"] == "skip"
        assert pa["target_album_title"] is None
        assert pa["execution_status"] == "completed"

    # Unknown target_album_key with a blocklisted title must still raise SafetyViolationError before opening browser
    blocked_doc = PlanDocument(
        plan_run_id="plan_blocked",
        generated_at="2026-12-07T10:05:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="MK_SKIP_EDIT",
                dedup_key="D1",
                action_type="add_to_existing",
                target_album_key="MISSING_KEY",
                target_album_title="Engelli Albüm",
            )
        ],
    )
    with Database(cfg.paths.db_path) as db:
        db.conn.execute("UPDATE photos SET status='planned' WHERE media_key='MK_SKIP_EDIT'")
        db.conn.execute("DELETE FROM plan_actions WHERE media_key='MK_SKIP_EDIT'")
        db.conn.commit()
    Path(cfg.paths.plan_path).write_text(blocked_doc.model_dump_json(indent=2), encoding="utf-8")

    with pytest.raises(SafetyViolationError):
        await run_execute(cfg, execute=True, jitter_range=(0.0, 0.0), rpc_client=None)


def test_english_fallback_titles_and_preview_rename_uses_assign_item(tmp_path: Path) -> None:
    assert sanitize_thematic_title("2025", language="en") == "Thematic Memories"
    assert sanitize_thematic_title("2025", language="tr") == "Genel Anılar"

    rec = _analysis_to_record(
        "MK_EN",
        GridCellAnalysis(
            cell="SINGLE",
            visual_summary="Outdoor street scene",
            theme="2025",
            tags=[],
            suggested_album="2025",
            confidence=0.8,
        ),
        existing_album_titles=set(),
        model_used="test",
        language="en",
    )
    assert rec["theme"] == "General"
    assert rec["suggested_album"] == "Thematic Memories"

    cfg = _make_test_config(tmp_path)
    doc = PlanDocument(
        plan_run_id="plan_rename_test",
        generated_at="2026-12-07T10:10:00Z",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="MK_R1",
                dedup_key="D_R1",
                action_type="create_and_add",
                target_album_title="New Album",
            )
        ],
    )
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch([RpcLibraryItem(media_key="MK_R1", dedup_key="D_R1", thumbnail_url="https://lh3/1")])
        html_path = generate_plan_preview_html(doc, db, Path(cfg.paths.plan_preview_path))

    html_txt = html_path.read_text(encoding="utf-8")
    assert "const targetItems = ITEMS.filter" in html_txt
    assert "assignItemToAlbum(it, renamed)" in html_txt
