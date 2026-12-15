"""Phase 1: Patchright persistent browser session & RPC library/album indexer."""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import shutil
import subprocess
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, nullcontext, suppress
from pathlib import Path
from typing import Any

from patchright.async_api import BrowserContext, Page, async_playwright
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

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
    """Locate a desktop Chrome executable on Windows/macOS/Linux for CDP fallback."""
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    return None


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
    except Exception as exc:
        logger.debug("context.request.get failed for %s: %s", url, exc)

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
    except Exception as exc:
        logger.warning("In-page thumbnail fetch failed for %s: %s", url, exc)

    return False


@asynccontextmanager
async def open_browser_session(
    config: AppConfig,
    *,
    force_headed: bool = False,
    cdp_url: str | None = None,
    launch_cdp_chrome: bool = False,
) -> AsyncIterator[tuple[BrowserContext, Page]]:
    """Open or attach to an authenticated Patchright Chrome session on photos.google.com."""
    config.ensure_directories()
    profile_dir = str(config.resolve_path(config.browser.profile_dir))
    effective_cdp = cdp_url or config.browser.cdp_url
    spawned_proc: subprocess.Popen[bytes] | None = None

    async with async_playwright() as pw:
        browser = None
        context: BrowserContext | None = None
        attached_cdp = False

        try:
            if effective_cdp or launch_cdp_chrome:
                target_cdp = effective_cdp or DEFAULT_CDP_URL
                try:
                    browser = await pw.chromium.connect_over_cdp(target_cdp)
                    attached_cdp = True
                except Exception as exc:
                    if not launch_cdp_chrome:
                        raise
                    chrome_exe = _find_chrome_executable()
                    if not chrome_exe:
                        raise RuntimeError(
                            "Google Chrome kurulumu bulunamadı; --cdp olmadan normal modda deneyin."
                        ) from exc
                    port = target_cdp.rsplit(":", 1)[-1].split("/")[0]
                    spawned_proc = subprocess.Popen(
                        [
                            chrome_exe,
                            f"--remote-debugging-port={port}",
                            f"--user-data-dir={profile_dir}",
                            "--no-first-run",
                            PHOTOS_HOME_URL,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    for _ in range(25):
                        await asyncio.sleep(0.5)
                        try:
                            browser = await pw.chromium.connect_over_cdp(target_cdp)
                            attached_cdp = True
                            break
                        except Exception:
                            continue
                    if not attached_cdp or browser is None:
                        raise RuntimeError(f"CDP Chrome bağlantısı kurulamadı: {target_cdp}") from exc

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
            if not cur_url.startswith("https://photos.google.com") or "/about" in cur_url:
                await page.goto(PHOTOS_HOME_URL, wait_until="domcontentloaded")
                await asyncio.sleep(1.5)

            yield context, page
        finally:
            if not attached_cdp and context is not None:
                await context.close()
            if spawned_proc is not None and spawned_proc.poll() is None:
                spawned_proc.terminate()
                try:
                    spawned_proc.wait(timeout=3)
                except Exception:
                    spawned_proc.kill()


async def run_init_login(
    config: AppConfig,
    *,
    cdp_mode: bool = False,
    cdp_url: str | None = None,
) -> None:
    """Open visible Chrome so the user can sign in once and persist session cookies."""
    console.print("[bold cyan]Chrome oturumu başlatılıyor...[/bold cyan]")
    async with open_browser_session(
        config,
        force_headed=True,
        cdp_url=cdp_url or (DEFAULT_CDP_URL if cdp_mode else None),
        launch_cdp_chrome=cdp_mode,
    ) as (context, page):
        rpc = GPhotosRpcClient(
            page,
            allow_writes=False,
            allow_shared_writes=False,
            timeout_ms=config.browser.rpc_timeout_ms,
        )
        try:
            gdata = await rpc.extract_wiz_global_data(force_refresh=True)
            console.print(
                f"[bold green]Oturum zaten aktif![/bold green] Hesap: [yellow]{gdata.account or 'Bilinmiyor'}[/yellow]"
            )
            return
        except AuthenticationRequiredError:
            pass

        console.print(
            "\n[bold yellow]Lütfen açılan Chrome penceresinde Google hesabınıza giriş yapın.[/bold yellow]\n"
            "Google Fotoğraflar ana akışı tamamen yüklendikten sonra burada [bold]Enter[/bold] tuşuna basın..."
        )
        await asyncio.to_thread(input)

        # If Google opened Photos in a new tab after login or /about redirect, switch to it
        for candidate in reversed(context.pages):
            c_url = candidate.url or ""
            if c_url.startswith("https://photos.google.com") and "/about" not in c_url:
                page = candidate
                rpc.page = page
                break

        cur_url = page.url or ""
        if (
            not cur_url.startswith("https://photos.google.com")
            or "/about" in cur_url
            or "accounts.google.com" in cur_url
        ):
            await page.goto(PHOTOS_HOME_URL, wait_until="domcontentloaded")
            await asyncio.sleep(2.0)

        with suppress(Exception):
            await page.wait_for_selector('script[data-id="_gd"]', state="attached", timeout=10_000)

        gdata = await rpc.extract_wiz_global_data(force_refresh=True)
        console.print(
            f"[bold green]Oturum doğrulandı ve kaydedildi.[/bold green] "
            f"Hesap: [yellow]{gdata.account or 'Doğrulandı'}[/yellow]"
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
                    db.set_scan_state(cursor_key, saved_cursor)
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
                    db.set_scan_state(cursor_key, saved_cursor)
                    break

                saved_cursor = next_cursor or ""
                db.set_scan_state(cursor_key, saved_cursor)
                if not next_cursor or len(queued_items) >= limit:
                    break
                next_page_id = next_cursor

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
    return summary
