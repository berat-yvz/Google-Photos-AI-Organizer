"""Phase 1: Patchright persistent browser session & RPC library/album indexer."""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing, nullcontext, suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from patchright.async_api import BrowserContext, Page, async_playwright
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from src.atomic_io import PipelineLock
from src.config import AppConfig
from src.contact_sheet import (
    assign_burst_groups,
    build_sized_thumbnail_url,
    compute_thumb_metrics_from_bytes,
    find_existing_thumb_path,
    resolve_sharded_thumb_path,
)
from src.database import Database
from src.geo_intelligence import OfflineGeoResolver
from src.gphotos_rpc import AuthenticationRequiredError, GPhotosRpcClient
from src.models import RpcAlbum, RpcAlbumItem, RpcLibraryItem, RpcPersonCluster
from src.safety import is_existing_album_eligible, is_noise_album_title

logger = logging.getLogger(__name__)
console = Console()

PHOTOS_HOME_URL = "https://photos.google.com/"
DEFAULT_CDP_URL = "http://127.0.0.1:9222"

_PEOPLE_CLUSTER_HREF_RE = re.compile(r"(?:/search/(_c[A-Za-z0-9_-]+)|/people/([A-Za-z0-9_-]+))")
_IGNORED_PEOPLE_LABELS = frozenset(
    {"add a name", "ad ekle", "isim ekle", "who is this?", "bu kim?"}
)


def parse_people_links(
    raw_links: list[dict[str, Any]],
    *,
    pet_names: list[str] | None = None,
) -> list[RpcPersonCluster]:
    """Parse `/search/_c...` or `/people/...` anchors into deduplicated RpcPersonCluster models."""
    pet_set = {n.strip().casefold() for n in (pet_names or ()) if n and n.strip()}
    seen: set[str] = set()
    clusters: list[RpcPersonCluster] = []

    for item in raw_links:
        href = str(item.get("href") or "")
        match = _PEOPLE_CLUSTER_HREF_RE.search(href)
        if not match:
            continue
        token = (match.group(1) or match.group(2) or "").strip()
        if not token or token in seen:
            continue
        seen.add(token)

        raw_name = str(item.get("text") or "").strip()
        if raw_name.casefold() in _IGNORED_PEOPLE_LABELS:
            raw_name = ""

        is_pet = bool(item.get("is_pet")) or (
            bool(raw_name) and raw_name.casefold() in pet_set
        )
        search_query = token if token.startswith("_c") else (raw_name or token)
        clusters.append(
            RpcPersonCluster(
                cluster_id=token,
                search_query=search_query,
                display_name=raw_name,
                is_pet=is_pet,
                cover_thumb_url=item.get("img") or None,
            )
        )
    return clusters


async def discover_people_clusters(
    page: Any,
    *,
    max_clusters: int = 40,
    pet_names: list[str] | None = None,
) -> list[RpcPersonCluster]:
    """Read-only discovery of Google Photos People & Pets clusters from photos.google.com/people."""
    try:
        await page.goto("https://photos.google.com/people", wait_until="domcontentloaded")
        await asyncio.sleep(1.5)
        raw_links = await page.evaluate(
            """() => Array.from(
                document.querySelectorAll('a[href*="/search/_c"], a[href*="/people/"]')
            ).map(a => ({
                href: a.getAttribute('href') || '',
                text: (a.innerText || a.getAttribute('aria-label') || '').trim(),
                img: (a.querySelector('img') && a.querySelector('img').getAttribute('src')) || null
            }))"""
        )
        clusters = parse_people_links(raw_links or [], pet_names=pet_names)
        return clusters[: max(1, int(max_clusters))]
    except Exception as exc:
        logger.warning("People & Pets discovery skipped or unavailable: %s", exc)
        return []


