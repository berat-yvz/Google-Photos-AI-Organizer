"""Offline unit and integration tests for Phase B/D intelligence, HDBSCAN, cohesion guard, and Preview 2.0."""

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
from src.models import (
    ClusterNameProposal,
    ClusterNamingResponse,
    PlanActionItem,
    PlanDocument,
    RpcAlbum,
    RpcLibraryItem,
)
from src.preview_report import generate_plan_preview_html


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


def test_temporal_geo_propagation_respects_time_and_distance_bounds(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    t0 = 1_720_000_000_000
    minute = 60_000

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                # Anchor with location & GPS
                RpcLibraryItem(
                    media_key="ANCHOR",
                    dedup_key="D0",
                    thumbnail_url="https://lh3/0",
                    timestamp=t0,
                    location_name="Kadıköy",
                    location_coords=[40.990, 29.025],
                ),
                # Within 20 min, no GPS -> inherits Kadıköy + GPS
                RpcLibraryItem(
                    media_key="NEAR_NO_GPS",
                    dedup_key="D1",
                    thumbnail_url="https://lh3/1",
                    timestamp=t0 + 20 * minute,
                    location_name=None,
                    location_coords=None,
                ),
                # Within 25 min, but GPS is >5km away -> must NOT inherit Kadıköy
                RpcLibraryItem(
                    media_key="FAR_GPS",
                    dedup_key="D2",
                    thumbnail_url="https://lh3/2",
                    timestamp=t0 + 25 * minute,
                    location_name=None,
                    location_coords=[41.050, 29.025],
                ),
                # 120 min later (>60 min gap) -> must NOT inherit
                RpcLibraryItem(
                    media_key="LATE_NO_GPS",
                    dedup_key="D3",
                    thumbnail_url="https://lh3/3",
                    timestamp=t0 + 120 * minute,
                    location_name=None,
                    location_coords=None,
                ),
            ]
        )

        updated = db.propagate_temporal_locations(
            max_gap_minutes=60,
            max_distance_meters=2000.0,
        )
        assert updated == 1

        near = db.conn.execute(
            "SELECT location_name, geo_lat, geo_lon FROM photos WHERE media_key='NEAR_NO_GPS'"
        ).fetchone()
        assert near["location_name"] == "Kadıköy"
        assert abs(near["geo_lat"] - 40.990) < 1e-4

        far = db.conn.execute(
            "SELECT location_name FROM photos WHERE media_key='FAR_GPS'"
        ).fetchone()
        assert far["location_name"] is None

        late = db.conn.execute(
            "SELECT location_name FROM photos WHERE media_key='LATE_NO_GPS'"
        ).fetchone()
        assert late["location_name"] is None


def test_pending_photos_sorted_chronologically_for_contact_sheet(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    p1 = Path(cfg.paths.thumbnails_dir) / "1.jpg"
    p2 = Path(cfg.paths.thumbnails_dir) / "2.jpg"
    p3 = Path(cfg.paths.thumbnails_dir) / "3.jpg"
    for p in (p1, p2, p3):
        Image.new("RGB", (64, 64), (50, 50, 50)).save(p, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="M_LATEST", dedup_key="D3", thumbnail_url="https://lh3/3", timestamp=3000),
                RpcLibraryItem(media_key="M_EARLIEST", dedup_key="D1", thumbnail_url="https://lh3/1", timestamp=1000),
                RpcLibraryItem(media_key="M_MIDDLE", dedup_key="D2", thumbnail_url="https://lh3/2", timestamp=2000),
            ]
        )
        db.update_photo_thumb_and_hash("M_LATEST", str(p3), "3333")
        db.update_photo_thumb_and_hash("M_EARLIEST", str(p1), "1111")
        db.update_photo_thumb_and_hash("M_MIDDLE", str(p2), "2222")

        ordered = db.get_pending_photos_for_analysis()
        assert [r["media_key"] for r in ordered] == ["M_EARLIEST", "M_MIDDLE", "M_LATEST"]


