"""Offline unit and integration tests for Phase 3 cluster_planner.py."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from google.genai import types

from src.cluster_planner import run_plan
from src.config import AppConfig
from src.database import Database
from src.models import (
    ClusterNameProposal,
    ClusterNamingResponse,
    PlanDocument,
    RpcAlbum,
    RpcLibraryItem,
)
from src.safety import validate_thematic_album_title


def _unit_vec(vals: list[float]) -> list[float]:
    arr = np.array(vals, dtype=np.float32)
    return (arr / np.linalg.norm(arr)).tolist()


def _make_fake_planner_client():
    """Deterministic semantic vector mock across orthogonal 6D subspaces."""
    embed_calls: list[int] = []
    naming_calls: list[int] = []

    def _encode(text: str) -> list[float]:
        t = text.lower()
        if "kamp" in t or "çadır" in t or "doğa" in t or "bolu" in t:
            return _unit_vec([1.0, 0.05, 0.0, 0.0, 0.0, 0.0])
        if "mimari" in t or "şehir" in t or "müze" in t:
            return _unit_vec([0.0, 0.0, 1.0, 0.05, 0.0, 0.0])
        if "yürüyüş" in t or "trekking" in t:
            # Close to Kamp/Doğa (cosine > 0.85) so micro-cluster merges safely
            return _unit_vec([0.92, 0.39, 0.0, 0.0, 0.0, 0.0])
        if "astronomi" in t or "teleskop" in t:
            # Orthogonal subspace -> below merge_min_similarity -> unassigned_review
            return _unit_vec([0.0, 0.0, 0.0, 0.0, 1.0, 0.0])
        return _unit_vec([0.0, 0.0, 0.0, 0.0, 0.0, 1.0])

    class FakeModels:
        def embed_content(self, *, model, contents, config):
            embed_calls.append(len(contents))
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=_encode(c)) for c in contents]
            )

        def generate_content(self, *, model, contents, config):
            naming_calls.append(1)
            assert config.response_schema is ClusterNamingResponse
            parsed = ClusterNamingResponse(
                proposals=[
                    # Deliberately inject a date so Date-Ban sanitization is also tested!
                    ClusterNameProposal(cluster_id="U1", album_title="2026 Mimari ve Şehir Keşifleri"),
                ]
            )
            return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json())

    return SimpleNamespace(models=FakeModels()), embed_calls, naming_calls


def test_google_genai_phase3_configs():
    ecfg = types.EmbedContentConfig(task_type="CLUSTERING")
    gcfg = types.GenerateContentConfig(
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=ClusterNamingResponse,
    )
    assert ecfg.task_type == "CLUSTERING"
    assert gcfg.response_schema is ClusterNamingResponse


def test_run_plan_full_consolidation_and_cache_and_safe_merge(tmp_path: Path):
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.clustering.min_album_size = 3
    cfg.clustering.existing_album_min_similarity = 0.78
    cfg.clustering.merge_min_similarity = 0.70
    cfg.vision.noise_policy = "separate_albums"
    cfg.ensure_directories()

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(album_media_key="ALB_KAMP", title="Kamp ve Doğa", item_count=12, is_shared=False),
                RpcAlbum(album_media_key="ALB_SHARED", title="Paylaşılan Müze", item_count=9, is_shared=True),
            ]
        )
        db.update_album_enrichment(
            "ALB_KAMP",
            json.dumps(
                {
                    "summary": "Doğa yürüyüşleri ve orman kampı",
                    "sample_summaries": ["Ormanda çadır kurulumu", "Bolu dağ manzarası"],
                    "themes": ["kamp", "doğa"],
                },
                ensure_ascii=False,
            ),
        )

        items = [
            RpcLibraryItem(media_key="MK_EXIST_1", dedup_key="D1", thumbnail_url="https://lh3/1", location_name="Bolu"),
            RpcLibraryItem(media_key="MK_EXIST_2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            RpcLibraryItem(media_key="MK_ARCH_1", dedup_key="D3", thumbnail_url="https://lh3/3"),
            RpcLibraryItem(media_key="MK_ARCH_2", dedup_key="D4", thumbnail_url="https://lh3/4"),
            RpcLibraryItem(media_key="MK_ARCH_3", dedup_key="D5", thumbnail_url="https://lh3/5"),
            RpcLibraryItem(media_key="MK_MICRO_MERGE", dedup_key="D6", thumbnail_url="https://lh3/6"),
            RpcLibraryItem(media_key="MK_UNASSIGNED_1", dedup_key="D7", thumbnail_url="https://lh3/7"),
            RpcLibraryItem(media_key="MK_UNASSIGNED_2", dedup_key="D8", thumbnail_url="https://lh3/8"),
            RpcLibraryItem(media_key="MK_NOISE", dedup_key="D9", thumbnail_url="https://lh3/9"),
        ]
        db.upsert_photos_batch(items)
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "MK_EXIST_1",
                    "visual_summary": "Ormanda çadır ve doğa kampı",
                    "theme": "Doğa",
                    "tags": ["kamp", "doğa"],
                    "suggested_album": "Doğa Kampı",
                    "matched_existing_album": "Kamp ve Doğa",
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_EXIST_2",
                    "visual_summary": "Kamp ateşi etrafında doğa sohbeti",
                    "theme": "Doğa",
                    "tags": ["kamp", "çadır"],
                    "suggested_album": "Kamp Anıları",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.90,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_ARCH_1",
                    "visual_summary": "Tarihi müze binası ve şehir mimarisi",
                    "theme": "Mimari",
                    "tags": ["mimari", "şehir", "müze"],
                    "suggested_album": "Şehir Mimarisi",
                    "matched_existing_album": "Paylaşılan Müze",  # Shared -> must NOT match!
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.91,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_ARCH_2",
                    "visual_summary": "Şehir meydanında modern mimari yapı",
                    "theme": "Mimari",
                    "tags": ["mimari", "şehir"],
                    "suggested_album": "Şehir Keşifleri",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.89,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_ARCH_3",
                    "visual_summary": "Müze avlusunda taş sütun detayları",
                    "theme": "Mimari",
                    "tags": ["mimari", "müze"],
                    "suggested_album": "Mimari Detaylar",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.88,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_MICRO_MERGE",
                    "visual_summary": "Orman patikasında trekking yürüyüşü",
                    "theme": "Yürüyüş",
                    "tags": ["trekking", "yürüyüş"],
                    "suggested_album": "Trekking Yürüyüşü",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.86,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_UNASSIGNED_1",
                    "visual_summary": "Gece teleskop ile astronomi gözlemi",
                    "theme": "Astronomi",
                    "tags": ["teleskop", "astronomi"],
                    "suggested_album": "Astronomi Gözlemleri",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.90,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_UNASSIGNED_2",
                    "visual_summary": "Teleskop kurulumu ve yıldız çekimi",
                    "theme": "Astronomi",
                    "tags": ["teleskop", "astronomi"],
                    "suggested_album": "Astronomi Gözlemleri",
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.87,
                    "model_used": "test",
                },
                {
                    "media_key": "MK_NOISE",
                    "visual_summary": "Telefon ayar ekran görüntüsü",
                    "theme": "Ekran Görüntüleri",
                    "tags": ["screenshot"],
                    "suggested_album": "Ekran Görüntüleri",
                    "matched_existing_album": None,
                    "is_noise": True,
                    "noise_type": "screenshot",
                    "confidence": 0.99,
                    "model_used": "filename_prefilter",
                },
            ]
        )

    fake_client, embed_calls, naming_calls = _make_fake_planner_client()
    doc: PlanDocument = run_plan(cfg, genai_client=fake_client)

    assert doc.total_photos == 9
    assert len(embed_calls) >= 2
    assert len(naming_calls) == 1
    assert Path(cfg.paths.plan_path).exists()

    by_key = {a.media_key: a for a in doc.actions}

    # Existing album matches (including safe micro-cluster merge from trekking -> Kamp ve Doğa!)
    assert by_key["MK_EXIST_1"].action_type == "add_to_existing"
    assert by_key["MK_EXIST_1"].target_album_key == "ALB_KAMP"
    assert by_key["MK_EXIST_2"].action_type == "add_to_existing"
    assert by_key["MK_EXIST_2"].target_album_key == "ALB_KAMP"
    assert by_key["MK_MICRO_MERGE"].action_type == "add_to_existing"
    assert by_key["MK_MICRO_MERGE"].target_album_key == "ALB_KAMP"

    # Large architecture cluster (size 3 >= min_album_size 3), shared album NOT targeted, date stripped!
    for mk in ("MK_ARCH_1", "MK_ARCH_2", "MK_ARCH_3"):
        assert by_key[mk].action_type == "create_and_add"
        assert by_key[mk].target_album_title == "Mimari ve Şehir Keşifleri"
        ok, _ = validate_thematic_album_title(by_key[mk].target_album_title or "")
        assert ok is True

    # Low-similarity micro-cluster (size 2 < 3) NOT forced into unrelated album -> unassigned_review
    assert by_key["MK_UNASSIGNED_1"].action_type == "unassigned_review"
    assert by_key["MK_UNASSIGNED_2"].action_type == "unassigned_review"
    assert len(doc.unassigned_review) == 1
    assert doc.unassigned_review[0].photo_count == 2
    assert doc.unassigned_review[0].best_similarity < cfg.clustering.merge_min_similarity

    # Noise routed cleanly
    assert by_key["MK_NOISE"].action_type == "noise_album"
    assert by_key["MK_NOISE"].target_album_title == "Ekran Görüntüleri"

    # Check album centroid cached & DB plan_actions persisted
    with Database(cfg.paths.db_path) as db:
        kamp_blob = db.conn.execute(
            "SELECT centroid_blob FROM albums WHERE album_media_key='ALB_KAMP'"
        ).fetchone()["centroid_blob"]
        shared_blob = db.conn.execute(
            "SELECT centroid_blob FROM albums WHERE album_media_key='ALB_SHARED'"
        ).fetchone()["centroid_blob"]
        assert kamp_blob is not None
        assert shared_blob is None
        assert db.conn.execute("SELECT COUNT(*) FROM plan_actions").fetchone()[0] == 9

    # Run a second time: embed_calls MUST NOT increase (100% cached in SQLite!)
    prev_embed_count = len(embed_calls)
    cfg.vision.noise_policy = "skip"
    doc2 = run_plan(cfg, genai_client=fake_client)
    assert len(embed_calls) == prev_embed_count
    by_key2 = {a.media_key: a for a in doc2.actions}
    assert by_key2["MK_NOISE"].action_type == "skip"


def test_extract_retry_delay_and_429_recovery(monkeypatch):
    from src.cluster_planner import GeminiPlannerService
    from src.vision_analyzer import extract_retry_delay_seconds

    msg1 = "429 RESOURCE_EXHAUSTED. Please retry in 59.617987738s."
    msg2 = "{'retryDelay': '59s'}"
    assert abs((extract_retry_delay_seconds(RuntimeError(msg1)) or 0) - 61.617987738) < 0.01
    assert extract_retry_delay_seconds(RuntimeError(msg2)) == 61.0
    assert extract_retry_delay_seconds(RuntimeError("unrelated error")) is None

    sleeps: list[float] = []
    monkeypatch.setattr("src.cluster_planner.time.sleep", lambda s: sleeps.append(s))

    attempts = 0

    class FlakyModels:
        def embed_content(self, *, model, contents, config):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 12.5s.")
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=_unit_vec([1.0, 0.0, 0.0])) for _ in contents]
            )

    svc = GeminiPlannerService(AppConfig(), genai_client=SimpleNamespace(models=FlakyModels()))
    vecs = svc.embed_texts(["test photo"])
    assert len(vecs) == 1
    assert attempts == 2
    assert sleeps == [14.5]