async def _sync_people_with_client(
    config: AppConfig,
    db: Database,
    rpc: Any,
    page: Any | None,
    *,
    max_clusters: int,
    max_pages: int,
    discovered_clusters: list[RpcPersonCluster] | None = None,
) -> tuple[int, int]:
    if discovered_clusters is not None:
        clusters = discovered_clusters[: max(1, int(max_clusters))]
    elif page is not None:
        clusters = await discover_people_clusters(
            page,
            max_clusters=max_clusters,
            pet_names=config.privacy.pet_cluster_names,
        )
    else:
        clusters = []

    if not clusters:
        return 0, 0

    db.upsert_people_clusters(clusters, pet_names=config.privacy.pet_cluster_names)
    synced_clusters = 0
    for cl in clusters:
        try:
            _, dkeys = await rpc.search_library_keys(cl.search_query, max_pages=max_pages)
            db.replace_person_cluster_photos(cl.cluster_id, dkeys)
            synced_clusters += 1
        except Exception as exc:
            logger.warning("People cluster EzkLib query failed for %s: %s", cl.cluster_id, exc)
    db.set_scan_state("last_people_sync_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return len(clusters), synced_clusters


async def run_sync_people(
    config: AppConfig,
    *,
    max_clusters: int | None = None,
    max_pages: int | None = None,
    rpc_client: Any | None = None,
    discovered_clusters: list[RpcPersonCluster] | None = None,
) -> dict[str, Any]:
    """Read-only sync of Google Photos People & Pets face clusters via EzkLib."""
    config.ensure_directories()
    eff_max_clusters = (
        max_clusters if max_clusters is not None else config.scan.people_sync_max_clusters
    )
    eff_max_pages = max_pages if max_pages is not None else config.scan.people_sync_max_pages
    db_path = config.resolve_path(config.paths.db_path)

    with Database(db_path) as db:
        session_cm = (
            nullcontext((None, None))
            if rpc_client is not None
            else open_browser_session(config)
        )
        async with session_cm as (_, page):
            if rpc_client is not None:
                rpc = rpc_client
            else:
                rpc = GPhotosRpcClient(
                    page,
                    allow_writes=False,
                    allow_shared_writes=False,
                    timeout_ms=config.browser.rpc_timeout_ms,
                )
                gdata = await rpc.extract_wiz_global_data()
                console.print(f"[cyan]Bağlı hesap:[/cyan] {gdata.account or 'Doğrulandı'}")

            discovered_cnt, synced_cnt = await _sync_people_with_client(
                config,
                db,
                rpc,
                page,
                max_clusters=eff_max_clusters,
                max_pages=eff_max_pages,
                discovered_clusters=discovered_clusters,
            )
            pstats = db.get_people_stats()

    summary: dict[str, Any] = {
        "clusters_discovered": discovered_cnt,
        "clusters_synced": synced_cnt,
        "total_clusters": pstats["total_clusters"],
        "named_clusters": pstats["named_clusters"],
        "pet_clusters": pstats["pet_clusters"],
        "linked_photos": pstats["linked_photos"],
    }

    table = Table(title="Kişi ve Evcil Hayvan Kümesi Özeti")
    table.add_column("Metrik", style="cyan")
    table.add_column("Değer", style="bold green", justify="right")
    table.add_row("Keşfedilen Küme", str(summary["clusters_discovered"]))
    table.add_row("Senkronize Edilen Küme", str(summary["clusters_synced"]))
    table.add_row("Kayıtlı Toplam Küme", str(summary["total_clusters"]))
    table.add_row("Adlandırılmış Küme", str(summary["named_clusters"]))
    table.add_row("Evcil Hayvan Kümesi", str(summary["pet_clusters"]))
    table.add_row("Kişi Etiketli Benzersiz Öğe", str(summary["linked_photos"]))
    console.print(table)
    return summary


def _find_chrome_executable() -> str | None:
    """Locate a desktop Chrome (or Edge fallback) executable for clean CDP login."""
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    return None


def _pick_free_local_port() -> int:
    """Reserve and return an available loopback TCP port for temporary CDP sessions."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def is_loopback_cdp_url(url: str) -> bool:
    """Return True if *url* is an http(s) URL pointing strictly to localhost / 127.0.0.1 / ::1."""
    raw = (url or "").strip()
    if not raw:
        return False
    try:
        parsed = urlparse(raw)
    except ValueError:
        return False
    if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return False
    try:
        port = parsed.port
    except ValueError:
        return False
    return port is not None and 1 <= port <= 65535


def mask_account_identifier(raw_account: str | None) -> str:
    """Mask an email/account identifier for safe UI/log display (e.g. us***@example.com)."""
    text = (raw_account or "").strip()
    if not text:
        return ""
    if "@" in text:
        local, domain = text.split("@", 1)
        if not domain:
            return "***"
        prefix = local[:2] if len(local) > 2 else local[:1]
        return f"{prefix}***@{domain}"
    if len(text) <= 3:
        return f"{text[:1]}***"
    return f"{text[:2]}***"


def _managed_profile(config: AppConfig) -> Path | None:
    """Trust only the standard data root and its named profile layout."""
    root = Path.cwd()
    path = root / config.browser.profile_dir
    if not path.is_relative_to(root) or config.browser.cdp_url:
        return None
    relative = path.relative_to(root).as_posix()
    if not re.fullmatch(r"data/(?:profiles/[a-zA-Z0-9][a-zA-Z0-9_-]{0,31}/)?\.browser_profile", relative):
        return None
    if root / config.paths.db_path != path.parent / "organizer.db":
        return None
    current = root
    for part in path.relative_to(root).parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
    return path if path.resolve() == path else None


def _profile_identity(path: Path) -> str:
    info = path.stat()
    marker = path / ".organizer-owner"
    if not info.st_ino or marker.is_symlink() or not marker.is_file() or marker.stat().st_size != 32:
        return ""
    token = marker.read_text(encoding="ascii")
    if not re.fullmatch("[0-9a-f]{32}", token):
        return ""
    return f"{info.st_dev}:{info.st_ino}:{token}"


def _prepare_profile(config: AppConfig) -> None:
    """Only register ownership after exclusive creation. Never adopt a legacy directory."""
    path = _managed_profile(config)
    if path is None:
        return
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        return
    with (path / ".organizer-owner").open("x", encoding="ascii") as marker:
        marker.write(uuid.uuid4().hex)
    with Database(config.resolve_path(config.paths.db_path)) as db:
        db.set_scan_state("browser_profile_owner", _profile_identity(path))


def _read_auth(config: AppConfig) -> dict[str, str]:
    path = config.resolve_path(config.paths.db_path)
    if not path.is_file():
        return {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        return dict(conn.execute(
            "SELECT key, value FROM scan_state WHERE key IN "
            "('google_auth_status','google_auth_verified_at','browser_profile_owner')"
        ))


def get_google_account_status(config: AppConfig) -> dict[str, Any]:
    """A passive poll can report history, never a live Google session."""
    profile = config.resolve_path(config.browser.profile_dir)
    exists = profile.is_dir() and any(
        (profile / name).is_file() for name in ("Default/Network/Cookies", "Default/Cookies", "Local State")
    )
    state = {}
    can_reset = False
    try:
        state = _read_auth(config)
        managed = _managed_profile(config)
        can_reset = bool(managed and state.get("browser_profile_owner")
                         and _profile_identity(managed) == state["browser_profile_owner"])
    except (OSError, sqlite3.Error, UnicodeError):
        logger.debug("Account metadata unavailable")
    previous = state.get("google_auth_status")
    verified = state.get("google_auth_verified_at", "")
    return {
        "connected": False,
        "status": "unknown" if previous == "unknown" else ("profile_only" if exists else "disconnected"),
        "account_masked": "",
        "verified_at": verified if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", verified or "") else "",
        "profile_exists": exists,
        "can_reset": can_reset,
        "chrome_available": _find_chrome_executable() is not None,
        "cdp_url_configured": bool(config.browser.cdp_url),
    }


def _record_google_auth_state(config: AppConfig, *, status: str, reset: bool = False) -> None:
    values = {"google_auth_status": status, "google_auth_account": ""}
    if status == "connected":
        values["google_auth_verified_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if reset:
        values.update(google_auth_verified_at="", browser_profile_owner="")
    with Database(config.resolve_path(config.paths.db_path)) as db, db.conn:
        db.conn.executemany(
            "INSERT OR REPLACE INTO scan_state(key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            values.items(),
        )


def reset_google_browser_profile(config: AppConfig) -> dict[str, Any]:
    """Detach an owned profile reversibly without traversing its contents."""
    refused = "Profil sahipliği doğrulanamadı. / Profile ownership could not be verified."
    path = _managed_profile(config)
    if not path or not get_google_account_status(config)["can_reset"]:
        raise RuntimeError(refused)
    with PipelineLock(path.parent / ".browser.lock", phase="reset"):
        owner = _read_auth(config).get("browser_profile_owner")
        if not owner or _managed_profile(config) != path or _profile_identity(path) != owner:
            raise RuntimeError(refused)
        if any(os.path.lexists(path / name) for name in ("SingletonLock", "SingletonSocket", "lockfile")):
            raise RuntimeError("Chrome açık. / Close Chrome before resetting.")
        backup = path.with_name(".browser-backup-" + uuid.uuid4().hex)
        try:
            path.rename(backup)
        except OSError:
            raise RuntimeError("Profil kullanımda veya kilitli. / Profile busy or locked.") from None
        try:
            if _profile_identity(backup) != owner:
                raise RuntimeError(refused)
            _record_google_auth_state(config, status="disconnected", reset=True)
        except Exception:
            if not os.path.lexists(path):
                backup.rename(path)
            raise RuntimeError("Sıfırlama tamamlanamadı. / Reset failed.") from None
    return {"ok": True, "profile_cleared": True, "account": get_google_account_status(config)}


def _select_evenly_spaced(items: list[RpcAlbumItem], count: int) -> list[RpcAlbumItem]:
    """Pick up to `count` evenly distributed items with thumbnail URLs."""
    candidates = [item for item in items if item.thumb_url]
    if len(candidates) <= count:
        return candidates
    if count <= 1:
        return [candidates[0]]
    step = (len(candidates) - 1) / (count - 1)
    indices = sorted({round(i * step) for i in range(count)})
    return [candidates[i] for i in indices]


async def _download_via_context_or_page(
    context: BrowserContext,
    page: Page,
    url: str,
    dest_path: Path,
) -> bool:
    """Download an image using shared browser context cookies, falling back to in-page fetch."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        resp = await context.request.get(url, timeout=30_000)
        if resp.ok:
            body = await resp.body()
            if body:
                dest_path.write_bytes(body)
                return True
    except Exception:
        logger.debug("Thumbnail download failed")

    # Fallback: execute fetch inside the authenticated browser page
    try:
        b64_data = await page.evaluate(
            """async (targetUrl) => {
                const res = await fetch(targetUrl, { credentials: 'include' });
                if (!res.ok) return null;
                const buf = await res.arrayBuffer();
                const bytes = new Uint8Array(buf);
                let binary = '';
                const chunk = 0x8000;
                for (let i = 0; i < bytes.length; i += chunk) {
                    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
                }
                return btoa(binary);
            }""",
            url,
        )
        if b64_data:
            dest_path.write_bytes(base64.b64decode(b64_data))
            return True
    except Exception:
        logger.warning("In-page thumbnail download failed")

    return False


@asynccontextmanager
async def open_browser_session(
    config: AppConfig,
    *,
    force_headed: bool = False,
    cdp_url: str | None = None,
    launch_cdp_chrome: bool = False,
) -> AsyncIterator[tuple[BrowserContext, Page]]:
    """Open or attach to an authenticated Chrome session on photos.google.com."""
    config.ensure_directories()
    profile_dir = str(config.resolve_path(config.browser.profile_dir))
    effective_cdp = (cdp_url or config.browser.cdp_url or "").strip() or None
    if effective_cdp and not is_loopback_cdp_url(effective_cdp):
        raise ValueError(
            "CDP adresi yalnızca yerel loopback (http://127.0.0.1:<port> veya http://localhost:<port>) olabilir."
        )
    lock = PipelineLock(config.resolve_path(config.paths.db_path).parent / ".browser.lock", phase="browser")
    with lock:
        if not effective_cdp:
            _prepare_profile(config)
        async with _browser_context(config, profile_dir, effective_cdp, launch_cdp_chrome, force_headed) as session:
            yield session


@asynccontextmanager
async def _browser_context(
    config: AppConfig, profile_dir: str, effective_cdp: str | None, launch_cdp_chrome: bool, force_headed: bool
) -> AsyncIterator[tuple[BrowserContext, Page]]:
    spawned_proc: subprocess.Popen[bytes] | None = None
    async with async_playwright() as pw:
        browser = None
        context: BrowserContext | None = None
        attached_cdp = False

        try:
            if effective_cdp or launch_cdp_chrome:
                if effective_cdp:
                    target_cdp = effective_cdp
                    try:
                        browser = await pw.chromium.connect_over_cdp(target_cdp)
                        attached_cdp = True
                    except Exception:
                        if not launch_cdp_chrome:
                            raise RuntimeError(
                                 "Açık Chrome oturumuna bağlanılamadı. "
                                "Chrome'un --remote-debugging-port ile açık olduğundan emin olun."
                            ) from None
                else:
                    port = _pick_free_local_port()
                    target_cdp = f"http://127.0.0.1:{port}"

                if not attached_cdp:
                    chrome_exe = _find_chrome_executable()
                    if not chrome_exe:
                        raise RuntimeError(
                            "Google Chrome veya Microsoft Edge kurulumu bulunamadı; "
                            "--no-cdp ile gömülü tarayıcı modunu deneyin."
                        )
                    port_str = target_cdp.rsplit(":", 1)[-1].split("/")[0]
                    spawned_proc = subprocess.Popen(
                        [
                            chrome_exe,
                            f"--remote-debugging-port={port_str}",
                            f"--user-data-dir={profile_dir}",
                            "--no-first-run",
                            "--no-default-browser-check",
                            PHOTOS_HOME_URL,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    for _ in range(40):
                        await asyncio.sleep(0.4)
                        if spawned_proc.poll() is not None:
                            raise RuntimeError(
                                "Chrome başlatılamadı (profil başka bir pencere tarafından kilitli olabilir). "
                                "Açık olan Google Fotoğraflar Chrome penceresini kapatıp tekrar deneyin."
                            )
                        try:
                            browser = await pw.chromium.connect_over_cdp(target_cdp)
                            attached_cdp = True
                            break
                        except Exception:
                            continue
                    if not attached_cdp or browser is None:
                        raise RuntimeError("CDP Chrome bağlantısı kurulamadı")

                if not browser.contexts:
                    raise RuntimeError("CDP tarayıcısında açık oturum (context) bulunamadı.")
                context = browser.contexts[0]
                page = context.pages[0] if context.pages else await context.new_page()
            else:
                headless = False if force_headed else config.browser.headless
                launch_kwargs: dict[str, Any] = {
                    "user_data_dir": profile_dir,
                    "headless": headless,
                    "no_viewport": True,
                }
                if config.browser.channel and config.browser.channel != "chromium":
                    launch_kwargs["channel"] = config.browser.channel

                context = await pw.chromium.launch_persistent_context(**launch_kwargs)
                page = context.pages[0] if context.pages else await context.new_page()

            cur_url = page.url or ""
            if urlparse(cur_url).scheme != "https" or urlparse(cur_url).netloc != "photos.google.com" or "/about" in cur_url:
                try:
                    await page.goto(PHOTOS_HOME_URL, wait_until="domcontentloaded")
                    await asyncio.sleep(1.2)
                except Exception:
                    raise RuntimeError("Google Photos bağlantısı kurulamadı. / Connection failed.") from None

            yield context, page
        finally:
            if not attached_cdp and context is not None:
                with suppress(Exception):
                    await context.close()
            if spawned_proc is not None:
                if browser is not None:
                    with suppress(Exception):
                        await browser.close()
                await asyncio.sleep(0.3)
                if spawned_proc.poll() is None:
                    spawned_proc.terminate()
                    try:
                        spawned_proc.wait(timeout=4)
                    except Exception:
                        spawned_proc.kill()


async def _find_authenticated_session(
    context: Any,
    rpc: GPhotosRpcClient,
) -> Any | None:
    """Scan open browser tabs for an authenticated photos.google.com WIZ_global_data session."""
    pages = list(getattr(context, "pages", []) or [])
    failed = False
    for candidate in reversed(pages):
        c_url = str(getattr(candidate, "url", "") or "")
        if (
            urlparse(c_url).scheme != "https" or urlparse(c_url).netloc != "photos.google.com"
            or "/about" in c_url
            or "accounts.google.com" in c_url
        ):
            continue
        rpc.page = candidate
        try:
            return await rpc.extract_wiz_global_data(force_refresh=True)
        except AuthenticationRequiredError:
            continue
        except Exception:
            failed = True
    if failed:
        raise RuntimeError("Oturum doğrulanamadı. / Session verification unavailable.") from None
    return None


async def run_init_login(
    config: AppConfig,
    *,
    cdp_mode: bool | None = None,
    cdp_url: str | None = None,
    timeout_sec: int = 300,
    check_only: bool = False,
    poll_interval_sec: float = 1.5,
) -> dict[str, Any]:
    """Open clean desktop Chrome (no automation flags) and auto-detect Google Photos sign-in."""
    _record_google_auth_state(config, status="unknown")
    use_cdp = (
        bool(cdp_mode)
        if cdp_mode is not None
        else (cdp_url is not None or _find_chrome_executable() is not None)
    )
    launch_cdp = bool(use_cdp and not (cdp_url or config.browser.cdp_url))
    mode_label = (
        "Mevcut Chrome (CDP)"
        if (cdp_url or config.browser.cdp_url)
        else ("Temiz Masaüstü Chrome (Otomasyon Bayraksız)" if launch_cdp else "Gömülü Tarayıcı")
    )
    console.print(f"[bold cyan]Tarayıcı oturumu başlatılıyor ({mode_label})...[/bold cyan]")

    async with open_browser_session(
        config,
        force_headed=not check_only,
        cdp_url=cdp_url,
        launch_cdp_chrome=launch_cdp,
    ) as (context, page):
        rpc = GPhotosRpcClient(
            page,
            allow_writes=False,
            allow_shared_writes=False,
            timeout_ms=config.browser.rpc_timeout_ms,
        )
        gdata = await _find_authenticated_session(context, rpc)
        if gdata is not None:
            masked = mask_account_identifier(gdata.account)
            _record_google_auth_state(config, status="connected")
            console.print(
                f"[bold green]Oturum zaten aktif![/bold green] "
                f"Hesap: [yellow]{masked or 'Doğrulandı'}[/yellow]"
            )
            return {
                "connected": True,
                "already_authenticated": True,
                "account_masked": masked,
            }

        if check_only:
            _record_google_auth_state(config, status="disconnected")
            raise AuthenticationRequiredError(
                "Google Fotoğraflar oturumu açık değil. Lütfen 'Google Hesabına Bağlan' ile giriş yapın."
            )

        console.print(
            "\n[bold yellow]Lütfen açılan Chrome penceresinde Google hesabınıza giriş yapın.[/bold yellow]\n"
            "Google Fotoğraflar ana akışı yüklendiğinde oturum [bold green]otomatik algılanacak[/bold green] "
            "(Enter'a basmanıza gerek yok)..."
        )

        deadline = time.monotonic() + max(5, int(timeout_sec))
        sleep_step = max(0.05, float(poll_interval_sec))
        while time.monotonic() < deadline:
            await asyncio.sleep(sleep_step)
            pages = list(getattr(context, "pages", []) or [])
            if not pages:
                raise AuthenticationRequiredError(
                    "Giriş tamamlanmadan tarayıcı penceresi kapatıldı."
                )
            gdata = await _find_authenticated_session(context, rpc)
            if gdata is not None:
                # Give Chrome a brief moment to flush session cookies to the persistent profile
                await asyncio.sleep(0.5)
                masked = mask_account_identifier(gdata.account)
                _record_google_auth_state(config, status="connected")
                console.print(
                    f"[bold green]Oturum doğrulandı ve kaydedildi.[/bold green] "
                    f"Hesap: [yellow]{masked or 'Doğrulandı'}[/yellow]"
                )
                return {
                    "connected": True,
                    "already_authenticated": False,
                    "account_masked": masked,
                }

        raise AuthenticationRequiredError(
            f"Google hesabına giriş {int(timeout_sec)} saniye içinde tamamlanmadı (zaman aşımı)."
        )


async def _sync_existing_albums(
    config: AppConfig,
    db: Database,
    rpc: GPhotosRpcClient,
    context: BrowserContext | None,
    page: Page | None,
    *,
    incremental: bool = True,
) -> tuple[list[RpcAlbum], int, int]:
    """Fetch all albums and their item dedupKeys, skipping unchanged albums when incremental=True."""
    prev_fp = db.get_album_sync_fingerprints() if incremental else {}
    album_sources = {
        str(r["album_media_key"]): str(r["source"] or "existing")
        for r in db.conn.execute("SELECT album_media_key, source FROM albums").fetchall()
    }
    albums = await rpc.get_all_albums()
    db.upsert_albums(
        albums,
        exclude_dated=config.albums.exclude_dated_existing_albums,
        exclude_catchall=config.albums.exclude_catchall_existing_albums,
        allowlist=config.albums.allowlist_existing_albums,
        blocklist=config.albums.blocklist_existing_albums,
        exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
        narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
        narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
        narrow_event_min_items=config.albums.narrow_event_min_items,
        prune_missing=True,
    )

    samples_dir = config.resolve_path(config.paths.album_samples_dir)
    sem = asyncio.Semaphore(config.browser.thumbnail_concurrency)
    sample_tasks: list[tuple[str, str, str, Path]] = []
    albums_delta_skipped = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:
        task_id = progress.add_task("Mevcut albümler taranıyor...", total=len(albums))
        for album in albums:
            eligible = is_existing_album_eligible(
                album.title,
                exclude_dated=config.albums.exclude_dated_existing_albums,
                exclude_catchall=config.albums.exclude_catchall_existing_albums,
                allowlist=config.albums.allowlist_existing_albums,
                blocklist=config.albums.blocklist_existing_albums,
                source=album_sources.get(album.album_media_key, "existing"),
                item_count=album.item_count,
                start_ts_ms=album.start_ts_ms,
                end_ts_ms=album.end_ts_ms,
                exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
                narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
                narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
                narrow_event_min_items=config.albums.narrow_event_min_items,
            )
            is_noise_alb = is_noise_album_title(album.title)
            fp = prev_fp.get(album.album_media_key)
            modified_matches = (
                album.modified_ts_ms is None
                or fp is None
                or fp.get("modified_ts_ms") is None
                or fp.get("modified_ts_ms") == album.modified_ts_ms
            )
            can_skip = (
                incremental
                and fp is not None
                and fp["item_count"] == album.item_count
                and fp["stored_photo_rows"] >= album.item_count
                and modified_matches
                and (
                    album.is_shared
                    or not eligible
                    or is_noise_alb
                    or album.item_count == 0
                    or fp["stored_sample_count"] > 0
                )
            )
            if can_skip:
                albums_delta_skipped += 1
                progress.advance(task_id)
                continue

            items = await rpc.get_all_album_items(album.album_media_key, auth_key=album.auth_key)
            sample_items: list[RpcAlbumItem] = []
            # Sample thumbnails only for living thematic owned albums (never technical noise albums).
            if not album.is_shared and eligible and not is_noise_alb:
                sample_items = _select_evenly_spaced(items, config.scan.album_sample_count)
            sample_keys = {s.dedup_key for s in sample_items}
            db.replace_album_photos(album.album_media_key, items, sample_dedup_keys=sample_keys)

            for idx, sample in enumerate(sample_items, start=1):
                if not sample.thumb_url:
                    continue
                sized_url = build_sized_thumbnail_url(
                    sample.thumb_url,
                    config.browser.thumbnail_size_param,
                )
                dest = samples_dir / f"{album.album_media_key}_{idx}.jpg"
                sample_tasks.append((album.album_media_key, sample.dedup_key, sized_url, dest))

            progress.advance(task_id)

    samples_downloaded = 0
    album_sample_paths: dict[str, dict[str, str]] = {}

    async def _fetch_sample(album_key: str, dedup_key: str, url: str, dest: Path) -> None:
        nonlocal samples_downloaded
        async with sem:
            if dest.exists() and dest.stat().st_size > 0:
                album_sample_paths.setdefault(album_key, {})[dedup_key] = str(dest)
                samples_downloaded += 1
                return
            if context is None or page is None:
                return
            ok = await _download_via_context_or_page(context, page, url, dest)
            if ok:
                album_sample_paths.setdefault(album_key, {})[dedup_key] = str(dest)
                samples_downloaded += 1

    if sample_tasks:
        await asyncio.gather(*(_fetch_sample(*t) for t in sample_tasks))
        for album_key, path_map in album_sample_paths.items():
            db.update_album_sample_paths(album_key, path_map)

    backfilled = db.backfill_album_time_ranges_from_items()
    if backfilled > 0:
        db.recompute_album_eligibility(
            exclude_dated=config.albums.exclude_dated_existing_albums,
            exclude_catchall=config.albums.exclude_catchall_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )

    return albums, samples_downloaded, albums_delta_skipped


async def run_sync_albums(
    config: AppConfig,
    *,
    force_full: bool = False,
    rpc_client: Any | None = None,
) -> dict[str, Any]:
    """Re-sync only Google Photos albums (titles, renames, deletions, and eligibility)."""
    config.ensure_directories()
    db_path = config.resolve_path(config.paths.db_path)

    with Database(db_path) as db:
        session_cm = (
            nullcontext((None, None))
            if rpc_client is not None
            else open_browser_session(config)
        )
        async with session_cm as (context, page):
            if rpc_client is not None:
                rpc = rpc_client
            else:
                rpc = GPhotosRpcClient(
                    page,
                    allow_writes=False,
                    allow_shared_writes=False,
                    timeout_ms=config.browser.rpc_timeout_ms,
                )
                gdata = await rpc.extract_wiz_global_data()
                console.print(f"[cyan]Bağlı hesap:[/cyan] {gdata.account or 'Doğrulandı'}")

            synced_albums, samples_cached, albums_delta_skipped = await _sync_existing_albums(
                config,
                db,
                rpc,
                context,
                page,
                incremental=not force_full,
            )
            stats = db.get_pipeline_stats()
            frozen_albums = db.get_frozen_owned_albums()
            db.set_scan_state("last_album_sync_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    summary: dict[str, Any] = {
        "albums_synced": len(synced_albums),
        "albums_delta_skipped": albums_delta_skipped,
        "eligible_owned_albums": stats["eligible_owned_albums"],
        "frozen_owned_albums": stats["frozen_owned_albums"],
        "shared_albums": stats["shared_albums"],
        "albumed_dedup_keys": stats["albumed_dedup_keys"],
        "album_samples_cached": samples_cached,
        "frozen_titles": [title for title, _ in frozen_albums],
    }

    table = Table(title="Albüm Senkronizasyon Özeti")
    table.add_column("Metrik", style="cyan")
    table.add_column("Değer", style="bold green", justify="right")
    table.add_row("Senkronize Edilen Albüm", str(summary["albums_synced"]))
    table.add_row("Değişmeyen / Atlanan (Delta)", str(summary["albums_delta_skipped"]))
    table.add_row("Aktif Tematik Albüm (Hedef)", str(summary["eligible_owned_albums"]))
    table.add_row("Dondurulmuş / Salt-Okunur Albüm", str(summary["frozen_owned_albums"]))
    table.add_row("Paylaşılan Albüm (Salt-Okunur)", str(summary["shared_albums"]))
    table.add_row("Albümlerdeki Benzersiz Öğe (dedup_key)", str(summary["albumed_dedup_keys"]))
    table.add_row("Önbellekteki Albüm Örneği", str(summary["album_samples_cached"]))
    console.print(table)

    if frozen_albums:
        console.print("[yellow]Dondurulmuş (salt-okunur) kişisel albümler:[/yellow]")
        for title, count in frozen_albums:
            console.print(f"  - {title} ({count} öğe)")

    return summary


async def run_scan(
    config: AppConfig,
    *,
    limit: int = 200,
    skip_in_albums: bool | None = None,
    skip_videos: bool | None = None,
    sync_albums: bool = True,
    resume: bool = False,
    reset_cursor: bool = False,
    force_full_album_sync: bool = False,
    rpc_client: Any | None = None,
) -> dict[str, Any]:
    """Index existing albums + scan up to `limit` target photos and cache resized thumbnails + dHash."""
    config.ensure_directories()
    effective_skip_in_albums = config.scan.skip_in_albums if skip_in_albums is None else skip_in_albums
    effective_skip_videos = config.scan.skip_videos if skip_videos is None else skip_videos
    index_keys: set[str] = set()
    thumbs_dir = config.resolve_path(config.paths.thumbnails_dir)
    cursor_key = f"library_scan_cursor:{config.scan.library_source}"

    db_path = config.resolve_path(config.paths.db_path)
    with Database(db_path) as db:
        session_cm = (
            nullcontext((None, None))
            if rpc_client is not None
            else open_browser_session(config)
        )
        async with session_cm as (context, page):
            if rpc_client is not None:
                rpc = rpc_client
            else:
                rpc = GPhotosRpcClient(
                    page,
                    allow_writes=False,  # Phase 1 is strictly read-only
                    allow_shared_writes=False,
                    timeout_ms=config.browser.rpc_timeout_ms,
                )
                gdata = await rpc.extract_wiz_global_data()
                console.print(f"[cyan]Bağlı hesap:[/cyan] {gdata.account or 'Doğrulandı'}")

            synced_albums: list[RpcAlbum] = []
            samples_cached = 0
            albums_delta_skipped = 0
            if sync_albums:
                synced_albums, samples_cached, albums_delta_skipped = await _sync_existing_albums(
                    config,
                    db,
                    rpc,
                    context,
                    page,
                    incremental=not force_full_album_sync,
                )

            albumed_dedup_keys = db.get_all_albumed_dedup_keys()
            protected_keys = db.get_existing_protected_media_keys()
            ready_pending_keys = (
                db.get_ready_pending_media_keys() if (resume and not reset_cursor) else set()
            )

            queued_items: list[RpcLibraryItem] = []
            skipped_in_album_items: list[RpcLibraryItem] = []
            skipped_video_items: list[RpcLibraryItem] = []
            inspected_count = 0
            skipped_non_owned = 0
            skipped_already_processed = 0
            max_inspected = max(limit * 25, 10_000)

            next_page_id: str | None = None
            if reset_cursor:
                db.set_scan_state(cursor_key, "")
            elif resume:
                saved = (db.get_scan_state(cursor_key) or "").strip()
                next_page_id = saved or None
                if next_page_id:
                    console.print(f"[cyan]Tarama kaldığı sayfadan devam ediyor (cursor={next_page_id[:16]}...)[/cyan]")

            saved_cursor = next_page_id or ""
            while len(queued_items) < limit and inspected_count < max_inspected:
                page_items, next_cursor, _ = await rpc.get_library_page(
                    page_id=next_page_id,
                    page_size=config.scan.page_size,
                    source=config.scan.library_source,
                )
                if not page_items:
                    saved_cursor = ""
                    break

                broke_mid_page = False
                for idx, item in enumerate(page_items):
                    inspected_count += 1
                    if not item.is_owned:
                        skipped_non_owned += 1
                        continue
                    if item.media_key in protected_keys or item.media_key in ready_pending_keys:
                        skipped_already_processed += 1
                        continue

                    in_album = item.dedup_key in albumed_dedup_keys
                    if in_album and effective_skip_in_albums:
                        skipped_in_album_items.append(item)
                        continue
                    if effective_skip_videos and item.video_duration is not None and not item.is_live_photo:
                        skipped_video_items.append(item)
                        continue

                    queued_items.append(item)
                    if len(queued_items) >= limit:
                        if idx < len(page_items) - 1:
                            broke_mid_page = True
                        break

                if broke_mid_page:
                    saved_cursor = next_page_id or ""
                    break

                saved_cursor = next_cursor or ""
                if not next_cursor or len(queued_items) >= limit:
                    break
                next_page_id = next_cursor

            # A resumed scan must never skip rows lost before the cursor commit.
            # No network requests while holding the SQLite writer lock.
            with db.write_transaction():
                if skipped_in_album_items:
                    override_map = {
                        item.media_key: "skipped_in_album"
                        for item in skipped_in_album_items
                        if item.media_key not in protected_keys
                    }
                    db.upsert_photos_batch(
                        skipped_in_album_items,
                        albumed_dedup_keys=albumed_dedup_keys,
                        status_override_map=override_map,
                    )

                if skipped_video_items:
                    vid_override_map = {
                        item.media_key: "skipped_video"
                        for item in skipped_video_items
                        if item.media_key not in protected_keys
                    }
                    db.upsert_photos_batch(
                        skipped_video_items,
                        albumed_dedup_keys=albumed_dedup_keys,
                        status_override_map=vid_override_map,
                    )

                if queued_items:
                    db.upsert_photos_batch(
                        queued_items,
                        albumed_dedup_keys=albumed_dedup_keys,
                    )
                db.set_scan_state(cursor_key, saved_cursor)

            if queued_items:
                media_infos = await rpc.get_batch_media_info([i.media_key for i in queued_items])
                db.update_photo_metadata_batch(media_infos)

                if config.scan.enable_server_noise_index and hasattr(rpc, "search_library_keys"):
                    for query_str, noise_label in (("Screenshots", "screenshot"), ("Receipts", "receipt_doc")):
                        try:
                            s_mkeys, s_dkeys = await rpc.search_library_keys(
                                query_str,
                                max_pages=config.scan.server_noise_max_pages,
                            )
                            db.update_server_noise_hints(s_mkeys, s_dkeys, noise_label)
                        except Exception as exc:
                            logger.warning("Server noise index query '%s' failed: %s", query_str, exc)

                # Bounded backpressure worker pool (WP-3.1): avoids unbounded coroutine spikes at 50K+
                concurrency = max(1, int(config.browser.thumbnail_concurrency))
                thumb_queue: asyncio.Queue[RpcLibraryItem | None] = asyncio.Queue(
                    maxsize=concurrency * 2
                )
                downloaded_count = 0
                thumb_ext = ".webp" if "-rw" in (config.browser.thumbnail_size_param or "") else ".jpg"

                async def _process_thumb(item: RpcLibraryItem) -> None:
                    nonlocal downloaded_count
                    existing = find_existing_thumb_path(thumbs_dir, item.media_key)
                    dest = existing if existing is not None else resolve_sharded_thumb_path(
                        thumbs_dir, item.media_key, ext=thumb_ext
                    )
                    if existing is not None:
                        ok = True
                    elif context is None or page is None:
                        ok = False
                    else:
                        sized_url = build_sized_thumbnail_url(
                            item.thumbnail_url,
                            config.browser.thumbnail_size_param,
                        )
                        ok = await _download_via_context_or_page(context, page, sized_url, dest)
                    if ok:
                        try:
                            raw_bytes = await asyncio.to_thread(dest.read_bytes)
                            phash, sharpness = await asyncio.to_thread(
                                compute_thumb_metrics_from_bytes,
                                raw_bytes,
                                compute_sharpness=(item.video_duration is None),
                            )
                            db.update_photo_thumb_and_hash(
                                item.media_key,
                                str(dest),
                                phash,
                                sharpness_score=sharpness,
                            )
                            downloaded_count += 1
                            index_keys.add(item.media_key)
                        except Exception as exc:
                            db.update_photo_thumb_and_hash(
                                item.media_key,
                                str(dest),
                                None,
                                error_message=f"dhash error: {exc}",
                            )
                    else:
                        db.update_photo_thumb_and_hash(
                            item.media_key,
                            None,
                            None,
                            error_message="Thumbnail download failed",
                        )

                async def _thumb_worker() -> None:
                    while True:
                        queued_item = await thumb_queue.get()
                        try:
                            if queued_item is None:
                                return
                            await _process_thumb(queued_item)
                        finally:
                            thumb_queue.task_done()

                worker_count = min(concurrency, max(1, len(queued_items)))
                workers = [asyncio.create_task(_thumb_worker()) for _ in range(worker_count)]
                for item in queued_items:
                    await thumb_queue.put(item)
                for _ in range(worker_count):
                    await thumb_queue.put(None)
                await asyncio.gather(*workers)
            else:
                downloaded_count = 0

            pending_hashes = db.get_photos_for_burst_grouping()
            burst_assignments = assign_burst_groups(
                pending_hashes,
                max_distance=config.scan.burst_hamming_threshold,
                max_time_gap_seconds=config.scan.burst_max_gap_seconds,
            )
            db.update_burst_groups(burst_assignments)
            geo_propagated = 0
            if config.scan.enable_temporal_geo_propagation:
                geo_propagated = db.propagate_temporal_locations(
                    max_gap_minutes=config.scan.geo_propagation_max_gap_minutes,
                    max_distance_meters=config.scan.geo_propagation_max_distance_meters,
                )
            geo_stats: dict[str, Any] = {
                "resolved_coords": 0,
                "filled_missing_location_names": 0,
                "home_base_city": "",
                "home_base_days": 0,
                "bracket_propagated": 0,
            }
            if config.scan.enable_geo_intelligence:
                geo_cache_dir = config.resolve_path("data/.cache/geo")
                resolver = OfflineGeoResolver.from_cache_or_seed(
                    geo_cache_dir,
                    auto_download=config.scan.auto_download_geonames,
                )
                manual_home = (
                    (float(config.scan.home_base_coords[0]), float(config.scan.home_base_coords[1]))
                    if config.scan.home_base_coords and len(config.scan.home_base_coords) >= 2
                    else None
                )
                geo_stats = db.enrich_photos_geo_intelligence(
                    resolver,
                    home_base_radius_km=config.scan.home_base_radius_km,
                    day_trip_max_km=config.scan.day_trip_max_km,
                    trip_bracket_max_hours=config.scan.trip_geo_bracket_max_hours,
                    manual_home_coords=manual_home,
                )
            if config.scan.enable_people_sync and page is not None:
                await _sync_people_with_client(
                    config,
                    db,
                    rpc,
                    page,
                    max_clusters=config.scan.people_sync_max_clusters,
                    max_pages=config.scan.people_sync_max_pages,
                )
            db.backfill_photo_metadata(skip_videos=effective_skip_videos)
            db.set_scan_state("last_scan_completed_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    burst_dups = sum(1 for _, is_rep in burst_assignments.values() if not is_rep)
    summary: dict[str, Any] = {
        "albums_synced": len(synced_albums),
        "albums_delta_skipped": albums_delta_skipped,
        "albumed_dedup_keys": len(albumed_dedup_keys),
        "album_samples_cached": samples_cached,
        "inspected": inspected_count,
        "skipped_in_album": len(skipped_in_album_items),
        "skipped_video": len(skipped_video_items),
        "skipped_non_owned": skipped_non_owned,
        "skipped_already_processed": skipped_already_processed,
        "queued": len(queued_items),
        "thumbnails_cached": downloaded_count,
        "burst_duplicates": burst_dups,
        "geo_propagated": geo_propagated,
        "geo_resolved": int(geo_stats.get("resolved_coords", 0)),
        "geo_bracket_propagated": int(geo_stats.get("bracket_propagated", 0)),
        "home_base_city": str(geo_stats.get("home_base_city") or ""),
        "saved_cursor": saved_cursor,
    }

    table = Table(title="Faz 1 — Tarama Özeti")
    table.add_column("Metrik", style="cyan")
    table.add_column("Değer", style="bold green", justify="right")
    table.add_row("Senkronize Edilen Albüm", str(summary["albums_synced"]))
    table.add_row("Değişmeyen / Atlanan (Delta)", str(summary["albums_delta_skipped"]))
    table.add_row("Albümlerdeki Benzersiz Öğe (dedup_key)", str(summary["albumed_dedup_keys"]))
    table.add_row("Önbellekteki Albüm Örneği", str(summary["album_samples_cached"]))
    table.add_row("İncelenen Kütüphane Öğesi", str(summary["inspected"]))
    table.add_row("Önceden İşlenmiş (Atlanan)", str(summary["skipped_already_processed"]))
    table.add_row("Albümde Olduğu İçin Atlanan", str(summary["skipped_in_album"]))
    table.add_row("Video Olduğu İçin Atlanan", str(summary["skipped_video"]))
    table.add_row("Başkasına Ait (Atlanan)", str(summary["skipped_non_owned"]))
    table.add_row("Analiz Kuyruğuna Alınan (pending)", str(summary["queued"]))
    table.add_row(
        f"Önbellekteki Thumbnail (={config.browser.thumbnail_size_param})",
        str(summary["thumbnails_cached"]),
    )
    table.add_row("Seri Çekim (Burst) Kopyası", str(summary["burst_duplicates"]))
    table.add_row("Komşu Karelerden Konum Tamamlanan", str(summary["geo_propagated"]))
    table.add_row("Çevrimdışı Geo-Kodlanan (Şehir/Ülke)", str(summary["geo_resolved"]))
    table.add_row("Gezi Arası Konum Tamamlanan (Bracket)", str(summary["geo_bracket_propagated"]))
    if summary["home_base_city"]:
        table.add_row("Tespit Edilen Ev Üssü (Home Base)", summary["home_base_city"])
    console.print(table)
    from src.vector_index import auto_update

    index = await asyncio.to_thread(auto_update, config, index_keys)
    if index:
        summary["vector_index"] = index
        console.print(f"CLIP + DINO · {index['encoded']} new / yeni · {index['cached']} cached / önbellek")
    return summary
