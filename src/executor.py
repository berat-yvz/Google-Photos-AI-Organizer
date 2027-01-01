"""Phase 4: Deterministic allowlisted RPC executor with checkpointing and bisection."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import os
import random
import signal
import sqlite3
import threading
from collections import Counter
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from src.atomic_io import PipelineLock
from src.auth_and_scraper import open_browser_session
from src.config import AppConfig
from src.database import Database
from src.gphotos_rpc import BisectionStats, GPhotosRpcClient, apply_with_bisection
from src.logging_utils import bind_run_context, create_rotating_jsonl_handler
from src.models import PlanActionItem, PlanDocument
from src.safety import (
    SafetyViolationError,
    is_existing_album_eligible,
    validate_thematic_album_title,
)

logger = logging.getLogger(__name__)
console = Console()

_WRITABLE_ACTION_TYPES = frozenset({"add_to_existing", "create_and_add", "noise_album"})


def _configure_execution_file_logger(logs_dir: Path) -> logging.Handler:
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "execute.jsonl"
    handler = create_rotating_jsonl_handler(log_path, max_bytes=5 * 1024 * 1024, backup_count=5)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return handler


def create_sqlite_backup(
    db_path: Path,
    backup_dir: Path,
    *,
    keep: int = 5,
) -> Path | None:
    """Create a consistent SQLite hot backup before execute mutations, keeping only the latest `keep` snapshots."""
    if not db_path.exists():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    dest = backup_dir / f"organizer_{ts}.db"
    tmp_dest = backup_dir / f".organizer_{ts}.{os.getpid()}.db.tmp"
    src_conn = sqlite3.connect(str(db_path), timeout=30.0)
    dst_conn = sqlite3.connect(str(tmp_dest))
    try:
        src_conn.backup(dst_conn)
        if dst_conn.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise sqlite3.DatabaseError("Backup integrity check failed")
    except BaseException:
        dst_conn.close()
        src_conn.close()
        with contextlib.suppress(OSError):
            tmp_dest.unlink(missing_ok=True)
        raise
    else:
        dst_conn.close()
        src_conn.close()
        os.replace(tmp_dest, dest)

    existing = sorted(
        backup_dir.glob("organizer_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for stale in existing[max(1, int(keep)) :]:
        stale.unlink(missing_ok=True)
    return dest


def _render_dry_run_preview(
    doc: PlanDocument,
    writable: list[PlanActionItem],
    skip_actions: list[PlanActionItem],
    unassigned_actions: list[PlanActionItem],
    already_completed: int,
) -> None:
    grouped: Counter[tuple[str, str]] = Counter()
    for act in writable:
        grouped[(act.action_type, act.target_album_title or act.target_album_key or "?")] += 1

    table = Table(title=f"Faz 4 — Uygulama Önizlemesi (Dry-Run · {doc.plan_run_id})")
    table.add_column("İşlem", style="magenta")
    table.add_column("Hedef Albüm", style="cyan")
    table.add_column("Uygulanacak Adet", style="bold green", justify="right")
    for (atype, title), cnt in sorted(grouped.items(), key=lambda x: (-x[1], x[0][1])):
        table.add_row(atype, title, str(cnt))
    console.print(table)
    console.print(
        f"[yellow]Dry-Run:[/yellow] {len(writable)} yazılacak, {len(skip_actions)} atlanan, "
        f"{len(unassigned_actions)} inceleme bekleyen, {already_completed} önceden tamamlanmış. "
        "Uygulamak için [bold]--execute[/bold] ekleyin."
    )


async def run_execute(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    execute: bool = False,
    limit_actions: int | None = None,
    only_albums: list[str] | None = None,
    jitter_range: tuple[float, float] = (0.6, 1.8),
    rpc_client: Any | None = None,
    stop_event: threading.Event | None = None,
    acquire_lock: bool = True,
) -> dict[str, int]:
    """
    Apply an approved plan.json via allowlisted batchexecute RPCs (OXvT9d, E1Cajb, optional laUYf).
    Without execute=True, prints a preview and exits without opening the browser or mutating DB.
    """
    config.ensure_directories()
    target_plan_path = plan_path or config.resolve_path(config.paths.plan_path)
    if not target_plan_path.exists():
        raise FileNotFoundError(
            f"Plan dosyası bulunamadı: {target_plan_path}. Lütfen önce 'plan' komutunu çalıştırın."
        )

    raw_plan = target_plan_path.read_bytes()
    approved = os.environ.get("GPAO_APPROVED_PLAN_SHA256")
    if execute and approved and hashlib.sha256(raw_plan).hexdigest() != approved:
        raise RuntimeError("Onaylanan plan değişti. / Approved plan changed.")
    doc = PlanDocument.model_validate_json(raw_plan)
    del raw_plan
    if execute and any(
        a.action_type in _WRITABLE_ACTION_TYPES and a.media_key.startswith(("local:", "takeout:"))
        for a in doc.actions
    ):
        raise SafetyViolationError("Local imports cannot be written to Google Photos.")
    db_path = config.resolve_path(config.paths.db_path)
    lock_cm = (
        PipelineLock(db_path.parent / ".pipeline.lock", phase="execute")
        if (execute and acquire_lock)
        else nullcontext()
    )

    with lock_cm, Database(db_path) as db:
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
        completed_keys = db.get_completed_plan_media_keys()
        pending_actions = [a for a in doc.actions if a.media_key not in completed_keys]
        already_completed = len(doc.actions) - len(pending_actions)

        writable_actions = [a for a in pending_actions if a.action_type in _WRITABLE_ACTION_TYPES]
        if only_albums:
            wanted = {t.strip().casefold() for t in only_albums if t and t.strip()}
            writable_actions = [
                a
                for a in writable_actions
                if (a.target_album_title or "").strip().casefold() in wanted
            ]
        skip_actions = [a for a in pending_actions if a.action_type == "skip"]
        unassigned_actions = [a for a in pending_actions if a.action_type == "unassigned_review"]

        if limit_actions is not None:
            writable_actions = writable_actions[:limit_actions]

        if not execute:
            _render_dry_run_preview(
                doc, writable_actions, skip_actions, unassigned_actions, already_completed
            )
            return {
                "already_completed": already_completed,
                "albums_created": 0,
                "organized": 0,
                "failed": 0,
                "skipped": 0,
                "unassigned_review": len(unassigned_actions),
                "dry_run_pending": len(writable_actions),
            }

        db.sync_plan_actions_for_execution(doc.plan_run_id, pending_actions)
        if writable_actions:
            bak = create_sqlite_backup(
                db_path,
                db_path.parent / "backups",
                keep=5,
            )
            if bak is not None:
                console.print(f"[dim]Otomatik DB yedeği alındı: {bak}[/dim]")

        file_handler = _configure_execution_file_logger(config.resolve_path(config.paths.logs_dir))
        albums_created = 0
        organized_count = 0
        failed_count = 0
        skipped_count = 0
        interrupted = False
        bisection_stats = BisectionStats()
        drain_event = stop_event if stop_event is not None else threading.Event()
        prev_sig_handlers: dict[int, Any] = {}

        def _handle_shutdown_signal(signum: int, _frame: Any) -> None:
            if drain_event.is_set():
                raise KeyboardInterrupt
            drain_event.set()
            logger.warning(
                "Shutdown signal (%s) received; draining active batch and committing checkpoint...",
                signum,
            )

        if threading.current_thread() is threading.main_thread():
            for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
                sig = getattr(signal, sig_name, None)
                if sig is None:
                    continue
                with contextlib.suppress(ValueError, OSError):
                    prev_sig_handlers[int(sig)] = signal.signal(sig, _handle_shutdown_signal)

        run_ctx = bind_run_context(run_id=doc.plan_run_id, phase="execute")
        run_ctx.__enter__()

        try:
            # Group writable actions and enforce all safety guards before launching browser
            groups: dict[tuple[str | None, str], list[PlanActionItem]] = {}
            for act in writable_actions:
                title = (act.target_album_title or "").strip()
                if not act.target_album_key and not title:
                    db.mark_actions_failed([act.media_key], "Missing target album title/key")
                    failed_count += 1
                    continue
                groups.setdefault((act.target_album_key, title), []).append(act)

            for target_key, target_title in groups:
                if target_key:
                    alb_row = db.get_album_by_key(target_key)
                    if alb_row is not None:
                        eff_title = target_title or str(alb_row["title"])
                        if not bool(alb_row["is_thematic_eligible"]):
                            raise SafetyViolationError(
                                f"Hariç tutulan / tarihli albüme yazma engellendi: '{eff_title}' ({target_key})"
                            )
                        if bool(alb_row["is_shared"]) and not config.albums.allow_shared_album_writes:
                            raise SafetyViolationError(
                                f"Paylaşılan albüme yazma devre dışı: '{eff_title}' ({target_key})"
                            )
                    elif target_title:
                        eligible = is_existing_album_eligible(
                            target_title,
                            exclude_dated=config.albums.exclude_dated_existing_albums,
                            exclude_catchall=config.albums.exclude_catchall_existing_albums,
                            allowlist=config.albums.allowlist_existing_albums,
                            blocklist=config.albums.blocklist_existing_albums,
                            source="existing",
                        )
                        if not eligible:
                            raise SafetyViolationError(
                                f"Hariç tutulan / engelli albüme yazma engellendi: '{target_title}' ({target_key})"
                            )
                else:
                    ok, reason = validate_thematic_album_title(target_title)
                    if not ok:
                        raise SafetyViolationError(
                            f"Tarih yasağı ihlali (yeni albüm engellendi): {reason}"
                        )
                    existing = db.get_album_by_title(
                        target_title,
                        include_shared=config.albums.allow_shared_album_writes,
                    )
                    if existing is not None and not bool(existing["is_thematic_eligible"]):
                        raise SafetyViolationError(
                            f"Hariç tutulan / engelli albüme yazma engellendi: '{existing['title']}' ({existing['album_media_key']})"
                        )

            if groups:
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
                            allow_writes=True,
                            allow_shared_writes=config.albums.allow_shared_album_writes,
                            timeout_ms=config.browser.rpc_timeout_ms,
                        )
                        await rpc.extract_wiz_global_data()
                        logger.info(
                            "Executing plan %s (authenticated Google session verified)",
                            doc.plan_run_id,
                        )

                    batch_size = config.albums.write_batch_size
                    item_limit = config.albums.album_item_limit

                    with Progress(
                        SpinnerColumn(),
                        TextColumn("[progress.description]{task.description}"),
                        BarColumn(),
                        TextColumn("{task.completed}/{task.total}"),
                        console=console,
                    ) as progress:
                        task_id = progress.add_task("Albüm işlemleri uygulanıyor...", total=len(writable_actions))

                        for (target_key, target_title), group_actions in groups.items():
                            dedup_map = {a.media_key: a.dedup_key for a in group_actions}

                            # Resolve or create primary target album
                            is_shared = False
                            current_item_count = 0
                            resolved_key = target_key
                            resolved_title = target_title

                            if resolved_key:
                                alb_row = db.get_album_by_key(resolved_key)
                                if alb_row is not None:
                                    is_shared = bool(alb_row["is_shared"])
                                    is_eligible = bool(alb_row["is_thematic_eligible"])
                                    current_item_count = int(alb_row["item_count"] or 0)
                                    resolved_title = resolved_title or str(alb_row["title"])
                                    if not is_eligible:
                                        raise SafetyViolationError(
                                            f"Hariç tutulan / tarihli albüme yazma engellendi: '{resolved_title}' ({resolved_key})"
                                        )
                                if is_shared and not config.albums.allow_shared_album_writes:
                                    raise SafetyViolationError(
                                        f"Paylaşılan albüme yazma devre dışı: '{resolved_title}' ({resolved_key})"
                                    )
                            else:
                                ok, reason = validate_thematic_album_title(resolved_title)
                                if not ok:
                                    raise SafetyViolationError(
                                        f"Tarih yasağı ihlali (yeni albüm engellendi): {reason}"
                                    )
                                existing = db.get_album_by_title(
                                    resolved_title,
                                    include_shared=config.albums.allow_shared_album_writes,
                                )
                                if existing is not None:
                                    if not bool(existing["is_thematic_eligible"]):
                                        raise SafetyViolationError(
                                            f"Hariç tutulan / engelli albüme yazma engellendi: '{existing['title']}' ({existing['album_media_key']})"
                                        )
                                    resolved_key = str(existing["album_media_key"])
                                    is_shared = bool(existing["is_shared"])
                                    current_item_count = int(existing["item_count"] or 0)
                                    resolved_title = str(existing["title"])
                                else:
                                    resolved_key = await rpc.create_album(resolved_title)
                                    db.register_created_album(resolved_key, resolved_title)
                                    albums_created += 1
                                    logger.info("Created album '%s' -> %s", resolved_title, resolved_key)

                            # Build (album_key, album_title, is_shared, media_keys_slice) taking 20k limit into account
                            allocations: list[tuple[str, str, bool, list[str]]] = []
                            remaining_keys = [a.media_key for a in group_actions]
                            remaining_cap = max(0, item_limit - current_item_count)

                            if remaining_cap > 0:
                                first_slice = remaining_keys[:remaining_cap]
                                remaining_keys = remaining_keys[remaining_cap:]
                                allocations.append((resolved_key, resolved_title, is_shared, first_slice))

                            overflow_idx = 2
                            while remaining_keys:
                                overflow_title = f"{resolved_title} ({overflow_idx})"
                                overflow_idx += 1
                                ok, reason = validate_thematic_album_title(overflow_title)
                                if not ok:
                                    raise SafetyViolationError(f"Taşma albüm adı geçersiz: {reason}")
                                existing_ov = db.get_album_by_title(overflow_title, include_shared=False)
                                if existing_ov is not None:
                                    if not bool(existing_ov["is_thematic_eligible"]):
                                        logger.info(
                                            "Skipping non-eligible overflow album '%s' (trying next index).",
                                            overflow_title,
                                        )
                                        continue
                                    ov_key = str(existing_ov["album_media_key"])
                                    ov_cap = max(0, item_limit - int(existing_ov["item_count"] or 0))
                                    if ov_cap == 0:
                                        continue
                                else:
                                    ov_key = await rpc.create_album(overflow_title)
                                    db.register_created_album(ov_key, overflow_title)
                                    albums_created += 1
                                    ov_cap = item_limit
                                    logger.info("Created overflow album '%s' -> %s", overflow_title, ov_key)

                                slice_keys = remaining_keys[:ov_cap]
                                remaining_keys = remaining_keys[ov_cap:]
                                allocations.append((ov_key, overflow_title, False, slice_keys))

                            # Execute 250-item chunks with Bisection + checkpoint + jitter
                            for alloc_idx, (alb_key, alb_title, alb_shared, keys_to_add) in enumerate(allocations):
                                if alb_shared and not config.albums.allow_shared_album_writes:
                                    raise SafetyViolationError(
                                        f"Paylaşılan albüme yazma devre dışı: '{alb_title}' ({alb_key})"
                                    )

                                async def _write_chunk(
                                    chunk: list[str],
                                    *,
                                    _key: str = alb_key,
                                    _shared: bool = alb_shared,
                                ) -> Any:
                                    if _shared:
                                        return await rpc.add_items_to_shared_album(chunk, _key)
                                    return await rpc.add_items_to_album(chunk, _key)

                                chunks = [
                                    keys_to_add[i : i + batch_size]
                                    for i in range(0, len(keys_to_add), batch_size)
                                ]
                                for c_idx, chunk in enumerate(chunks):
                                    chunk_stats = BisectionStats()
                                    outcome = await apply_with_bisection(
                                        _write_chunk,
                                        chunk,
                                        stats=chunk_stats,
                                    )
                                    bisection_stats.applied += chunk_stats.applied
                                    bisection_stats.rejected += chunk_stats.rejected
                                    bisection_stats.not_isolated += chunk_stats.not_isolated
                                    if outcome.applied_items:
                                        db.mark_actions_completed(
                                            outcome.applied_items,
                                            target_album_key=alb_key,
                                            target_album_title=alb_title,
                                            dedup_map=dedup_map,
                                        )
                                        organized_count += len(outcome.applied_items)
                                        logger.info(
                                            "Added %d items to '%s' (%s)",
                                            len(outcome.applied_items),
                                            alb_title,
                                            alb_key,
                                        )
                                    if outcome.failed_items:
                                        err_msg = str(outcome.error or "Rejected by Google Photos RPC")
                                        db.mark_actions_failed(outcome.failed_items, err_msg)
                                        failed_count += len(outcome.failed_items)
                                        logger.error(
                                            "Failed %d items for '%s': %s",
                                            len(outcome.failed_items),
                                            alb_title,
                                            err_msg,
                                        )

                                    progress.advance(task_id, advance=len(chunk))
                                    if drain_event.is_set():
                                        interrupted = True
                                        break
                                    has_more = (c_idx + 1 < len(chunks)) or (alloc_idx + 1 < len(allocations))
                                    if has_more and jitter_range[1] > 0:
                                        await asyncio.sleep(random.uniform(*jitter_range))
                                if interrupted:
                                    break
                            if interrupted:
                                break

            # Handle skip actions locally in SQLite (skip if draining after interrupt)
            if skip_actions and not interrupted:
                skipped_count = db.mark_actions_skipped([a.media_key for a in skip_actions])

        finally:
            for sig_num, prev_h in prev_sig_handlers.items():
                with contextlib.suppress(ValueError, OSError):
                    signal.signal(sig_num, prev_h)
            run_ctx.__exit__(None, None, None)
            logger.removeHandler(file_handler)
            file_handler.close()

    summary = {
        "already_completed": already_completed,
        "albums_created": albums_created,
        "organized": organized_count,
        "failed": failed_count,
        "skipped": skipped_count,
        "unassigned_review": len(unassigned_actions),
        "interrupted": int(interrupted),
    }

    res_table = Table(title="Faz 4 — Uygulama Özeti")
    res_table.add_column("Metrik", style="cyan")
    res_table.add_column("Değer", style="bold green", justify="right")
    res_table.add_row("Önceden Tamamlanmış (Atlandı)", str(summary["already_completed"]))
    res_table.add_row("Oluşturulan Yeni Albüm", str(summary["albums_created"]))
    res_table.add_row("Albüme Eklenen", str(summary["organized"]))
    res_table.add_row("Başarısız / Reddedilen", str(summary["failed"]))
    res_table.add_row("Yerelde Atlanan", str(summary["skipped"]))
    res_table.add_row("Manuel İnceleme Bekleyen", str(summary["unassigned_review"]))
    console.print(res_table)
    return summary
