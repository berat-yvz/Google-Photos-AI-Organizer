"""Offline tests for WP-3.3: sticky circuit breaker, prefix caching, partial JSON recovery, telemetry, decision cache & LocalStudentRouter."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from src.cluster_planner import GeminiPlannerService
from src.config import AppConfig
from src.database import Database
from src.models import (
    BorderlineJudgeResponse,
    BorderlineMatchDecision,
    ClusterNameProposal,
    ClusterNamingResponse,
    ContactSheetResponse,
    GridCellAnalysis,
)
from src.vision_analyzer import (
    GeminiVisionService,
    LocalStudentRouter,
    extract_usage_telemetry,
    parse_contact_sheet_partial,
)


def _make_sample_jpg(path: Path) -> Path:
    img = Image.new("RGB", (64, 64), color=(120, 160, 200))
    img.save(path, format="JPEG")
    return path


def test_sticky_circuit_breaker_and_prefix_caching_order(tmp_path: Path) -> None:
    cfg = AppConfig()
    cfg.vision.model = "gemini-3.5-flash-lite"
    cfg.vision.fallback_model = "gemma-4-31b-it"
    cfg.vision.max_retries = 1

    called_models: list[str] = []
    captured_contents: list[list[object]] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            called_models.append(model)
            captured_contents.append(list(contents))
            if model == "gemini-3.5-flash-lite":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: Requests per day (perDay) limit reached")
            parsed = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="R1C1",
                        visual_summary="Sahilde gün batımı",
                        primary_domain="nature",
                        social_context="none",
                        activity_label="sahil yürüyüşü",
                        theme="Sahil",
                        tags=["sahil", "deniz"],
                        suggested_album="Sahil Yürüyüşleri",
                        matched_existing_album="",
                        is_noise=False,
                        noise_type="none",
                        confidence=0.92,
                    )
                ]
            )
            usage = SimpleNamespace(
                prompt_token_count=1000,
                candidates_token_count=200,
                cached_content_token_count=750,
            )
            return SimpleNamespace(parsed=parsed, text=parsed.model_dump_json(), usage_metadata=usage)

    svc = GeminiVisionService(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    sheet = _make_sample_jpg(tmp_path / "sheet.jpg")
    # Pass albums in unsorted order to verify deterministic sorting in static prefix
    albums = [
        {"title": "Zeta Dağları", "item_count": 12, "summary": ""},
        {"title": "Alfa Sahili", "item_count": 20, "summary": ""},
    ]

    # Call 1: hits daily 429 on primary, switches to fallback
    res1 = svc.analyze_contact_sheet(sheet, [("R1C1", "ipucu")], albums)
    assert "R1C1" in res1
    assert called_models == ["gemini-3.5-flash-lite", "gemma-4-31b-it"]

    # Implicit Prefix Caching: contents[0] MUST be static sorted albums catalog; contents[1] is image; contents[2] is dynamic hints
    first_contents = captured_contents[0]
    assert isinstance(first_contents[0], str)
    assert first_contents[0].index("Alfa Sahili") < first_contents[0].index("Zeta Dağları")
    assert not isinstance(first_contents[1], str)  # image Part
    assert isinstance(first_contents[2], str) and "R1C1" in first_contents[2]

    # Call 2 & Call 3: sticky circuit breaker sends ZERO requests to primary!
    svc.analyze_contact_sheet(sheet, [("R1C1", "ipucu 2")], albums)
    svc.analyze_single_photo(sheet, "tekil ipucu", albums)
    assert called_models == [
        "gemini-3.5-flash-lite",
        "gemma-4-31b-it",
        "gemma-4-31b-it",
        "gemma-4-31b-it",
    ]
    assert svc.fallback_used_count == 3

    # Usage telemetry does not double-count cached tokens
    tel = extract_usage_telemetry(
        SimpleNamespace(
            usage_metadata=SimpleNamespace(
                prompt_token_count=1000,
                candidates_token_count=200,
                cached_content_token_count=750,
            )
        ),
        model_name="gemini-3.5-flash-lite",
        latency_ms=420,
    )
    assert tel["input_tokens"] == 1000
    assert tel["cached_tokens"] == 750
    assert tel["uncached_input_tokens"] == 250
    assert tel["output_tokens"] == 200
    assert tel["latency_ms"] == 420
    # 250*0.10 + 750*0.025 + 200*0.40 = 25 + 18.75 + 80 = 123.75 / 1_000_000 = 0.000124
    assert abs(tel["cost_usd"] - 0.000124) < 1e-6


def test_parse_contact_sheet_partial_recovers_8_of_9_valid_cells() -> None:
    good_cells = [
        {
            "cell": f"R{(i // 3) + 1}C{(i % 3) + 1}",
            "visual_summary": f"Kare {i}",
            "primary_domain": "nature",
            "social_context": "none",
            "activity_label": "yürüyüş",
            "theme": "Doğa",
            "tags": ["orman"],
            "suggested_album": "Orman Yürüyüşleri",
            "matched_existing_album": "",
            "is_noise": False,
            "noise_type": "none",
            "confidence": 0.9,
        }
        for i in range(8)
    ]
    bad_cell = {
        "cell": "R3C3",
        "primary_domain": "INVALID_ENUM_VALUE",
        "confidence": "not-a-float",
    }
    raw = json.dumps({"grid_evaluations": [*good_cells, bad_cell]}, ensure_ascii=False)
    recovered = parse_contact_sheet_partial(raw)
    assert len(recovered.grid_evaluations) == 8
    assert {c.cell for c in recovered.grid_evaluations} == {
        f"R{(i // 3) + 1}C{(i % 3) + 1}" for i in range(8)
    }


def test_llm_decision_cache_eliminates_repeat_judge_and_naming_calls(tmp_path: Path) -> None:
    cfg = AppConfig()
    db_path = tmp_path / "cache.db"
    calls = {"judge": 0, "name": 0}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            if config.response_schema is BorderlineJudgeResponse:
                calls["judge"] += 1
                resp = BorderlineJudgeResponse(
                    decisions=[BorderlineMatchDecision(pair_id="J1", approved=True, reason="Uyumlu tema")]
                )
                return SimpleNamespace(parsed=resp, text=resp.model_dump_json())
            calls["name"] += 1
            resp = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Orman Patikaları", supporting_tags=["orman"])]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    svc = GeminiPlannerService(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    pairs = [{"pair_id": "J1", "photo_summary": "Orman yolu", "candidate_album": "Doğa"}]
    briefs = [{"cluster_id": "U1", "top_tags": ["orman", "patika"]}]

    with Database(db_path) as db:
        v1 = svc.judge_borderline_matches(pairs, db=db)
        v2 = svc.judge_borderline_matches(pairs, db=db)
        assert v1 == v2 == {"J1": (True, "Uyumlu tema")}
        assert calls["judge"] == 1  # Second run served 100% from SQLite llm_decision_cache

        n1 = svc.name_umbrella_clusters(briefs, ["Mevcut"], db=db)
        n2 = svc.name_umbrella_clusters(briefs, ["Mevcut"], db=db)
        assert n1 == n2 == {"U1": "Orman Patikaları"}
        assert calls["name"] == 1


def test_local_student_router_precision_gate_enforced() -> None:
    rng = np.random.default_rng(42)

    # 1. Noisy / unseparable data -> holdout precision < 0.95 -> MUST stay inactive!
    noisy_x = rng.standard_normal((600, 16)).astype(np.float32)
    noisy_y = [f"class_{i % 3}" for i in range(600)]
    router_noisy = LocalStudentRouter(min_confidence=0.80, min_holdout_precision=0.95)
    report_noisy = router_noisy.fit_from_embeddings(noisy_x, noisy_y, min_samples=500)
    assert report_noisy["active"] is False
    assert router_noisy.is_active is False
    assert router_noisy.predict_high_confidence(noisy_x[0]) is None

    # 2. Clean separable embeddings (>= 500 samples) -> passes >= 0.95 holdout gate -> activates!
    clean_x_list = []
    clean_y = []
    for cls_i, label in enumerate(("nature", "food", "architecture")):
        center = np.zeros(16, dtype=np.float32)
        center[cls_i * 4 : (cls_i + 1) * 4] = 3.0
        for _ in range(200):
            v = center + 0.15 * rng.standard_normal(16).astype(np.float32)
            v /= np.linalg.norm(v)
            clean_x_list.append(v)
            clean_y.append(label)
    clean_x = np.stack(clean_x_list)
    router_clean = LocalStudentRouter(min_confidence=0.90, min_holdout_precision=0.95)
    report_clean = router_clean.fit_from_embeddings(clean_x, clean_y, min_samples=500)
    assert report_clean["active"] is True
    assert report_clean["holdout_precision"] >= 0.95
    pred = router_clean.predict_high_confidence(clean_x[0])
    assert pred is not None
    assert pred[0] == "nature"
    assert pred[1] >= 0.90
