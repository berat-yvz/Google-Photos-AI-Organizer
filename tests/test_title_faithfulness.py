"""Offline unit tests for WP-2.1: title faithfulness, toponym shield, c-TF-IDF, MMR & batch naming."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np

from src.cluster_planner import (
    GeminiPlannerService,
    _select_representative_summaries,
    attach_ctfidfs_to_briefs,
    build_grounded_fallback_title,
    verify_cluster_title_faithfulness,
)
from src.config import AppConfig
from src.geo_intelligence import OfflineGeoResolver, expand_toponym_aliases
from src.models import ClusterNameProposal, ClusterNamingResponse
from src.safety import detect_ungrounded_toponyms, validate_album_title_quality


def test_detect_ungrounded_toponyms_blocks_hallucinated_city_and_allows_grounded() -> None:
    known = OfflineGeoResolver.from_seed_only().known_toponym_keys()

    # Hallucinated "Roma" when cluster has only İstanbul evidence
    ungrounded = detect_ungrounded_toponyms(
        "Roma Sokakları ve Kahve",
        {"istanbul": 8, "türkiye": 8},
        total_members=8,
        known_toponyms=known,
        min_ratio=0.20,
        alias_expander=expand_toponym_aliases,
    )
    assert ungrounded == ["Roma"]

    # Turkish apostrophe suffix handling ("Viyana'da")
    ungrounded_tr = detect_ungrounded_toponyms(
        "Viyana'da Saray Yürüyüşleri",
        {"ankara": 10},
        total_members=10,
        known_toponyms=known,
        min_ratio=0.20,
        alias_expander=expand_toponym_aliases,
    )
    assert ungrounded_tr == ["Viyana'da"]

    # Grounded bilingual exonym: evidence has "Vienna" (GeoNames), title uses Turkish "Viyana"
    grounded_bilingual = detect_ungrounded_toponyms(
        "Viyana Mimari Keşifleri",
        {"vienna": 6, "austria": 6},
        total_members=8,
        known_toponyms=known,
        min_ratio=0.20,
        alias_expander=expand_toponym_aliases,
    )
    assert grounded_bilingual == []

    # Insufficient support ratio (1 out of 10 < 20%) is still flagged
    weak_support = detect_ungrounded_toponyms(
        "Paris Gezisi",
        {"paris": 1, "istanbul": 9},
        total_members=10,
        known_toponyms=known,
        min_ratio=0.20,
        alias_expander=expand_toponym_aliases,
    )
    assert weak_support == ["Paris"]


def test_validate_album_title_quality_enforces_rules() -> None:
    ok, _ = validate_album_title_quality("Kapadokya Vadi Yürüyüşleri", language="tr")
    assert ok

    # Rejects dates
    ok_date, reason_date = validate_album_title_quality("Temmuz 2025 Tatili", language="tr")
    assert not ok_date
    assert reason_date

    # Rejects generic/catchall
    ok_gen, _ = validate_album_title_quality("Seyahat ve Geziler", language="tr")
    assert not ok_gen
    ok_catch, _ = validate_album_title_quality("Genel Anılar", language="tr")
    assert not ok_catch

    # Rejects >6 words
    ok_long, _ = validate_album_title_quality("Çok Uzun Bir İsimlendirme Örneği Albüm Başlığı", language="tr")
    assert not ok_long

    # Rejects duplicates with Turkish İ/ı casefold
    ok_dup, _ = validate_album_title_quality(
        "İSTANBUL KAFELERİ",
        language="tr",
        existing_titles=["istanbul kafeleri"],
    )
    assert not ok_dup


def test_verify_cluster_title_faithfulness_and_grounded_fallback() -> None:
    members = [
        {
            "media_key": f"M{i}",
            "theme": "Kahve ve Kitap",
            "suggested_album": "Kafe ve Okuma Köşeleri",
            "tags_json": json.dumps(["kahve", "espresso", "kitap", "kafe"]),
            "visual_summary": "Ahşap masada latte ve açık roman kitabı",
            "activity_label": "kafe okuma",
            "primary_domain": "food",
            "location_name": "Kadıköy",
            "geo_city": "İstanbul",
            "geo_country": "TR",
        }
        for i in range(6)
    ]
    brief = {
        "cluster_id": "U1",
        "top_themes": ["Kahve ve Kitap"],
        "top_suggested_albums": ["Kafe ve Okuma Köşeleri"],
        "top_tags": ["kahve", "espresso", "kitap", "kafe"],
        "top_locations": ["Kadıköy"],
        "distinctive_tags": ["espresso", "kitap", "kafe"],
    }

    # Hallucinated city blocked
    ok_roma, reason_roma = verify_cluster_title_faithfulness("Roma Kafeleri", members, brief)
    assert not ok_roma
    assert "Roma" in (reason_roma or "")

    # Completely off-topic hallucination blocked
    ok_off, _ = verify_cluster_title_faithfulness("Kayak ve Snowboard Pistleri", members, brief)
    assert not ok_off

    # Grounded title accepted
    ok_good, _ = verify_cluster_title_faithfulness(
        "Kahve ve Kitap Molaları",
        members,
        brief,
        supporting_tags=["kahve", "kitap"],
    )
    assert ok_good

    # Deterministic fallback is always faithful and valid
    fb = build_grounded_fallback_title(brief, archetype="ongoing_theme", language="tr")
    assert fb == "Kafe ve Okuma Köşeleri"
    ok_fb, _ = verify_cluster_title_faithfulness(fb, members, brief)
    assert ok_fb


def test_attach_ctfidfs_highlights_cluster_distinctive_terms() -> None:
    c1 = [
        {"tags_json": json.dumps(["doğa", "manzara", "şelale", "kanyon"]), "theme": "Doğa"}
        for _ in range(5)
    ]
    c2 = [
        {"tags_json": json.dumps(["doğa", "manzara", "plaj", "sörf"]), "theme": "Doğa"}
        for _ in range(5)
    ]
    briefs = [
        {"cluster_id": "C1", "top_tags": ["doğa", "manzara", "şelale", "kanyon"]},
        {"cluster_id": "C2", "top_tags": ["doğa", "manzara", "plaj", "sörf"]},
    ]
    attach_ctfidfs_to_briefs(briefs, {"C1": c1, "C2": c2}, top_k=4)

    # Unique terms ("şelale"/"kanyon" and "plaj"/"sörf") must outrank shared terms ("doğa"/"manzara")
    assert set(briefs[0]["distinctive_tags"][:2]) == {"şelale", "kanyon"}
    assert set(briefs[1]["distinctive_tags"][:2]) == {"plaj", "sörf"}


def test_mmr_representative_summaries_balance_medoid_and_diversity() -> None:
    rows = [
        {"media_key": "K0", "visual_summary": "Medoid orman yürüyüşü", "taken_at_ms": 1000},
        {"media_key": "K1", "visual_summary": "Medoid neredeyse kopya orman", "taken_at_ms": 2000},
        {"media_key": "K2", "visual_summary": "Şelale kenarı mola", "taken_at_ms": 3000},
        {"media_key": "K3", "visual_summary": "Zirve gün batımı manzarası", "taken_at_ms": 4000},
    ]
    # All 4 share the core theme axis (dim 0), while K0/K1 are near-duplicates and K2/K3 are distinct sub-aspects
    v0 = np.array([0.75, 0.66, 0.0, 0.0], dtype=np.float32)
    v1 = np.array([0.75, 0.65, 0.05, 0.05], dtype=np.float32)
    v2 = np.array([0.75, 0.0, 0.66, 0.0], dtype=np.float32)
    v3 = np.array([0.75, 0.0, 0.0, 0.66], dtype=np.float32)
    vecs = {
        "K0": v0 / np.linalg.norm(v0),
        "K1": v1 / np.linalg.norm(v1),
        "K2": v2 / np.linalg.norm(v2),
        "K3": v3 / np.linalg.norm(v3),
    }

    selected = _select_representative_summaries(rows, vectors_by_key=vecs, max_samples=3, mmr_lambda=0.65)
    assert len(selected) == 3
    # First pick is medoid (K0 or K1), next two picks MUST include diverse K2 and K3 rather than both K0+K1!
    assert "Şelale kenarı mola" in selected
    assert "Zirve gün batımı manzarası" in selected


def test_name_umbrella_clusters_chunks_large_batches_deterministically() -> None:
    calls: list[str] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            prompt_text = contents if isinstance(contents, str) else "\n".join(str(c) for c in contents)
            calls.append(prompt_text)
            # Extract cluster IDs present in this chunk
            proposals = []
            for idx in range(35):
                cid = f"U{idx:02d}"
                if f'"{cid}"' in prompt_text:
                    proposals.append(
                        ClusterNameProposal(
                            cluster_id=cid,
                            album_title=f"Tema {idx:02d}",
                            supporting_tags=[f"etiket_{idx:02d}"],
                        )
                    )
            resp = ClusterNamingResponse(proposals=proposals)
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    svc = GeminiPlannerService(AppConfig(), genai_client=SimpleNamespace(models=FakeModels()))
    briefs = [{"cluster_id": f"U{i:02d}", "top_tags": [f"etiket_{i:02d}"]} for i in range(32)]
    out = svc.name_umbrella_clusters(briefs, ["Zeta", "Alfa"], batch_size=15)

    assert len(calls) == 3  # 15 + 15 + 2
    assert len(out) == 32
    assert svc.last_naming_proposals["U00"].supporting_tags == ["etiket_00"]
    # Existing titles sorted deterministically in prompt
    assert '["Alfa", "Zeta"]' in calls[0]
