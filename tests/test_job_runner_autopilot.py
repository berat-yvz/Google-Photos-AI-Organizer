"""Offline tests for fault-tolerant overnight Autopilot in BackgroundJobManager & Preview UI."""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from src.config import AppConfig
from src.database import Database
from src.job_runner import BackgroundJobManager, build_autopilot_steps
from src.preview_report import create_preview_http_server


def _wait_until_idle(mgr: BackgroundJobManager, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = mgr.get_snapshot()
        if snap["active_job"] is None and snap["last_job"] is not None:
            return snap["last_job"]
        time.sleep(0.05)
    raise TimeoutError("Autopilot job did not finish in time")


def test_build_autopilot_steps_defaults_and_execute_guard(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    steps = build_autopilot_steps({"scan_limit": 3000}, config_path=cfg_path)
    actions = [s["action"] for s in steps]
    assert actions == [
        "sync-albums",
        "scan",
        "backfill-metadata",
        "geo-enrich",
        "analyze",
        "plan",
        "audit-albums",
        "cleanup",
    ]
    assert "execute" not in actions
    scan_step = next(s for s in steps if s["action"] == "scan")
    assert "3000" in scan_step["args"] and "--resume" in scan_step["args"]
    plan_step = next(s for s in steps if s["action"] == "plan")
    assert plan_step["fallback_args"] is not None
    assert "local_tfidf" in plan_step["fallback_args"]

    with pytest.raises(ValueError):
        build_autopilot_steps({"include_execute": True, "confirmed": False}, config_path=cfg_path)

    steps_exec = build_autopilot_steps(
        {"include_execute": True, "confirmed": True},
        config_path=cfg_path,
    )
    assert steps_exec[-1]["action"] == "execute"
    assert "--execute" in steps_exec[-1]["args"]


def test_autopilot_continues_after_error_and_uses_plan_fallback(tmp_path: Path) -> None:
    def fake_cmd(cli_args: list[str]) -> list[str]:
        mode = cli_args[0]
        if mode == "ok_step":
            return [sys.executable, "-c", "print('step ok')"]
        if mode == "fail_step":
            return [sys.executable, "-c", "import sys; print('boom'); sys.exit(1)"]
        if mode == "plan_primary":
            return [sys.executable, "-c", "import sys; print('quota 429'); sys.exit(1)"]
        if mode == "plan_fallback":
            return [sys.executable, "-c", "print('fallback local_tfidf ok')"]
        return [sys.executable, "-c", "print('done')"]

    mgr = BackgroundJobManager(workdir=tmp_path, cmd_builder=fake_cmd)
    mgr.start_autopilot(
        {"step_timeout_sec": 10.0, "idle_timeout_sec": 5.0},
        custom_steps=[
            {"action": "sync-albums", "args": ["ok_step"]},
            {"action": "analyze", "args": ["fail_step"]},
            {"action": "plan", "args": ["plan_primary"], "fallback_args": ["plan_fallback"]},
            {"action": "cleanup", "args": ["ok_step"]},
        ],
    )
    job = _wait_until_idle(mgr)
    assert job["status"] == "failed"
    assert job["exit_code"] == 2  # partial failure recorded while pipeline completed
    statuses = [(s["action"], s["status"]) for s in job["steps"]]
    assert statuses == [
        ("sync-albums", "completed"),
        ("analyze", "failed"),
        ("plan", "completed"),
        ("cleanup", "completed"),
    ]
    assert job["steps"][2]["note"] == "local_tfidf yedek"


def test_autopilot_recovers_from_hung_step_via_idle_watchdog(tmp_path: Path) -> None:
    def fake_cmd(cli_args: list[str]) -> list[str]:
        if cli_args[0] == "hang":
            return [sys.executable, "-c", "import time; time.sleep(15)"]
        return [sys.executable, "-c", "print('next step ran')"]

    mgr = BackgroundJobManager(workdir=tmp_path, cmd_builder=fake_cmd)
    mgr.start_autopilot(
        {"step_timeout_sec": 10.0, "idle_timeout_sec": 0.4},
        custom_steps=[
            {"action": "scan", "args": ["hang"]},
            {"action": "cleanup", "args": ["ok"]},
        ],
    )
    job = _wait_until_idle(mgr)
    assert job["status"] == "failed"
    assert job["steps"][0]["status"] == "timed_out"
    assert job["steps"][1]["status"] == "completed"


def test_autopilot_cancel_stops_active_and_marks_remaining_cancelled(tmp_path: Path) -> None:
    def fake_cmd(cli_args: list[str]) -> list[str]:
        if cli_args[0] == "slow":
            return [sys.executable, "-c", "import time; print('working', flush=True); time.sleep(15)"]
        return [sys.executable, "-c", "print('should not run')"]

    mgr = BackgroundJobManager(workdir=tmp_path, cmd_builder=fake_cmd)
    mgr.start_autopilot(
        {"step_timeout_sec": 30.0, "idle_timeout_sec": 30.0},
        custom_steps=[
            {"action": "analyze", "args": ["slow"]},
            {"action": "cleanup", "args": ["ok"]},
        ],
    )
    time.sleep(0.35)
    res = mgr.cancel_active_job()
    assert res["cancelled"] is True
    job = _wait_until_idle(mgr)
    assert job["status"] == "cancelled"
    assert job["steps"][0]["status"] == "cancelled"
    assert job["steps"][1]["status"] == "cancelled"


def test_autopilot_ui_markup_and_execute_token_enforcement(tmp_path: Path) -> None:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")

    with Database(Path(cfg.paths.db_path)):
        pass

    server, _, _ = create_preview_http_server(cfg, port=0, config_path=tmp_path / "config.yaml")
    csrf = server.csrf_token  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        base = f"http://127.0.0.1:{port}"

        with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert 'id="job-run-autopilot"' in html
            assert 'id="autopilot-steps-track"' in html

        # Autopilot with include_execute=True MUST be rejected without a fresh execute_token
        req = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps(
                {
                    "action": "autopilot",
                    "options": {"include_execute": True, "confirmed": True},
                }
            ).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Origin": base,
                "Sec-Fetch-Site": "same-origin",
                "X-CSRF-Token": csrf,
            },
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def test_autopilot_blocks_stale_plan_and_sanitizes_output(tmp_path):
    from src.job_runner import JobRecord, build_allowlisted_cli_args

    for value in ("false", 1, "true"):
        with pytest.raises(ValueError):
            build_allowlisted_cli_args("execute", {"confirmed": value})
        with pytest.raises(ValueError):
            build_autopilot_steps({"include_execute": value, "confirmed": True})
    job = JobRecord("id", "scan", [])
    job.logs.append("sample@example.com")
    assert "sample@example.com" not in job.to_dict()["logs"][0]
    calls = []

    def command(args):
        calls.append(args[0])
        return [sys.executable, "-c", "raise SystemExit(1)"]

    mgr = BackgroundJobManager(workdir=tmp_path, cmd_builder=command)
    mgr.start_autopilot({}, custom_steps=[
        {"action": "plan", "args": ["plan"]},
        {"action": "execute", "args": ["execute"]},
    ])
    result = _wait_until_idle(mgr)
    assert calls == ["plan"]
    assert result["status"] == "failed"
    assert result["steps"][1]["note"] == "Incomplete pipeline"
