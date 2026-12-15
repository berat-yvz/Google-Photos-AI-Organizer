"""Offline tests for 100% free-tier multi-model fallback chain and 100K multi-cycle autopilot."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

from src.config import AppConfig, load_config
from src.job_runner import BackgroundJobManager, build_autopilot_steps
from src.models import GridCellAnalysis
from src.vision_analyzer import GeminiVisionService


def _wait_idle(mgr: BackgroundJobManager, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = mgr.get_snapshot()
        if snap["active_job"] is None and snap["last_job"] is not None:
            return snap["last_job"]
        time.sleep(0.05)
    raise TimeoutError("Job did not finish in time")


def test_multimodel_free_tier_fallback_chain_with_sticky_circuit_breaker() -> None:
    cfg = AppConfig()
    cfg.vision.model = "gemini-3.5-flash-lite"
    cfg.vision.fallback_models = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
    cfg.vision.fallback_model = "gemma-4-31b-it"
    cfg.vision.max_retries = 1

    calls: list[str] = []

    class FakeModels:
        def generate_content(self, *, model: str, contents, config):
            calls.append(model)
            if model == "gemini-3.5-flash-lite":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: PerDay quota exceeded")
            if model == "gemini-2.5-flash-lite":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: PerDay quota exceeded")
            return SimpleNamespace(
                parsed=GridCellAnalysis(
                    cell="R1C1",
                    visual_summary="Boğaz manzarası",
                    theme="İstanbul Boğazı",
                    tags=["boğaz", "deniz"],
                    primary_domain="travel",
                    social_context="none",
                    activity_label="gezi",
                    suggested_album="İstanbul Boğazı",
                    is_noise=False,
                    noise_type="none",
                    confidence=0.95,
                ),
                usage_metadata=None,
            )

    svc = GeminiVisionService(cfg, genai_client=SimpleNamespace(models=FakeModels()))
    # First call cascades through model 1 -> model 2 -> succeeds on model 3
    res1 = svc._call_structured(
        contents=["test"],
        system_instruction="sys",
        response_schema=GridCellAnalysis,
        resolution_level="LOW",
    )
    assert res1.theme == "İstanbul Boğazı"
    assert svc.last_model_used == "gemini-2.5-flash"
    assert calls == ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.5-flash"]

    # Second call MUST skip both exhausted models immediately via sticky circuit breaker
    calls.clear()
    res2 = svc._call_structured(
        contents=["test2"],
        system_instruction="sys",
        response_schema=GridCellAnalysis,
        resolution_level="LOW",
    )
    assert res2.theme == "İstanbul Boğazı"
    assert calls == ["gemini-2.5-flash"]


def test_autopilot_supports_50k_scan_and_multi_cycle_execution(tmp_path: Path) -> None:
    steps = build_autopilot_steps({"scan_limit": 50000}, config_path=tmp_path / "config.yaml")
    scan_step = next(s for s in steps if s["action"] == "scan")
    assert "50000" in scan_step["args"]

    counter_file = tmp_path / "count.txt"

    def fake_cmd(cli_args: list[str]) -> list[str]:
        return [
            sys.executable,
            "-c",
            (
                "import pathlib; p=pathlib.Path(r'"
                + str(counter_file)
                + "'); n=int(p.read_text()) if p.exists() else 0; "
                "p.write_text(str(n+1)); print('cycle_run', n+1)"
            ),
        ]

    mgr = BackgroundJobManager(workdir=tmp_path, cmd_builder=fake_cmd)
    mgr.start_autopilot(
        {"max_cycles": 2, "cycle_wait_sec": 0.1, "step_timeout_sec": 10.0, "idle_timeout_sec": 5.0},
        custom_steps=[{"action": "cleanup", "args": ["ok"]}],
    )
    job = _wait_idle(mgr)
    assert job["status"] == "completed"
    assert int(counter_file.read_text(encoding="utf-8")) == 2


def test_workspace_config_has_free_tier_100k_optimizations() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root / "config.yaml")
    assert cfg.vision.embedding_output_dim == 768
    assert len(cfg.vision.fallback_models) >= 3
    assert "gemma-4-31b-it" in cfg.vision.fallback_models
