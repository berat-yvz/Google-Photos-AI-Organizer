"""Offline unit and integration tests for Architectural Upgrade #2 (ABTT + CSLS + LLM Judge)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.cluster_planner import apply_abtt, compute_csls, pack_vector, run_plan
from src.config import AppConfig
from src.database import Database
from src.models import (
    BorderlineJudgeResponse,
    BorderlineMatchDecision,
    ClusterNameProposal,
    ClusterNamingResponse,
    RpcAlbum,
    RpcLibraryItem,
)


def _norm(vals: np.ndarray) -> np.ndarray:
    arr = np.asarray(vals, dtype=np.float32)
    return (arr / np.maximum(np.linalg.norm(arr), 1e-12)).astype(np.float32)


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


def test_apply_abtt_and_csls_suppresses_generic_hub_album() -> None:
    # Build 20 photos across 4 distinct topics (5 each) + 5 albums (4 topic albums + 1 generic hub)
    # inside a narrow anisotropic cone (dim 0) with a shared nuisance axis (dim 1).
    dim = 32
    photos = []
    true_topic = []
    for topic in range(4):
        for k in range(5):
            v = np.zeros(dim, dtype=np.float32)
            v[0] = 0.92
            v[1] = 0.20 + 0.12 * (1 if k % 2 == 0 else -1)
            v[2 + topic] = 0.26
            v[7 + topic * 5 + k] = 0.08
            photos.append(_norm(v))
            true_topic.append(topic)

    albums = []
    for topic in range(4):
        v = np.zeros(dim, dtype=np.float32)
        v[0] = 0.87
        v[2 + topic] = 0.28
        v[27 + topic] = 0.36
        albums.append(_norm(v))

    # Generic hub album sits close to the shared cone axis with mild weight across all topics
    hub = np.zeros(dim, dtype=np.float32)
    hub[0] = 0.98
    hub[2:6] = 0.08
    albums.append(_norm(hub))

    P = np.stack(photos)
    A = np.stack(albums)

    raw_sims = P @ A.T
    raw_argmax = np.argmax(raw_sims, axis=1)
    # In raw cosine space, the hub album (index 4) steals every match
    assert int(np.sum(raw_argmax == 4)) == 20

    P_abtt, A_abtt = apply_abtt(P, A, n_components=1)
    assert A_abtt is not None
    csls = compute_csls(P_abtt @ A_abtt.T, k_albums=2, k_photos=5)
    csls_argmax = np.argmax(csls, axis=1)

    # ABTT + CSLS assigns every single photo to its true topic album (never the generic hub)
    assert csls_argmax.tolist() == true_topic


def test_run_plan_abtt_csls_and_borderline_judge_flow(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.clustering.min_album_size = 5
    cfg.clustering.abtt_min_samples = 10
    cfg.clustering.merge_min_similarity = 0.80
    cfg.clustering.existing_album_min_similarity = 0.89
    cfg.clustering.csls_k_albums = 2
    cfg.clustering.csls_k_photos = 10
    cfg.clustering.csls_borderline_threshold = 0.85
    cfg.clustering.csls_auto_match_threshold = 1.10

    dim = 32
    alb_defs = [
        ("ALB_CAMP", "Doğa ve Kamp", 2, 0.88, 0.45),
        ("ALB_CITY", "Şehir ve Mimari", 3, 0.88, 0.45),
        ("ALB_FOOD", "Mutfak ve Kahve", 4, 0.88, 0.45),
    ]
    album_vecs: dict[str, np.ndarray] = {}
    for akey, _, d_idx, w0, wd in alb_defs:
        v = np.zeros(dim, dtype=np.float32)
        v[0] = w0
        v[d_idx] = wd
        album_vecs[akey] = _norm(v)

    photo_specs: list[tuple[str, str, str, np.ndarray]] = []
    for i in range(5):
        v = np.zeros(dim, dtype=np.float32)
        v[0] = 0.84
        v[1] = 0.45 * (1 if i % 2 == 0 else -1)
        v[2] = 0.43
        photo_specs.append((f"CAMP_{i}", "Çadır kampı", "Kamp", _norm(v)))

    for i in range(5):
        v = np.zeros(dim, dtype=np.float32)
        v[0] = 0.84
        v[1] = 0.45 * (1 if i % 2 == 0 else -1)
        v[4] = 0.43
        photo_specs.append((f"FOOD_{i}", "Kahve fincanı", "Mutfak", _norm(v)))

    v_city = np.zeros(dim, dtype=np.float32)
    v_city[0] = 0.90
    v_city[3] = 0.25
    v_city[10] = 0.35
    v_city_vec = _norm(v_city)
    photo_specs.append(("CITY_APPROVE", "Tarihi taş köprü ve sokak", "Mimari", v_city_vec))
    photo_specs.append(("CITY_REJECT", "Karanlık kapalı otopark tavanı", "Mimari", v_city_vec))

    for i in range(2):
        v = np.zeros(dim, dtype=np.float32)
        v[0] = 0.85
        v[12 + i] = 0.52
        photo_specs.append((f"ART_{i}", "Yağlı boya tablo", "Sanat", _norm(v)))

    with Database(cfg.paths.db_path) as db:
        db.upsert_albums(
            [
                RpcAlbum(
                    album_media_key=akey,
                    title=title,
                    url=f"https://photos.google.com/album/{akey}",
                    item_count=10,
                    is_shared=False,
                )
                for akey, title, *_ in alb_defs
            ]
        )
        for akey, vec in album_vecs.items():
            db.update_album_centroid(akey, pack_vector(vec))

        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key=mkey,
                    dedup_key=f"D_{mkey}",
                    thumbnail_url=f"https://lh3/{mkey}",
                    is_owned=True,
                )
                for mkey, _, _, _ in photo_specs
            ]
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": mkey,
                    "visual_summary": summary,
                    "theme": theme,
                    "tags": [theme.lower()],
                    "suggested_album": theme,
                    "matched_existing_album": None,
                    "is_noise": False,
                    "noise_type": None,
                    "confidence": 0.92,
                    "model_used": "fake",
                }
                for mkey, summary, theme, _ in photo_specs
            ]
        )
        db.update_photo_embeddings_batch([(pack_vector(vec), mkey) for mkey, _, _, vec in photo_specs])

    judge_calls = 0

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            nonlocal judge_calls
            if config.response_schema is BorderlineJudgeResponse:
                judge_calls += 1
                raw_prompt = contents[0]
                json_part = raw_prompt.split(":\n", 1)[1]
                items = json.loads(json_part)
                decisions = []
                for item in items:
                    is_bridge = "köprü" in item["photo_summary"].lower()
                    decisions.append(
                        BorderlineMatchDecision(
                            pair_id=item["pair_id"],
                            approved=is_bridge,
                            reason="Mimari sokak uyumlu" if is_bridge else "Alakasız mekan",
                        )
                    )
                resp = BorderlineJudgeResponse(decisions=decisions)
                return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

            if config.response_schema is ClusterNamingResponse:
                resp = ClusterNamingResponse(
                    proposals=[ClusterNameProposal(cluster_id="U1", album_title="Sanat Galerisi")]
                )
                return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

            raise AssertionError(f"Unexpected schema: {config.response_schema}")

    fake_client = SimpleNamespace(models=FakeModels())

    doc = run_plan(cfg, min_album_size=5, genai_client=fake_client)
    assert judge_calls == 1

    by_key = {a.media_key: a for a in doc.actions}
    assert by_key["CITY_APPROVE"].action_type == "add_to_existing"
    assert by_key["CITY_APPROVE"].target_album_key == "ALB_CITY"
    assert "LLM Hakem onaylı" in (by_key["CITY_APPROVE"].reason or "")

    # Rejected borderline photo must NOT be added to ALB_CITY
    assert by_key["CITY_REJECT"].target_album_key != "ALB_CITY"
    # Auto-matched high-confidence groups bypass the judge
    for i in range(5):
        assert by_key[f"CAMP_{i}"].target_album_key == "ALB_CAMP"
        assert "ABTT+CSLS" in (by_key[f"CAMP_{i}"].reason or "")
        assert by_key[f"FOOD_{i}"].target_album_key == "ALB_FOOD"

    # Re-run with enable_borderline_judge=False -> zero judge invocations
    judge_calls = 0
    doc_no_judge = run_plan(
        cfg, min_album_size=5, enable_borderline_judge=False, genai_client=fake_client
    )
    assert judge_calls == 0
    by_key_no_judge = {a.media_key: a for a in doc_no_judge.actions}
    assert by_key_no_judge["CITY_APPROVE"].target_album_key != "ALB_CITY"
