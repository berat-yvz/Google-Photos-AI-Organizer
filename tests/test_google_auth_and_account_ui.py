"""Offline tests for auto-detected Google login, CDP loopback validation, and Web UI account APIs."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest

from src.auth_and_scraper import (
    _prepare_profile,
    get_google_account_status,
    is_loopback_cdp_url,
    mask_account_identifier,
    reset_google_browser_profile,
    run_init_login,
)
from src.config import AppConfig
from src.database import Database
from src.gphotos_rpc import AuthenticationRequiredError
from src.job_runner import build_allowlisted_cli_args
from src.models import WizGlobalData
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
    cfg.browser.profile_dir = str(tmp_path / "browser_profile")
    cfg.ensure_directories()
    return cfg


def _seed_profile_cookie(cfg: AppConfig) -> Path:
    cookie_file = cfg.resolve_path(cfg.browser.profile_dir) / "Default" / "Network" / "Cookies"
    cookie_file.parent.mkdir(parents=True, exist_ok=True)
    cookie_file.write_bytes(b"SQLite format 3\x00dummy")
    return cookie_file


def test_mask_account_identifier_and_loopback_cdp_validation() -> None:
    assert mask_account_identifier("demo.person@example.com") == "de***@example.com"
    assert mask_account_identifier("ab@example.com") == "a***@example.com"
    assert mask_account_identifier("") == ""
    assert mask_account_identifier("user123") == "us***"

    assert is_loopback_cdp_url("http://127.0.0.1:9222") is True
    assert is_loopback_cdp_url("http://localhost:9333") is True
    assert is_loopback_cdp_url("http://[::1]:9222") is True
    assert is_loopback_cdp_url("http://192.168.1.50:9222") is False
    assert is_loopback_cdp_url("https://evil.example.com:9222") is False
    assert is_loopback_cdp_url("http://127.0.0.1") is False
    assert is_loopback_cdp_url("file:///etc/passwd") is False


def test_job_runner_init_login_options_and_loopback_guard() -> None:
    assert build_allowlisted_cli_args("init-login", {}) == [
        "init-login",
        "--config",
        "config.yaml",
    ]
    assert build_allowlisted_cli_args(
        "init-login",
        {"check_only": True, "cdp_url": "http://127.0.0.1:9222", "timeout": 60},
    ) == [
        "init-login",
        "--check-only",
        "--cdp-url",
        "http://127.0.0.1:9222",
        "--timeout",
        "60",
        "--config",
        "config.yaml",
    ]
    with pytest.raises(ValueError, match="loopback"):
        build_allowlisted_cli_args("init-login", {"cdp_url": "http://10.0.0.5:9222"})


@pytest.mark.asyncio
async def test_run_init_login_auto_detects_without_stdin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _make_cfg(tmp_path)
    _seed_profile_cookie(cfg)

    class FakePage:
        def __init__(self) -> None:
            self.url = "https://accounts.google.com/v3/signin"

    class FakeContext:
        def __init__(self, page: FakePage) -> None:
            self.pages = [page]

    page = FakePage()
    ctx = FakeContext(page)
    polls = {"count": 0}

    @asynccontextmanager
    async def fake_open_session(*args: Any, **kwargs: Any):
        del args, kwargs
        yield ctx, page

    async def fake_extract(self: Any, *, force_refresh: bool = False) -> WizGlobalData:
        del self, force_refresh
        return WizGlobalData(
            at="at-token",
            f_sid="fsid-123",
            bl="boq_photos",
            path="/_/PhotosUi/",
            account="demo.user@example.com",
        )

    async def fake_sleep(_sec: float) -> None:
        polls["count"] += 1
        if polls["count"] >= 2:
            page.url = "https://photos.google.com/"

    monkeypatch.setattr("src.auth_and_scraper.open_browser_session", fake_open_session)
    monkeypatch.setattr("src.auth_and_scraper.GPhotosRpcClient.extract_wiz_global_data", fake_extract)
    monkeypatch.setattr("src.auth_and_scraper.asyncio.sleep", fake_sleep)

    result = await run_init_login(cfg, timeout_sec=15, poll_interval_sec=0.05)
    assert result["connected"] is True
    assert result["already_authenticated"] is False
    assert result["account_masked"] == "de***@example.com"

    status = get_google_account_status(cfg)
    assert status["connected"] is False
    assert status["status"] == "profile_only"
    assert status["account_masked"] == ""
    assert status["verified_at"]
    assert status["profile_exists"] is True


@pytest.mark.asyncio
async def test_run_init_login_check_only_and_closed_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _make_cfg(tmp_path)

    class FakePage:
        url = "https://accounts.google.com/v3/signin"

    class FakeContext:
        def __init__(self) -> None:
            self.pages: list[Any] = [FakePage()]

    ctx = FakeContext()

    @asynccontextmanager
    async def fake_open_session(*args: Any, **kwargs: Any):
        del args, kwargs
        yield ctx, ctx.pages[0]

    monkeypatch.setattr("src.auth_and_scraper.open_browser_session", fake_open_session)

    with pytest.raises(AuthenticationRequiredError, match="oturumu açık değil"):
        await run_init_login(cfg, check_only=True)

    # Simulate user closing the browser window during interactive login
    async def close_pages(_sec: float) -> None:
        ctx.pages.clear()

    monkeypatch.setattr("src.auth_and_scraper.asyncio.sleep", close_pages)
    with pytest.raises(AuthenticationRequiredError, match="kapatıldı"):
        await run_init_login(cfg, timeout_sec=15, poll_interval_sec=0.05)


def test_account_status_reset_and_web_api_endpoints(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig()
    cfg.ensure_directories()
    _prepare_profile(cfg)
    _seed_profile_cookie(cfg)
    with Database(cfg.resolve_path(cfg.paths.db_path)) as db:
        db.set_scan_state("google_auth_status", "connected")
        db.set_scan_state("google_auth_account", "de***@example.com")
        db.set_scan_state("google_auth_verified_at", "2026-12-19T15:00:00Z")

    server, _plan_path, _html_path = create_preview_http_server(cfg, port=0)
    port = int(server.server_address[1])
    csrf = server.csrf_token  # type: ignore[attr-defined]
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # 1. HTML contains account pill and modal
        with urllib.request.urlopen(f"{base}/") as resp:
            html = resp.read().decode("utf-8")
            assert 'id="account-btn"' in html
            assert 'id="account-modal"' in html
            assert 'accountBtn.focus()' in html
            assert 'accountCloseBtn.click()' in html

        # 2. GET /api/account and GET /api/status return historical verification only
        with urllib.request.urlopen(f"{base}/api/account") as resp:
            acc_data = json.loads(resp.read().decode("utf-8"))
            assert acc_data["ok"] is True
            assert acc_data["account"]["connected"] is False
            assert acc_data["account"]["account_masked"] == ""
            assert acc_data["account"]["verified_at"] == "2026-12-19T15:00:00Z"

        with urllib.request.urlopen(f"{base}/api/status") as resp:
            st_data = json.loads(resp.read().decode("utf-8"))
            assert st_data["ok"] is True
            assert st_data["account"]["connected"] is False

        # 3. POST /api/account/reset rejects missing CSRF
        req_no_csrf = urllib.request.Request(
            f"{base}/api/account/reset",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_no_csrf)
        assert exc_info.value.code == 403

        # 4. POST /api/account/reset with valid CSRF clears profile and auth state
        req_ok = urllib.request.Request(
            f"{base}/api/account/reset",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "X-CSRF-Token": csrf,
                "Origin": base,
                "Sec-Fetch-Site": "same-origin",
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as rejected:
            urllib.request.urlopen(req_ok)
        assert rejected.value.code == 400
        req_ok.data = b'{"confirm":true}'
        from src.job_runner import BackgroundJobManager

        def busy(manager):
            raise RuntimeError("private-job-detail")

        with monkeypatch.context() as patch:
            patch.setattr(BackgroundJobManager, "require_idle", busy)
            with pytest.raises(urllib.error.HTTPError) as conflict:
                urllib.request.urlopen(req_ok)
            assert conflict.value.code == 409
            assert b"private-job-detail" not in conflict.value.read()
            assert get_google_account_status(cfg)["can_reset"]
        with urllib.request.urlopen(req_ok) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            assert res_data["ok"] is True
            assert res_data["profile_cleared"] is True
            assert res_data["account"]["connected"] is False
            assert res_data["account"]["profile_exists"] is False
    finally:
        server.shutdown()
        server.server_close()
        th.join(timeout=3)

    assert len(list(Path("data").glob(".browser-backup-*/Default/Network/Cookies"))) == 1
    assert get_google_account_status(cfg)["verified_at"] == ""
    with pytest.raises(RuntimeError):
        reset_google_browser_profile(cfg)


def test_legacy_and_external_profile_are_never_adopted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig()
    cfg.ensure_directories()
    with Database(cfg.resolve_path(cfg.paths.db_path)) as db:
        db.set_scan_state("google_auth_status", "connected")
    for path in (Path("data/.browser_profile"), tmp_path / "external", Path("data"), tmp_path):
        cfg.browser.profile_dir = str(path)
        path.mkdir(parents=True, exist_ok=True)
        sentinel = path / "Local State"
        sentinel.write_bytes(b"{}")
        _prepare_profile(cfg)
        state = get_google_account_status(cfg)
        assert state["profile_exists"] and not state["connected"] and not state["can_reset"]
        with pytest.raises(RuntimeError):
            reset_google_browser_profile(cfg)
        assert sentinel.read_bytes() == b"{}"
        assert not (path / ".organizer-owner").exists()


def test_profile_replacement_lock_and_rollback(tmp_path, monkeypatch):
    from src.atomic_io import PipelineLock

    monkeypatch.chdir(tmp_path)
    cfg = AppConfig()
    cfg.ensure_directories()
    _prepare_profile(cfg)
    cookie = _seed_profile_cookie(cfg)
    path = Path(cfg.browser.profile_dir)
    with PipelineLock(path.parent / ".browser.lock", phase="browser"), pytest.raises(RuntimeError):
        reset_google_browser_profile(cfg)
    assert cookie.is_file()
    def fail(*args, **kwargs):
        raise OSError("private details")
    monkeypatch.setattr("src.auth_and_scraper._record_google_auth_state", fail)
    with pytest.raises(RuntimeError, match="Reset failed"):
        reset_google_browser_profile(cfg)
    assert cookie.is_file()
    old = path.rename(path.with_name("original"))
    path.mkdir()
    (path / ".organizer-owner").write_bytes((old / ".organizer-owner").read_bytes())
    with pytest.raises(RuntimeError, match="ownership"):
        reset_google_browser_profile(cfg)
    assert path.is_dir()


def test_profile_link_is_refused(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig()
    cfg.ensure_directories()
    target = tmp_path / "external"
    target.mkdir()
    try:
        Path(cfg.browser.profile_dir).symlink_to(target, target_is_directory=True)
    except OSError:
        import subprocess
        subprocess.run(["cmd", "/c", "mklink", "/J", cfg.browser.profile_dir, str(target)], check=True)
    with pytest.raises(RuntimeError):
        reset_google_browser_profile(cfg)
    assert target.is_dir() and not list(target.iterdir())


@pytest.mark.asyncio
async def test_network_failure_is_inconclusive_and_preserves_history(tmp_path, monkeypatch):
    cfg = _make_cfg(tmp_path)
    _seed_profile_cookie(cfg)
    with Database(cfg.resolve_path(cfg.paths.db_path)) as db:
        db.set_scan_state("google_auth_verified_at", "2026-12-19T15:00:00Z")

    class Page:
        url = "https://photos.google.com/"

    @asynccontextmanager
    async def session(*args, **kwargs):
        from types import SimpleNamespace
        yield SimpleNamespace(pages=[Page()]), Page()

    async def offline(*args, **kwargs):
        raise ConnectionError("secret")

    monkeypatch.setattr("src.auth_and_scraper.open_browser_session", session)
    monkeypatch.setattr("src.auth_and_scraper.GPhotosRpcClient.extract_wiz_global_data", offline)
    with pytest.raises(RuntimeError, match="unavailable"):
        await run_init_login(cfg, check_only=True)
    state = get_google_account_status(cfg)
    assert state["status"] == "unknown" and not state["connected"]
    assert state["verified_at"] == "2026-12-19T15:00:00Z"
    assert not is_loopback_cdp_url("http://user:password@localhost:9222")
    assert not is_loopback_cdp_url("http://[bad")


def test_backup_restores_committed_data_in_isolated_database(tmp_path):
    import sqlite3
    from contextlib import closing

    from src.executor import create_sqlite_backup

    source = tmp_path / "source.db"
    with Database(source) as db:
        db.set_scan_state("cursor", "first")
        snapshot = create_sqlite_backup(source, tmp_path / "backups")
        db.set_scan_state("cursor", "second")
        assert snapshot and snapshot != create_sqlite_backup(source, tmp_path / "backups")
        with closing(sqlite3.connect(snapshot)) as backup, closing(sqlite3.connect(tmp_path / "copy.db")) as copy:
            backup.backup(copy)
            assert copy.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert copy.execute("SELECT value FROM scan_state WHERE key=?", ("cursor",)).fetchone() == ("first",)
        assert db.get_scan_state("cursor") == "second"
