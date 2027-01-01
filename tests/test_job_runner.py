"""Offline tests for allowlisted web job runner and preview control center endpoints."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from src.config import AppConfig
from src.job_runner import (
    BackgroundJobManager,
    JobBusyError,
    build_allowlisted_cli_args,
    strip_ansi,
)
from src.preview_report import create_preview_http_server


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
    cfg.ensure_directories()
    return cfg


def test_build_allowlisted_cli_args_validation() -> None:
    assert strip_ansi("\x1b[32mOK\x1b[0m") == "OK"

    assert build_allowlisted_cli_args("scan", {"limit": 100, "resume": True}) == [
        "scan",
        "--limit",
        "100",
        "--resume",
        "--config",
        "config.yaml",
    ]
    assert build_allowlisted_cli_args("scan", {"limit": 500, "resume": False}) == [
        "scan",
        "--limit",
        "500",
        "--config",
        "config.yaml",
    ]
    assert build_allowlisted_cli_args("plan", {"only_cached_embeddings": True}) == [
        "plan",
        "--only-cached-embeddings",
        "--config",
        "config.yaml",
    ]
    assert build_allowlisted_cli_args("execute", {"confirmed": True}) == [
        "execute",
        "--execute",
        "--config",
        "config.yaml",
    ]
    for maint in ("init-login", "sync-albums", "audit-albums", "doctor", "estimate", "backfill-metadata"):
        assert build_allowlisted_cli_args(maint, {}) == [maint, "--config", "config.yaml"]
    assert build_allowlisted_cli_args("geo-enrich", {}) == [
        "geo-enrich",
        "--no-download",
        "--config",
        "config.yaml",
    ]
    assert build_allowlisted_cli_args("cleanup", {}) == [
        "cleanup",
        "--execute",
        "--config",
        "config.yaml",
    ]

    with pytest.raises(ValueError, match="İzin verilmeyen"):
        build_allowlisted_cli_args("rm -rf /", {})

    with pytest.raises(ValueError, match="onay"):
        build_allowlisted_cli_args("execute", {"confirmed": False})

    with pytest.raises(ValueError, match="kümeleme"):
        build_allowlisted_cli_args("plan", {"cluster_algorithm": "bad_algo"})


def test_background_job_manager_single_active_lock_and_ansi_strip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mgr = BackgroundJobManager(workdir=tmp_path, config_path=tmp_path / "config.yaml")

    real_popen = subprocess.Popen

    def fake_popen(cmd, **kwargs):
        del cmd, kwargs
        return real_popen(
            [
                sys.executable,
                "-c",
                "import sys, time; print('\\x1b[32mhello\\x1b[0m', flush=True); time.sleep(0.25); print('done', flush=True)",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    job = mgr.start_job("doctor", {})
    assert job["status"] == "running"
    assert job["action"] == "doctor"

    with pytest.raises(JobBusyError):
        mgr.start_job("estimate", {})

    deadline = time.monotonic() + 5.0
    snap = mgr.get_snapshot()
    while snap["active_job"] is not None and time.monotonic() < deadline:
        time.sleep(0.05)
        snap = mgr.get_snapshot()

    assert snap["active_job"] is None
    last = snap["last_job"]
    assert last is not None
    assert last["status"] == "completed"
    assert last["exit_code"] == 0
    assert "hello" in last["logs"]
    assert "done" in last["logs"]
    assert all("\x1b" not in line for line in last["logs"])


def test_serve_mode_works_without_existing_plan_json(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    assert not Path(cfg.paths.plan_path).exists()

    server, _plan_path, _html_path = create_preview_http_server(
        cfg,
        port=0,
        config_path=tmp_path / "config.yaml",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
        assert 'id="jobs-btn"' in html
        assert 'id="jobs-modal"' in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_http_jobs_endpoints_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = _make_cfg(tmp_path)

    real_popen = subprocess.Popen

    def fake_popen(cmd, **kwargs):
        del cmd, kwargs
        return real_popen(
            [sys.executable, "-c", "import time; print('working', flush=True); time.sleep(0.4)"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    server, _plan_path, _html_path = create_preview_http_server(
        cfg,
        port=0,
        config_path=tmp_path / "config.yaml",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        base = f"http://127.0.0.1:{port}"

        with urllib.request.urlopen(f"{base}/api/jobs", timeout=5) as resp:
            assert resp.status == 200
            snap = json.loads(resp.read().decode("utf-8"))
        assert snap["ok"] is True
        assert snap["active_job"] is None

        csrf_headers = {
            "Content-Type": "application/json",
            "X-CSRF-Token": server.csrf_token,
        }

        bad_req = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps({"action": "execute", "options": {"confirmed": False}}).encode("utf-8"),
            headers=csrf_headers,
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 400

        run_req = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps({"action": "doctor", "options": {}}).encode("utf-8"),
            headers=csrf_headers,
            method="POST",
        )
        with urllib.request.urlopen(run_req, timeout=5) as resp:
            assert resp.status == 202
            started = json.loads(resp.read().decode("utf-8"))
        assert started["ok"] is True
        assert started["job"]["action"] == "doctor"

        cancel_req = urllib.request.Request(
            f"{base}/api/jobs/cancel",
            data=b"{}",
            headers=csrf_headers,
            method="POST",
        )
        with urllib.request.urlopen(cancel_req, timeout=5) as resp:
            assert resp.status == 200
            cancelled = json.loads(resp.read().decode("utf-8"))
        assert cancelled["ok"] is True
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_preview_server_security_host_csrf_owasp_and_execute_nonce(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _make_cfg(tmp_path)
    # Create an SVG file inside preview root to verify static extension allowlist blocks it
    (tmp_path / "evil.svg").write_text("<svg onload=alert(1)></svg>", encoding="utf-8")

    real_popen = subprocess.Popen

    def fake_popen(cmd, **kwargs):
        del cmd, kwargs
        return real_popen(
            [sys.executable, "-c", "print('exec-ok', flush=True)"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    server, _plan_path, _html_path = create_preview_http_server(
        cfg,
        port=0,
        config_path=tmp_path / "config.yaml",
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        base = f"http://127.0.0.1:{port}"
        csrf_token = server.csrf_token

        # 1. OWASP headers on HTML response + meta csrf-token
        with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("X-Content-Type-Options") == "nosniff"
            assert resp.headers.get("X-Frame-Options") == "DENY"
            assert resp.headers.get("Referrer-Policy") == "no-referrer"
            assert resp.headers.get("Cross-Origin-Resource-Policy") == "same-origin"
            csp = resp.headers.get("Content-Security-Policy") or ""
            assert "frame-ancestors 'none'" in csp
            assert "script-src 'nonce-" in csp
            html = resp.read().decode("utf-8")
            assert f'content="{csrf_token}"' in html

        # 2. DNS Rebinding: spoofed Host header rejected with 403
        rebind_req = urllib.request.Request(
            f"{base}/api/jobs",
            headers={"Host": f"evil.example:{port}"},
            method="GET",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(rebind_req, timeout=5)
        assert exc_info.value.code == 403

        # 3. Disallowed static extension (.svg) blocked with 403
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/evil.svg", timeout=5)
        assert exc_info.value.code == 403

        # 4. 4-layer CSRF shield on POST /api/jobs/run
        payload = json.dumps({"action": "doctor", "options": {}}).encode("utf-8")

        # 4a. Cross-site Sec-Fetch-Site -> 403
        req_sfs = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "X-CSRF-Token": csrf_token,
                "Sec-Fetch-Site": "cross-site",
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_sfs, timeout=5)
        assert exc_info.value.code == 403

        # 4b. Foreign Origin -> 403
        req_origin = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "X-CSRF-Token": csrf_token,
                "Origin": "https://attacker.example",
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_origin, timeout=5)
        assert exc_info.value.code == 403

        # 4c. Simple-request text/plain -> 415
        req_plain = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=payload,
            headers={
                "Content-Type": "text/plain",
                "X-CSRF-Token": csrf_token,
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_plain, timeout=5)
        assert exc_info.value.code == 415

        # 4d. Missing X-CSRF-Token -> 403
        req_no_tok = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_no_tok, timeout=5)
        assert exc_info.value.code == 403

        # 5. Single-use execute confirmation nonce
        exec_no_nonce = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps({"action": "execute", "options": {"confirmed": True}}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf_token},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(exec_no_nonce, timeout=5)
        assert exc_info.value.code == 403

        tok_req = urllib.request.Request(
            f"{base}/api/execute-token",
            data=json.dumps({"plan_run_id": "plan_sec_1"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf_token},
            method="POST",
        )
        plan = {"plan_run_id": "plan_sec_1", "generated_at": "2026-01-01", "total_photos": 0}
        _plan_path.write_text(json.dumps(plan), encoding="utf-8")
        with urllib.request.urlopen(tok_req, timeout=5) as resp:
            tok_data = json.loads(resp.read().decode("utf-8"))
        assert tok_data["ok"] is True
        exec_nonce = tok_data["execute_token"]

        exec_once = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps(
                {"action": "execute", "options": {"confirmed": True, "execute_token": exec_nonce}}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf_token},
            method="POST",
        )
        _plan_path.write_text(json.dumps(dict(plan, total_photos=1)), encoding="utf-8")
        with pytest.raises(urllib.error.HTTPError) as stale:
            urllib.request.urlopen(exec_once, timeout=5)
        assert stale.value.code == 403
        with urllib.request.urlopen(tok_req, timeout=5) as resp:
            exec_nonce = json.load(resp)["execute_token"]
        exec_once.data = json.dumps({
            "action": "execute", "options": {"confirmed": True, "execute_token": exec_nonce}
        }).encode()
        with urllib.request.urlopen(exec_once, timeout=5) as resp:
            assert resp.status == 202

        # Wait briefly for fake job to finish, then verify replaying same execute_token is rejected
        time.sleep(0.15)
        exec_replay = urllib.request.Request(
            f"{base}/api/jobs/run",
            data=json.dumps(
                {"action": "execute", "options": {"confirmed": True, "execute_token": exec_nonce}}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf_token},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(exec_replay, timeout=5)
        assert exc_info.value.code == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
