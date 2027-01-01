"""Offline tests for WP-2.2: M_i<->M_j consolidation, tail-aware sizing, hysteresis & pending buffer."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.cluster_planner import run_plan
from src.clustering import apply_cohesion_guard, consolidate_micro_clusters
from src.config import AppConfig
from src.database import Database
from src.embeddings import normalize_vector, pack_vector
from src.models import ClusterNameProposal, ClusterNamingResponse, RpcLibraryItem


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


def test_iterative_cohesion_guard_prunes_secondary_outlier() -> None:
    # 5 tight core vectors along axis 0, 2 extreme outliers along axis 1, 1 borderline vector
    core_v = normalize_vector(np.array([1.0, 0.0, 0.0], dtype=np.float32))
    extreme_v = normalize_vector(np.array([0.0, 1.0, 0.0], dtype=np.float32))
    secondary_v = normalize_vector(np.array([0.60, 0.80, 0.0], dtype=np.float32))

    rows = [{"media_key": f"C{i}"} for i in range(5)] + [
        {"media_key": "EXT1"},
        {"media_key": "EXT2"},
        {"media_key": "SEC"},
    ]
    vecs = {f"C{i}": core_v for i in range(5)}
    vecs["EXT1"] = extreme_v
    vecs["EXT2"] = extreme_v
    vecs["SEC"] = secondary_v

    # On iter 1, EXT1+EXT2 pull centroid toward axis 1 (~[0.88, 0.48]) so SEC clears 0.72 (~0.91);
    # on iter 2, after EXT1+EXT2 are removed, centroid snaps back (~[0.99, 0.14]) so SEC (~0.70 < 0.72) is pruned!
    kept, rejected, cohesion = apply_cohesion_guard(
        rows,
        vecs,
        min_album_size=4,
        min_cohesion=0.90,
        min_member_sim=0.72,
        max_iters=3,
    )
    kept_keys = {r["media_key"] for r in kept}
    rej_keys = {r["media_key"] for r in rejected}
    assert kept_keys == {f"C{i}" for i in range(5)}
    assert rej_keys == {"EXT1", "EXT2", "SEC"}
    assert cohesion >= 0.99


def test_consolidate_micro_clusters_merges_compatible_and_respects_cannot_link() -> None:
    v_food = normalize_vector(np.array([0.95, 0.31, 0.0, 0.0], dtype=np.float32))
    v_food2 = normalize_vector(np.array([0.93, 0.36, 0.0, 0.0], dtype=np.float32))
    v_trip_a = normalize_vector(np.array([0.0, 0.0, 0.98, 0.20], dtype=np.float32))
    v_trip_b = normalize_vector(np.array([0.0, 0.0, 0.97, 0.24], dtype=np.float32))

    m1 = [{"media_key": f"F1_{i}", "primary_domain": "food", "geo_city": "İstanbul"} for i in range(3)]
    m2 = [{"media_key": f"F2_{i}", "primary_domain": "food", "geo_city": "İstanbul"} for i in range(3)]
    # Different domain should NOT merge with food even if similar vector
    m_nat = [{"media_key": f"N_{i}", "primary_domain": "nature", "geo_city": "İstanbul"} for i in range(3)]
    # Two different trip cities/countries -> cannot_link must block merging!
    m_vienna = [
        {
            "media_key": f"V_{i}",
            "primary_domain": "travel",
            "geo_city": "Vienna",
            "geo_country_code": "AT",
            "mobility_state": "international_trip",
        }
        for i in range(3)
    ]
    m_rome = [
        {
            "media_key": f"R_{i}",
            "primary_domain": "travel",
            "geo_city": "Rome",
            "geo_country_code": "IT",
            "mobility_state": "international_trip",
        }
        for i in range(3)
    ]

    vecs = {}
    for r in m1:
        vecs[r["media_key"]] = v_food
    for r in m2:
        vecs[r["media_key"]] = v_food2
    for r in m_nat:
        vecs[r["media_key"]] = v_food
    for r in m_vienna:
        vecs[r["media_key"]] = v_trip_a
    for r in m_rome:
        vecs[r["media_key"]] = v_trip_b

    micros = [
        ("M1", m1, v_food, "ongoing_theme", 5),
        ("M2", m2, v_food2, "ongoing_theme", 5),
        ("M3", m_nat, v_food, "ongoing_theme", 5),
        ("M4", m_vienna, v_trip_a, "travel_destination", 5),
        ("M5", m_rome, v_trip_b, "travel_destination", 5),
    ]
    graduated, remaining = consolidate_micro_clusters(
        micros,
        vecs,
        merge_threshold=0.85,
        enable_cannot_link_trips=True,
        enable_cohesion_guard=True,
        min_cohesion=0.80,
        min_member_sim=0.70,
    )
    assert len(graduated) == 1
    grad_keys = {r["media_key"] for r in graduated[0][0]}
    assert grad_keys == {f"F1_{i}" for i in range(3)} | {f"F2_{i}" for i in range(3)}

    # Nature + Vienna + Rome remain separate and unmerged
    rem_sets = [{r["media_key"] for r in members} for _, members, _, _, _ in remaining]
    assert {f"N_{i}" for i in range(3)} in rem_sets
    assert {f"V_{i}" for i in range(3)} in rem_sets
    assert {f"R_{i}" for i in range(3)} in rem_sets


def test_tail_aware_dynamic_min_album_size_graduates_tight_ongoing_theme(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.clustering.min_album_size = 35
    cfg.clustering.tail_aware_min_album_size = 6
    cfg.clustering.tail_aware_cohesion_bonus = 0.12
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.min_cluster_cohesion_raw = 0.78
    cfg.clustering.min_member_centroid_sim_raw = 0.72

    tight_vec = normalize_vector(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32))
    with Database(Path(cfg.paths.db_path)) as db:
        for i in range(7):
            mk = f"ESPRESSO_{i}"
            db.upsert_photos_batch(
                [
                    RpcLibraryItem(
                        media_key=mk,
                        dedup_key=f"D_{mk}",
                        thumbnail_url=f"https://lh3.googleusercontent.com/{mk}",
                        is_video=False,
                    )
                ],
                status_override_map={mk: "analyzed"},
            )
            db.save_vision_analyses_batch(
                [
                    {
                        "media_key": mk,
                        "visual_summary": "Üçüncü dalga kahve demleme ve espresso fincanı",
                        "theme": "Kahve Demleme",
                        "suggested_album": "Kahve Demleme Sanatı",
                        "tags": ["kahve", "espresso", "barista"],
                        "primary_domain": "food",
                        "social_context": "solo",
                        "activity_label": "kahve demleme",
                        "is_noise": 0,
                        "noise_type": "none",
                        "confidence": 0.95,
                        "model_used": "fake",
                    }
                ]
            )
            db.update_photo_embeddings_batch(
                [(pack_vector(tight_vec), mk)],
                embedding_model="gemini-embedding-001",
                embedding_dim=4,
            )

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(
                proposals=[
                    ClusterNameProposal(
                        cluster_id="U1",
                        album_title="Kahve Demleme Sanatı",
                        supporting_tags=["kahve", "espresso"],
                    )
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert len(doc.actions) == 7
    assert all(a.action_type == "create_and_add" for a in doc.actions)
    assert all(a.target_album_title == "Kahve Demleme Sanatı" for a in doc.actions)


def test_pending_micro_clusters_buffer_persists_and_graduates_on_run2(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.clustering.min_album_size = 5
    cfg.clustering.tail_aware_min_album_size = 5
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.enable_pending_micro_buffer = True
    cfg.clustering.merge_min_similarity = 0.85

    vec = normalize_vector(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32))

    def _insert_photos(db: Database, start: int, count: int) -> None:
        for i in range(start, start + count):
            mk = f"HIKE_{i}"
            db.upsert_photos_batch(
                [
                    RpcLibraryItem(
                        media_key=mk,
                        dedup_key=f"D_{mk}",
                        thumbnail_url=f"https://lh3.googleusercontent.com/{mk}",
                        is_video=False,
                    )
                ],
                status_override_map={mk: "analyzed"},
            )
            db.save_vision_analyses_batch(
                [
                    {
                        "media_key": mk,
                        "visual_summary": "Orman içi yürüyüş patikası ve çam ağaçları",
                        "theme": "Doğa Yürüyüşü",
                        "suggested_album": "Orman Patikaları",
                        "tags": ["orman", "patika", "yürüyüş"],
                        "primary_domain": "nature",
                        "social_context": "solo",
                        "activity_label": "orman yürüyüşü",
                        "is_noise": 0,
                        "noise_type": "none",
                        "confidence": 0.92,
                        "model_used": "fake",
                    }
                ]
            )
            db.update_photo_embeddings_batch(
                [(pack_vector(vec), mk)],
                embedding_model="gemini-embedding-001",
                embedding_dim=4,
            )

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            resp = ClusterNamingResponse(
                proposals=[
                    ClusterNameProposal(
                        cluster_id="U1",
                        album_title="Orman Patikaları",
                        supporting_tags=["orman", "patika"],
                    )
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    # Run 1: only 3 photos (< min_album_size=5) -> buffered into pending_micro_clusters
    with Database(Path(cfg.paths.db_path)) as db:
        _insert_photos(db, 0, 3)

    doc1 = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert all(a.action_type == "unassigned_review" for a in doc1.actions)
    with Database(Path(cfg.paths.db_path)) as db:
        pending1 = db.get_pending_micro_clusters()
        assert len(pending1) == 1
        assert pending1[0]["member_count"] == 3
        assert pending1[0]["primary_domain"] == "nature"

    # Run 2: 3 more compatible photos arrive (total 6 >= 5) -> graduates into create_and_add & clears buffer
    with Database(Path(cfg.paths.db_path)) as db:
        _insert_photos(db, 3, 3)

    doc2 = run_plan(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    assert len(doc2.actions) == 6
    assert all(a.action_type == "create_and_add" for a in doc2.actions)
    assert all(a.target_album_title == "Orman Patikaları" for a in doc2.actions)
    with Database(Path(cfg.paths.db_path)) as db:
        assert db.get_pending_micro_clusters() == []


def test_hysteresis_csls_margin_prevents_borderline_album_oscillation(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    cfg.clustering.enable_abtt_csls = True
    cfg.clustering.abtt_min_samples = 4
    cfg.clustering.abtt_top_components = 0
    cfg.clustering.existing_album_min_similarity = 0.70
    cfg.clustering.merge_min_similarity = 0.70
    cfg.clustering.csls_auto_match_threshold = 0.05
    cfg.clustering.hysteresis_csls_margin = 0.15

    # Two close albums A and B, plus 12 photos (one borderline photo slightly closer to B than A)
    vec_a = normalize_vector(np.array([0.82, 0.57, 0.0, 0.0], dtype=np.float32))
    vec_b = normalize_vector(np.array([0.78, 0.62, 0.0, 0.0], dtype=np.float32))
    vec_c = normalize_vector(np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32))
    # Borderline photo leans slightly more toward B than A (~0.01 diff)
    vec_border = normalize_vector(np.array([0.79, 0.61, 0.0, 0.0], dtype=np.float32))

    with Database(Path(cfg.paths.db_path)) as db:
        db.conn.executemany(
            """
            INSERT INTO albums (album_media_key, title, url, item_count, is_shared, is_thematic_eligible, source, centroid_blob, embedding_model, embedding_dim)
            VALUES (?, ?, ?, 20, 0, 1, 'existing', ?, 'gemini-embedding-001', 4)
            """,
            [
                ("ALB_A", "Sahil Yürüyüşleri", "https://photos.google.com/album/ALB_A", pack_vector(vec_a)),
                ("ALB_B", "Deniz Manzaraları", "https://photos.google.com/album/ALB_B", pack_vector(vec_b)),
                ("ALB_C", "Dağ Kampları", "https://photos.google.com/album/ALB_C", pack_vector(vec_c)),
            ],
        )
        db.conn.commit()
        photos_spec = [("P_BORDER", vec_border)] + [
            (f"P_A_{i}", vec_a) for i in range(4)
        ] + [
            (f"P_B_{i}", vec_b) for i in range(4)
        ] + [
            (f"P_C_{i}", vec_c) for i in range(4)
        ]
        for mk, vec in photos_spec:
            db.upsert_photos_batch(
                [
                    RpcLibraryItem(
                        media_key=mk,
                        dedup_key=f"D_{mk}",
                        thumbnail_url=f"https://lh3.googleusercontent.com/{mk}",
                        is_video=False,
                    )
                ],
                status_override_map={mk: "analyzed"},
            )
            db.save_vision_analyses_batch(
                [
                    {
                        "media_key": mk,
                        "visual_summary": "Sahil kenarı yürüyüşü",
                        "theme": "Sahil",
                        "suggested_album": "Sahil",
                        "tags": ["sahil", "deniz"],
                        "primary_domain": "nature",
                        "social_context": "solo",
                        "activity_label": "yürüyüş",
                        "is_noise": 0,
                        "noise_type": "none",
                        "confidence": 0.9,
                        "model_used": "fake",
                    }
                ]
            )
            db.update_photo_embeddings_batch(
                [(pack_vector(vec), mk)],
                embedding_model="gemini-embedding-001",
                embedding_dim=4,
            )

        # Simulate a prior pending plan where P_BORDER was already assigned to ALB_A
        db.conn.execute(
            """
            INSERT INTO plan_actions (plan_run_id, media_key, action_type, target_album_title, target_album_key, similarity_score, execution_status)
            VALUES ('prev_run', 'P_BORDER', 'add_to_existing', 'Sahil Yürüyüşleri', 'ALB_A', 0.99, 'pending')
            """
        )
        db.conn.commit()

    doc = run_plan(cfg)
    by_key = {a.media_key: a for a in doc.actions}
    assert by_key["P_BORDER"].action_type == "add_to_existing"
    # Hysteresis keeps P_BORDER on ALB_A instead of oscillating to ALB_B
    assert by_key["P_BORDER"].target_album_key == "ALB_A"


def test_theme_density_cut_and_fixed_mode():
    from src.clustering import apply_cohesion_guard, density_threshold

    assert density_threshold(np.ones(7), .6) == .6
    assert density_threshold(np.array([np.nan] * 9), .6) == .6
    assert density_threshold(np.linspace(.2, .9, 20), .6) == .6
    assert .6 < density_threshold(np.ones(20), .6) <= .681
    rows = [{"media_key": str(i)} for i in range(21)]
    vectors = {str(i): np.array([1., 0.]) for i in range(20)}
    vectors["20"] = np.array([.6, .8])
    kwargs = dict(min_album_size=8, min_cohesion=.6, min_member_sim=.6)
    assert not apply_cohesion_guard(rows, vectors, **kwargs)[1]
    assert apply_cohesion_guard(rows, vectors, adaptive=True, **kwargs)[1] == rows[-1:]
