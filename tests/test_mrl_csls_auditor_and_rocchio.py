"""Offline tests for WP-2.4: MRL slicing, adaptive CSLS, local_tfidf:v2, auditor integrity & Rocchio/Tip-Adapter."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.album_auditor import _titles_overlap, audit_existing_albums
from src.cluster_planner import run_plan
from src.config import AppConfig
from src.database import Database
from src.embeddings import (
    apply_damped_rocchio_feedback,
    compute_csls,
    compute_tip_adapter_residual,
    fit_transform_local_tfidf,
    normalize_vector,
    pack_vector,
    resolve_adaptive_csls_k_photos,
    resolve_effective_embedding_spec,
    slice_mrl_vector,
    unpack_vector,
)
from src.maintenance import run_estimate
from src.models import RpcLibraryItem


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
    cfg.clustering.enable_borderline_judge = False
    cfg.clustering.enable_session_smoothing = False
    return cfg


def test_mrl_zero_api_local_slicing_in_plan_and_estimate(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.vision.embedding_provider = "gemini"
    cfg.vision.embedding_model = "gemini-embedding-001"
    cfg.vision.embedding_output_dim = 768
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.existing_album_min_similarity = 0.80

    rng = np.random.default_rng(42)
    vec_3072 = normalize_vector(rng.standard_normal(3072).astype(np.float32))
    expected_768 = slice_mrl_vector(vec_3072, 768)
    assert expected_768 is not None and expected_768.shape == (768,)

    with Database(Path(cfg.paths.db_path)) as db:
        db.conn.execute(
            """
            INSERT INTO albums (album_media_key, title, url, item_count, is_shared, is_thematic_eligible,
                                source, centroid_blob, embedding_model, embedding_dim)
            VALUES ('A1', 'Kapadokya Keşifleri', 'https://photos.google.com/album/A1', 15, 0, 1,
                    'existing', ?, 'gemini-embedding-001', 3072)
            """,
            (pack_vector(vec_3072),),
        )
        db.conn.commit()
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="P1",
                    dedup_key="D1",
                    thumbnail_url="https://lh3.googleusercontent.com/P1",
                    is_video=False,
                )
            ],
            status_override_map={"P1": "analyzed"},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "P1",
                    "visual_summary": "Kapadokya sıcak hava balonları",
                    "theme": "Kapadokya",
                    "suggested_album": "Kapadokya Keşifleri",
                    "tags": ["kapadokya", "balon"],
                    "primary_domain": "travel",
                    "social_context": "solo",
                    "activity_label": "balon izleme",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "fake",
                }
            ]
        )
        db.update_photo_embeddings_batch(
            [(pack_vector(vec_3072), "P1")],
            embedding_model="gemini-embedding-001",
            embedding_dim=3072,
        )

    # run_estimate must recognize 3072 -> 768 is zero-API MRL sliceable!
    est = run_estimate(cfg)
    assert est["albums_need_emb"] == 0
    assert est["photos_need_emb"] == 0
    assert est["embed_api_calls"] == 0

    # run_plan must NOT call embed_content at all when slicing 3072 -> 768 locally!
    embed_called = {"count": 0}

    class FailIfEmbedCalled:
        def embed_content(self, **kwargs):
            embed_called["count"] += 1
            raise AssertionError("embed_content should not be called for MRL-sliceable cache!")

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FailIfEmbedCalled()))
    assert embed_called["count"] == 0
    assert doc.actions[0].action_type == "add_to_existing"
    assert doc.actions[0].target_album_key == "A1"

    # Sliced 768d blobs persisted in SQLite
    with Database(Path(cfg.paths.db_path)) as db:
        row_a = db.conn.execute("SELECT embedding_dim, centroid_blob FROM albums WHERE album_media_key='A1'").fetchone()
        row_p = db.conn.execute("SELECT embedding_dim, embedding_blob FROM vision_analyses WHERE media_key='P1'").fetchone()
        assert row_a["embedding_dim"] == 768
        assert unpack_vector(row_a["centroid_blob"]).shape == (768,)
        assert row_p["embedding_dim"] == 768
        assert unpack_vector(row_p["embedding_blob"]).shape == (768,)


def test_adaptive_csls_partition_matches_exact_sort_and_scales_kp() -> None:
    rng = np.random.default_rng(7)
    sims = rng.uniform(-0.2, 0.9, size=(40, 12)).astype(np.float32)
    out = compute_csls(sims, k_albums=5, k_photos=10, adaptive_k_photos=False)
    r_a = np.sort(sims, axis=1)[:, -5:].mean(axis=1, keepdims=True)
    r_p = np.sort(sims, axis=0)[-10:, :].mean(axis=0, keepdims=True)
    expected = (2.0 * sims - r_a - r_p).astype(np.float32)
    np.testing.assert_allclose(out, expected, atol=1e-5)

    assert resolve_adaptive_csls_k_photos(50, 10) == 10
    assert resolve_adaptive_csls_k_photos(2500, 10) == 50
    assert resolve_adaptive_csls_k_photos(200_000, 10) == 100


def test_local_tfidf_v2_turkish_morphology_and_casefold() -> None:
    cfg = AppConfig()
    prov, model_tag, _ = resolve_effective_embedding_spec(cfg, embedding_provider="local_tfidf")
    assert prov == "local_tfidf"
    assert model_tag == "local_tfidf:v2"

    texts = [
        "İSTANBUL sahil yürüyüşleri ve vapur keyfi",
        "istanbul sahil yürüyüşü vapurla boğaz gezisi",
        "kayak snowboard karlı alp pisti",
        "evde bilgisayar kodu yazılım geliştirme",
    ]
    vecs = fit_transform_local_tfidf(texts, max_dim=16)
    sim_same = float(np.dot(vecs[0], vecs[1]))
    sim_diff = float(np.dot(vecs[0], vecs[2]))
    assert sim_same > sim_diff + 0.20


def test_damped_rocchio_and_tip_adapter_generalize_user_feedback() -> None:
    c_a = normalize_vector(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32))
    c_b = normalize_vector(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32))
    pos_sample = normalize_vector(np.array([0.6, 0.0, 0.8, 0.0], dtype=np.float32))
    neg_sample = normalize_vector(np.array([0.5, 0.86, 0.0, 0.0], dtype=np.float32))

    refined = apply_damped_rocchio_feedback(
        {"A": c_a, "B": c_b},
        positive_vecs_by_album={"A": [pos_sample] * 3},
        negative_vecs_by_album={"A": [neg_sample] * 2},
        min_retention_cos=0.85,
    )
    # Prototype A moves closer to pos_sample, away from neg_sample, yet stays within 0.85 cone of original c_a
    assert float(np.dot(refined["A"], pos_sample)) > float(np.dot(c_a, pos_sample))
    assert float(np.dot(refined["A"], neg_sample)) < float(np.dot(c_a, neg_sample))
    assert float(np.dot(refined["A"], c_a)) >= 0.85

    # Tip-Adapter residual boosts a query photo near pos_sample toward album 0 (A)
    query_near_pos = normalize_vector(np.array([0.58, 0.0, 0.81, 0.0], dtype=np.float32))
    query_far = normalize_vector(np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32))
    res = compute_tip_adapter_residual(
        np.stack([query_near_pos, query_far]),
        support_vecs=np.stack([pos_sample]),
        support_album_indices=[0],
        n_albums=2,
        beta=5.5,
        alpha=0.18,
    )
    assert res[0, 0] > 0.15
    assert res[0, 1] == 0.0
    assert res[1, 0] < 0.01


def test_album_auditor_fixes_prefix_false_positives_exonyms_jaccard_and_star_clustering(
    tmp_path: Path,
) -> None:
    # 1. No more 4-char prefix false positives!
    assert not _titles_overlap("Portre Çekimleri", "Portekiz Gezisi")[0]
    assert not _titles_overlap("Karavan Yaşamı", "Karadeniz Yaylaları")[0]

    # 2. Emoji + Turkish apostrophe + bilingual exonym match!
    matched_vienna, _ = _titles_overlap("Viyana'da Akşamlar 🇦🇹", "Vienna Highlights")
    assert matched_vienna

    # 3. End-to-end audit: Jaccard/Overlap dedup_key detection, Star Clustering (anti-chaining),
    # and embedding_model consistency!
    cfg = _make_cfg(tmp_path)
    vec_same = normalize_vector(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32))
    with Database(Path(cfg.paths.db_path)) as db:
        db.conn.executemany(
            """
            INSERT INTO albums (album_media_key, title, url, item_count, is_shared, is_thematic_eligible,
                                source, centroid_blob, embedding_model, embedding_dim)
            VALUES (?, ?, ?, ?, 0, 1, 'existing', ?, ?, 4)
            """,
            [
                # Two differently-named albums sharing 80% dedup_keys -> must group via Jaccard/Overlap!
                ("J1", "Doğa Yürüyüşü", "https://photos.google.com/album/J1", 10, None, None),
                ("J2", "Hafta Sonu Patikası", "https://photos.google.com/album/J2", 8, None, None),
                # Two albums with identical vectors BUT different embedding_models -> must NOT group!
                ("M1", "Mutfak Tarifleri", "https://photos.google.com/album/M1", 12, pack_vector(vec_same), "gemini-embedding-001"),
                ("M2", "Akşam Konserleri", "https://photos.google.com/album/M2", 12, pack_vector(vec_same), "ollama:bge-m3"),
                # Star clustering anti-chaining: A shares "kamp" with B, B shares "tırmanış" with C,
                # but A ("Kamp Çadırı") and C ("Tırmanış Duvarı") share NOTHING -> A & C must NOT chain together!
                ("S_B", "Kamp ve Tırmanış Rehberi", "https://photos.google.com/album/S_B", 50, None, None),
                ("S_A", "Kamp", "https://photos.google.com/album/S_A", 10, None, None),
                ("S_C", "Tırmanış", "https://photos.google.com/album/S_C", 10, None, None),
                # Extra chain node D connected only to S_C ("Tırmanış" <-> "Tırmanış")? Make D connected to S_C only:
                ("S_D", "Kaya Tırmanış Ekipmanı", "https://photos.google.com/album/S_D", 5, None, None),
            ],
        )
        # Insert 8 shared dedup_keys between J1 (10 items) and J2 (8 items) -> Overlap=1.0, Jaccard=0.80
        ap_rows = [("J1", f"DK_{i}") for i in range(10)] + [("J2", f"DK_{i}") for i in range(8)]
        db.conn.executemany(
            "INSERT INTO album_photos (album_media_key, dedup_key) VALUES (?, ?)",
            ap_rows,
        )
        db.conn.commit()

    report = audit_existing_albums(cfg)
    group_sets = [{m["title"] for m in g["members"]} for g in report["overlap_groups"]]

    # J1 and J2 detected via dedup_key overlap
    assert {"Doğa Yürüyüşü", "Hafta Sonu Patikası"} in group_sets
    # M1 and M2 NOT grouped across different embedding models
    assert not any({"Mutfak Tarifleri", "Akşam Konserleri"}.issubset(gs) for gs in group_sets)
    # S_B is the center; S_D (only connected to S_C, not S_B) must NOT be chained into S_B's group!
    sb_group = next((gs for gs in group_sets if "Kamp ve Tırmanış Rehberi" in gs), set())
    assert "Kaya Tırmanış Ekipmanı" not in sb_group