def test_hdbscan_isolates_outliers_and_clusters_dense_groups(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.algorithm = "hdbscan"
    cfg.clustering.hdbscan_min_cluster_size = 5
    cfg.clustering.hdbscan_min_samples = 3
    cfg.clustering.min_album_size = 5
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.merge_min_similarity = 0.85

    dim = 16
    photos: list[tuple[str, np.ndarray]] = []
    # Dense cluster of 6 photos around dim 0
    for i in range(6):
        v = np.zeros(dim, dtype=np.float32)
        v[0] = 0.99
        v[1] = 0.015 * i
        photos.append((f"DENSE_{i}", _unit_vec(v.tolist())))

    # 3 scattered outliers along orthogonal axes (must remain unassigned_review, not merged!)
    for i in range(3):
        v = np.zeros(dim, dtype=np.float32)
        v[4 + i * 2] = 1.0
        photos.append((f"OUTLIER_{i}", _unit_vec(v.tolist())))

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [RpcLibraryItem(media_key=mk, dedup_key=f"D_{mk}", thumbnail_url=f"https://lh3/{mk}") for mk, _ in photos]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": mk,
                    "visual_summary": "Ormanda doğa yürüyüşü" if mk.startswith("DENSE") else f"Rastgele kare {mk}",
                    "theme": "Doğa" if mk.startswith("DENSE") else "Çeşitli",
                    "tags": ["doğa"] if mk.startswith("DENSE") else ["diğer"],
                    "suggested_album": "Doğa Yürüyüşleri" if mk.startswith("DENSE") else "Diğer",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.9,
                    "model_used": "fake",
                }
                for mk, _ in photos
            ]
        )
        db.update_photo_embeddings_batch([(pack_vector(vec), mk) for mk, vec in photos])

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Doğa Yürüyüşleri ve Orman")]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    doc = run_plan(cfg, cluster_algorithm="hdbscan", genai_client=SimpleNamespace(models=FakeModels()))
    by_key = {a.media_key: a for a in doc.actions}
    for i in range(6):
        assert by_key[f"DENSE_{i}"].action_type == "create_and_add"
        assert by_key[f"DENSE_{i}"].target_album_title == "Doğa Yürüyüşleri ve Orman"
    for i in range(3):
        assert by_key[f"OUTLIER_{i}"].action_type == "unassigned_review"


def test_cohesion_guard_rejects_diffuse_grab_bag_cluster(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.min_album_size = 4
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.merge_min_similarity = 0.05  # Deliberately loose linkage to force a diffuse grab-bag
    cfg.clustering.enable_cohesion_guard = True
    cfg.clustering.min_cluster_cohesion_raw = 0.85
    cfg.clustering.min_member_centroid_sim_raw = 0.75

    # 4 nearly orthogonal vectors that would chain/merge under loose threshold, but have low cohesion
    vecs = [
        ("G1", _unit_vec([1.0, 0.2, 0.0, 0.0])),
        ("G2", _unit_vec([0.2, 1.0, 0.2, 0.0])),
        ("G3", _unit_vec([0.0, 0.2, 1.0, 0.2])),
        ("G4", _unit_vec([0.0, 0.0, 0.2, 1.0])),
    ]

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [RpcLibraryItem(media_key=mk, dedup_key=f"D_{mk}", thumbnail_url=f"https://lh3/{mk}") for mk, _ in vecs]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": mk,
                    "visual_summary": f"Farklı konu {mk}",
                    "theme": "Karışık",
                    "tags": ["karışık"],
                    "suggested_album": "Karışık Kareler",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.9,
                    "model_used": "fake",
                }
                for mk, _ in vecs
            ]
        )
        db.update_photo_embeddings_batch([(pack_vector(vec), mk) for mk, vec in vecs])

    class MustNotName:
        def generate_content(self, **kwargs):
            raise AssertionError("Diffuse grab-bag cluster must be rejected before naming")

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=MustNotName()))
    assert all(a.action_type == "unassigned_review" for a in doc.actions)
    assert any("tutarlılık" in (a.reason or "").lower() for a in doc.actions)


def test_preview_report_2_embeds_available_albums_and_interactive_controls(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    doc = PlanDocument(
        plan_run_id="plan_v2_test",
        generated_at="2026-12-06T22:45:00Z",
        total_photos=2,
        actions=[
            PlanActionItem(
                media_key="P1",
                dedup_key="D1",
                action_type="create_and_add",
                target_album_title="Doğa Yürüyüşleri",
                reason="Yeni çatı",
            ),
            PlanActionItem(
                media_key="P2",
                dedup_key="D2",
                action_type="unassigned_review",
                reason="İnceleme",
            ),
        ],
    )

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(album_media_key="ALB_EX", title="Mevcut Seyahat</script>", item_count=12),
                RpcAlbum(album_media_key="ALB_NOISE", title="Ekran Görüntüleri", item_count=50),
            ]
        )
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="P1", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="P2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            ]
        )
        html_path = generate_plan_preview_html(doc, db, Path(cfg.paths.plan_preview_path))

    html_text = html_path.read_text(encoding="utf-8")
    assert "const AVAILABLE_ALBUMS =" in html_text
    assert "album-select" in html_text
    assert "bulk-move-select" in html_text
    assert "Başlığı Düzenle" in html_text
    assert "Mevcut Seyahat</script>" not in html_text
    assert "Mevcut Seyahat<\\/script>" in html_text

    m = re.search(r"const AVAILABLE_ALBUMS = (\[.*?\]);", html_text, flags=re.DOTALL)
    assert m is not None
    avail = json.loads(m.group(1).replace("<\\/", "</").replace("<\\!--", "<!--"))
    titles = {a["title"] for a in avail}
    assert "Mevcut Seyahat</script>" in titles
    assert "Doğa Yürüyüşleri" in titles
    assert "Ekran Görüntüleri" not in titles
