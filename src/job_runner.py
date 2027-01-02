"""Thread-safe, allowlisted subprocess job runner for the local Preview Control Center."""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.logging_utils import redact_sensitive_text

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_ALLOWED_ALGORITHMS = frozenset({"agglomerative", "hdbscan", "finch"})
_ALLOWED_EMBED_PROVIDERS = frozenset({"gemini", "ollama", "local_tfidf"})


def build_autopilot_steps(
    options: dict[str, Any] | None = None,
    *,
    config_path: Path = Path("config.yaml"),
) -> list[dict[str, Any]]:
    """Build the allowlisted overnight autopilot pipeline steps in dependency order."""
    opts = options or {}
    raw_scan_limit = opts.get("scan_limit")
    scan_limit = max(100, min(50000, int(2000 if raw_scan_limit is None else raw_scan_limit)))
    embed_provider = str(opts.get("embedding_provider") or "").strip().lower()
    if embed_provider and embed_provider not in _ALLOWED_EMBED_PROVIDERS:
        raise ValueError(f"Geçersiz embedding sağlayıcısı: '{embed_provider}'")
    only_cached = bool(opts.get("only_cached_embeddings", False))
    if not isinstance(opts.get("include_execute", False), bool):
        raise ValueError("include_execute must be a boolean")
    include_execute = opts.get("include_execute", False)
    if include_execute and opts.get("confirmed") is not True:
        raise ValueError(
            "Otopilot içinde Google Fotoğraflar'a yazma adımı için onay kutusu işaretlenmelidir."
        )

    plan_opts: dict[str, Any] = {}
    if embed_provider:
        plan_opts["embedding_provider"] = embed_provider
    if only_cached:
        plan_opts["only_cached_embeddings"] = True

    steps: list[dict[str, Any]] = [
        {
            "action": "sync-albums",
            "args": build_allowlisted_cli_args("sync-albums", {}, config_path=config_path),
        },
        {
            "action": "scan",
            "args": build_allowlisted_cli_args(
                "scan",
                {"limit": scan_limit, "resume": True},
                config_path=config_path,
            ),
        },
        {
            "action": "backfill-metadata",
            "args": build_allowlisted_cli_args("backfill-metadata", {}, config_path=config_path),
        },
        {
            "action": "geo-enrich",
            "args": build_allowlisted_cli_args("geo-enrich", {}, config_path=config_path),
        },
        {
            "action": "analyze",
            "args": build_allowlisted_cli_args("analyze", {}, config_path=config_path),
        },
        {
            "action": "plan",
            "args": build_allowlisted_cli_args("plan", plan_opts, config_path=config_path),
            "fallback_args": (
                build_allowlisted_cli_args(
                    "plan",
                    {"embedding_provider": "local_tfidf"},
                    config_path=config_path,
                )
                if embed_provider != "local_tfidf"
                else None
            ),
        },
        {
            "action": "audit-albums",
            "args": build_allowlisted_cli_args("audit-albums", {}, config_path=config_path),
        },
        {
            "action": "cleanup",
            "args": build_allowlisted_cli_args("cleanup", {}, config_path=config_path),
        },
    ]

    if include_execute:
        steps.append(
            {
                "action": "execute",
                "args": build_allowlisted_cli_args(
                    "execute",
                    {"confirmed": True},
                    config_path=config_path,
                ),
            }
        )

    return steps


def strip_ansi(text: str) -> str:
    """Remove ANSI terminal control sequences so browser logs stay readable."""
    return _ANSI_ESCAPE_RE.sub("", text)


def build_allowlisted_cli_args(
    action: str,
    options: dict[str, Any] | None = None,
    *,
    config_path: Path = Path("config.yaml"),
) -> list[str]:
    """Validate an action name and options against a strict allowlist and return CLI args."""
    opts = options or {}
    act = (action or "").strip().lower()
    cfg_arg = ["--config", str(config_path)]

    if act == "scan":
        raw_lim = opts.get("limit")
        limit = max(1, min(50000, int(200 if raw_lim is None else raw_lim)))
        args = ["scan", "--limit", str(limit)]
        if opts.get("resume", True):
            args.append("--resume")
        return args + cfg_arg

    if act == "analyze":
        args = ["analyze"]
        if opts.get("limit"):
            args.extend(["--limit", str(max(1, min(10000, int(opts["limit"]))))])
        return args + cfg_arg

    if act == "plan":
        if opts.get("fusion") is True:
            return ["plan", "--fusion", *cfg_arg]
        args = ["plan"]
        algo = str(opts.get("cluster_algorithm") or "").strip().lower()
        if algo:
            if algo not in _ALLOWED_ALGORITHMS:
                raise ValueError(f"Geçersiz kümeleme algoritması: '{algo}'")
            args.extend(["--cluster-algo", algo])
        provider = str(opts.get("embedding_provider") or "").strip().lower()
        if provider:
            if provider not in _ALLOWED_EMBED_PROVIDERS:
                raise ValueError(f"Geçersiz embedding sağlayıcısı: '{provider}'")
            args.extend(["--embedding-provider", provider])
        if opts.get("only_cached_embeddings"):
            args.append("--only-cached-embeddings")
        return args + cfg_arg

    if act == "execute":
        if opts.get("confirmed") is not True:
            raise ValueError("Google Fotoğraflar'a yazma işlemi için onay kutusu işaretlenmelidir.")
        args = ["execute", "--execute"]
        if opts.get("limit_actions"):
            args.extend(["--limit-actions", str(max(1, min(20000, int(opts["limit_actions"]))))])
        return args + cfg_arg

    if act == "init-login":
        args = ["init-login"]
        if opts.get("check_only"):
            args.append("--check-only")
        cdp_url_val = str(opts.get("cdp_url") or "").strip()
        if cdp_url_val:
            from src.auth_and_scraper import is_loopback_cdp_url

            if not is_loopback_cdp_url(cdp_url_val):
                raise ValueError(
                    "CDP adresi yalnızca yerel loopback (http://127.0.0.1:<port> veya http://localhost:<port>) olabilir."
                )
            args.extend(["--cdp-url", cdp_url_val])
        if opts.get("timeout") is not None:
            timeout_val = max(15, min(900, int(opts["timeout"])))
            args.extend(["--timeout", str(timeout_val)])
        return args + cfg_arg

    if act == "sync-albums":
        return ["sync-albums", *cfg_arg]

    if act == "audit-albums":
        return ["audit-albums", *cfg_arg]

    if act == "doctor":
        return ["doctor", *cfg_arg]

    if act == "estimate":
        return ["estimate", *cfg_arg]

    if act == "backfill-metadata":
        return ["backfill-metadata", *cfg_arg]

    if act == "geo-enrich":
        return ["geo-enrich", "--no-download", *cfg_arg]

    if act == "cleanup":
        return ["cleanup", "--execute", *cfg_arg]

    raise ValueError(f"İzin verilmeyen veya bilinmeyen işlem: '{action}'")


@dataclass
class JobRecord:
    """State and buffered output of a single background CLI execution (or multi-step autopilot)."""

    job_id: str
    action: str
    args: list[str]
    status: str = "running"  # running | completed | failed | cancelled
    started_at: str = ""
    finished_at: str | None = None
    exit_code: int | None = None
    logs: deque[str] = field(default_factory=lambda: deque(maxlen=400))
    steps: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "action": self.action,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "exit_code": self.exit_code,
            "logs": [redact_sensitive_text(line) for line in self.logs],
            "steps": [dict(s) for s in self.steps],
            "summary": dict(self.summary) if self.summary is not None else None,
        }


def _read_pipeline_snapshot(config_path: Path) -> dict[str, int] | None:
    """Safely read compact pipeline counters from SQLite for autopilot before/after deltas."""
    try:
        if not config_path.exists():
            return None
        from src.config import load_config
        from src.database import Database

        cfg = load_config(config_path)
        db_path = cfg.resolve_path(cfg.paths.db_path)
        if not db_path.exists():
            return None
        with Database(db_path) as db:
            st = db.get_pipeline_stats()
        by = st.get("photos_by_status") or {}
        if not isinstance(by, dict):
            by = {}
        return {
            "total_photos": int(st.get("total_photos") or 0),
            "pending": int(by.get("pending") or 0),
            "analyzed": int(by.get("analyzed") or 0),
            "planned": int(by.get("planned") or 0),
            "organized": int(by.get("organized") or 0),
            "owned_albums": int(st.get("owned_albums") or 0),
        }
    except Exception:
        return None


class JobBusyError(RuntimeError):
    """Raised when attempting to launch a new job while another job is still running."""


def _terminate_proc_safely(proc: subprocess.Popen[str], grace_sec: float = 3.0) -> int:
    """Terminate a subprocess gracefully, escalating to kill() if it ignores termination."""
    with contextlib.suppress(OSError):
        proc.terminate()
    deadline = time.monotonic() + max(0.2, grace_sec)
    while time.monotonic() < deadline:
        rc = proc.poll()
        if rc is not None:
            return int(rc)
        time.sleep(0.05)
    with contextlib.suppress(OSError):
        proc.kill()
    try:
        return int(proc.wait(timeout=3.0))
    except subprocess.TimeoutExpired:
        return -9


class BackgroundJobManager:
    """Manages one active CLI subprocess (or multi-step autopilot sequence) at a time with live log capture."""

    def __init__(
        self,
        *,
        workdir: Path,
        config_path: Path = Path("config.yaml"),
        cmd_builder: Any | None = None,
    ) -> None:
        self.workdir = Path(workdir)
        self.config_path = Path(config_path)
        self._cmd_builder = cmd_builder
        self._lock = threading.Lock()
        self._active_job: JobRecord | None = None
        self._active_proc: subprocess.Popen[str] | None = None
        self._last_job: JobRecord | None = None
        self._cancel_requested = False

    def _build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONLEGACYWINDOWSSTDIO"] = "0"
        env["NO_COLOR"] = "1"
        env["TERM"] = "dumb"
        return env

    def _build_cmd(self, cli_args: list[str]) -> list[str]:
        if self._cmd_builder is not None:
            return list(self._cmd_builder(cli_args))
        if getattr(sys, "frozen", False):
            return [sys.executable, *cli_args]
        return [sys.executable, "-X", "utf8", "-u", str(Path(__file__).resolve().parents[1] / "main.py"), *cli_args]

    @contextlib.contextmanager
    def require_idle(self) -> Iterator[None]:
        """Exclude concurrent starts for the entire profile reset."""
        with self._lock:
            if self._active_job is not None:
                raise JobBusyError("Aktif işlem sürüyor. / A job is running.")
            yield

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active_job": self._active_job.to_dict() if self._active_job else None,
                "last_job": self._last_job.to_dict() if self._last_job else None,
            }

    def start_job(self, action: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
        act = (action or "").strip().lower()
        if act == "autopilot":
            return self.start_autopilot(options)

        cli_args = build_allowlisted_cli_args(
            act,
            options,
            config_path=self.config_path,
        )
        cmd = self._build_cmd(cli_args)
        env = self._build_env()
        if act == "plan" and options and options.get("fusion") is True and options.get("_fusion_plan"):
            env["GPAO_FUSION_PLAN"] = str(options["_fusion_plan"])
            env["GPAO_FUSION_DB"] = str(options["_fusion_db"])
        if act == "execute" and options and options.get("_plan_digest"):
            env["GPAO_APPROVED_PLAN_SHA256"] = options["_plan_digest"]

        with self._lock:
            if self._active_job is not None and self._active_job.status == "running":
                raise JobBusyError(
                    f"Şu anda zaten '{self._active_job.action}' işlemi çalışıyor."
                )
            job = JobRecord(
                job_id=f"job_{uuid.uuid4().hex[:8]}",
                action=act,
                args=cli_args,
                status="running",
                started_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            )
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.workdir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            self._active_job = job
            self._active_proc = proc
            self._cancel_requested = False

        th = threading.Thread(target=self._pump_output, args=(job, proc), daemon=True)
        th.start()
        return job.to_dict()

    def start_autopilot(
        self,
        options: dict[str, Any] | None = None,
        *,
        custom_steps: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Launch a fault-tolerant overnight multi-step pipeline that continues on errors or hangs."""
        opts = options or {}
        step_specs = (
            list(custom_steps)
            if custom_steps is not None
            else build_autopilot_steps(opts, config_path=self.config_path)
        )
        if not step_specs:
            raise ValueError("Otopilot için en az bir adım gereklidir.")

        if "step_timeout_sec" in opts and opts["step_timeout_sec"] is not None:
            step_timeout_sec = max(0.3, min(14400.0, float(opts["step_timeout_sec"])))
        else:
            raw_min = opts.get("step_timeout_minutes")
            step_timeout_min = max(5, min(240, int(60 if raw_min is None else raw_min)))
            step_timeout_sec = float(step_timeout_min * 60)

        if "idle_timeout_sec" in opts and opts["idle_timeout_sec"] is not None:
            idle_timeout_sec = max(0.2, min(3600.0, float(opts["idle_timeout_sec"])))
        else:
            idle_timeout_sec = min(step_timeout_sec, 600.0)

        fallback_local_plan = bool(opts.get("fallback_local_plan", True))
        raw_cycles = opts.get("max_cycles")
        max_cycles = max(1, min(14, int(1 if raw_cycles is None else raw_cycles)))
        if "cycle_wait_sec" in opts and opts["cycle_wait_sec"] is not None:
            cycle_wait_sec = max(0.05, min(86400.0, float(opts["cycle_wait_sec"])))
        else:
            raw_wait_h = opts.get("cycle_wait_hours")
            cycle_wait_sec = float(max(1, min(24, int(6 if raw_wait_h is None else raw_wait_h))) * 3600)

        step_states = [
            {
                "index": idx + 1,
                "action": str(spec["action"]),
                "status": "pending",
                "exit_code": None,
                "started_at": None,
                "finished_at": None,
                "duration_sec": None,
                "note": "",
            }
            for idx, spec in enumerate(step_specs)
        ]

        with self._lock:
            if self._active_job is not None and self._active_job.status == "running":
                raise JobBusyError(
                    f"Şu anda zaten '{self._active_job.action}' işlemi çalışıyor."
                )
            job = JobRecord(
                job_id=f"auto_{uuid.uuid4().hex[:8]}",
                action="autopilot",
                args=[s["action"] for s in step_specs],
                status="running",
                started_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                logs=deque(maxlen=1200),
                steps=step_states,
            )
            self._active_job = job
            self._active_proc = None
            self._cancel_requested = False

        th = threading.Thread(
            target=self._run_autopilot_sequence,
            args=(
                job,
                step_specs,
                step_timeout_sec,
                idle_timeout_sec,
                fallback_local_plan,
                max_cycles,
                cycle_wait_sec,
            ),
            daemon=True,
        )
        th.start()
        return job.to_dict()

    def _run_single_autopilot_cmd(
        self,
        job: JobRecord,
        cli_args: list[str],
        *,
        step_timeout_sec: float,
        idle_timeout_sec: float,
    ) -> tuple[str, int]:
        """Run one subprocess with both total and idle-output watchdogs.

        Returns (outcome, exit_code) where outcome is 'completed' | 'failed' | 'timed_out' | 'cancelled'.
        """
        cmd = self._build_cmd(cli_args)
        env = self._build_env()
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.workdir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as exc:
            with self._lock:
                job.logs.append(f"[OTOPİLOT] Alt süreç başlatılamadı: {exc}")
            return "failed", -1

        with self._lock:
            self._active_proc = proc

        state = {"last_output": time.monotonic()}

        def _reader() -> None:
            if proc.stdout is None:
                return
            try:
                for raw_line in proc.stdout:
                    state["last_output"] = time.monotonic()
                    cleaned = strip_ansi(raw_line.rstrip("\r\n"))
                    if cleaned:
                        with self._lock:
                            job.logs.append(cleaned)
            except OSError:
                pass

        reader_th = threading.Thread(target=_reader, daemon=True)
        reader_th.start()

        t_start = time.monotonic()
        outcome = "completed"
        rc = 0
        try:
            while True:
                polled = proc.poll()
                if polled is not None:
                    rc = int(polled)
                    with self._lock:
                        was_cancelled = self._cancel_requested
                    outcome = "cancelled" if was_cancelled else ("completed" if rc == 0 else "failed")
                    break

                with self._lock:
                    cancelled = self._cancel_requested
                if cancelled:
                    rc = _terminate_proc_safely(proc)
                    outcome = "cancelled"
                    break

                now = time.monotonic()
                if (now - t_start) > step_timeout_sec:
                    with self._lock:
                        job.logs.append(
                            f"[OTOPİLOT] Adım toplam süre sınırını ({int(step_timeout_sec)} sn) aştı — sonlandırılıp sonraki adıma geçiliyor."
                        )
                    rc = _terminate_proc_safely(proc)
                    outcome = "timed_out"
                    break

                if (now - state["last_output"]) > idle_timeout_sec:
                    with self._lock:
                        job.logs.append(
                            f"[OTOPİLOT] Adım {int(idle_timeout_sec)} sn boyunca çıktı üretmedi (takılma algılandı) — sonlandırılıp sonraki adıma geçiliyor."
                        )
                    rc = _terminate_proc_safely(proc)
                    outcome = "timed_out"
                    break

                time.sleep(0.1)
        finally:
            reader_th.join(timeout=1.5)
            with contextlib.suppress(OSError):
                if proc.stdout is not None:
                    proc.stdout.close()
            with self._lock:
                if self._active_proc is proc:
                    self._active_proc = None

        return outcome, rc

    def _run_autopilot_sequence(
        self,
        job: JobRecord,
        step_specs: list[dict[str, Any]],
        step_timeout_sec: float,
        idle_timeout_sec: float,
        fallback_local_plan: bool,
        max_cycles: int = 1,
        cycle_wait_sec: float = 21600.0,
    ) -> None:
        total = len(step_specs)
        seq_t0 = time.monotonic()
        before_counts = _read_pipeline_snapshot(self.config_path)
        with self._lock:
            job.logs.append(
                f"[OTOPİLOT] Gece modu başlatıldı: {total} adım · {max_cycles} tur · "
                f"adım sınırı={int(step_timeout_sec)} sn · donma sınırı={int(idle_timeout_sec)} sn"
            )

        had_failure = False
        cancelled_midway = False
        try:
            for cycle_idx in range(1, max_cycles + 1):
                if cycle_idx > 1:
                    with self._lock:
                        job.logs.append(
                            f"══════════ [OTOPİLOT TUR {cycle_idx}/{max_cycles}] Yeni tur başlıyor ══════════"
                        )
                        for s in job.steps:
                            s["status"] = "pending"
                            s["exit_code"] = None
                            s["started_at"] = None
                            s["finished_at"] = None
                            s["duration_sec"] = None
                            s["note"] = ""

                for idx, spec in enumerate(step_specs):
                    with self._lock:
                        if self._cancel_requested:
                            cancelled_midway = True
                            break
                        step_rec = job.steps[idx]
                        if spec["action"] == "execute" and (
                            not any(step["action"] == "plan" for step in job.steps[:idx])
                            or any(step["status"] != "completed" for step in job.steps[:idx])
                        ):
                            step_rec.update(status="failed", exit_code=2, note="Incomplete pipeline")
                            job.logs.append("Uygulama durduruldu. / Incomplete pipeline, write blocked.")
                            had_failure = True
                            continue
                        step_rec["status"] = "running"
                        step_rec["started_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                        job.logs.append(
                            f"────────── [OTOPİLOT T{cycle_idx} · {idx + 1}/{total}] Başlatılıyor: {spec['action']} ──────────"
                        )

                    t0 = time.monotonic()
                    outcome, rc = self._run_single_autopilot_cmd(
                        job,
                        list(spec["args"]),
                        step_timeout_sec=step_timeout_sec,
                        idle_timeout_sec=idle_timeout_sec,
                    )

                    # Automatic local_tfidf fallback if primary `plan` step fails (e.g. overnight API quota)
                    note = ""
                    if (
                        outcome in {"failed", "timed_out"}
                        and spec.get("action") == "plan"
                        and fallback_local_plan
                        and spec.get("fallback_args")
                        and not self._cancel_requested
                    ):
                        with self._lock:
                            job.logs.append(
                                "[OTOPİLOT] Plan adımı birincil motorla başarısız oldu — yerel (local_tfidf) yedek plan deneniyor..."
                            )
                        fb_outcome, fb_rc = self._run_single_autopilot_cmd(
                            job,
                            list(spec["fallback_args"]),
                            step_timeout_sec=step_timeout_sec,
                            idle_timeout_sec=idle_timeout_sec,
                        )
                        if fb_outcome == "completed":
                            outcome, rc = "completed", 0
                            note = "local_tfidf yedek"
                        elif fb_outcome == "cancelled":
                            outcome, rc = "cancelled", fb_rc

                    had_failure |= outcome in {"failed", "timed_out"}
                    dur = round(time.monotonic() - t0, 1)
                    with self._lock:
                        step_rec = job.steps[idx]
                        step_rec["status"] = outcome
                        step_rec["exit_code"] = int(rc)
                        step_rec["finished_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                        step_rec["duration_sec"] = dur
                        if note:
                            step_rec["note"] = note
                        if outcome == "completed":
                            suffix = f" ({note})" if note else ""
                            job.logs.append(
                                f"[OTOPİLOT T{cycle_idx} · {idx + 1}/{total}] ✓ Tamamlandı: {spec['action']} ({dur} sn){suffix}"
                            )
                        elif outcome == "cancelled":
                            cancelled_midway = True
                            job.logs.append(
                                f"[OTOPİLOT T{cycle_idx} · {idx + 1}/{total}] ■ Kullanıcı tarafından durduruldu: {spec['action']}"
                            )
                            break
                        else:
                            job.logs.append(
                                f"[OTOPİLOT T{cycle_idx} · {idx + 1}/{total}] ⚠ {outcome} (çıkış={rc}, {dur} sn): {spec['action']} — sonraki adımla devam ediliyor."
                            )

                if cancelled_midway:
                    break

                if cycle_idx < max_cycles:
                    with self._lock:
                        job.logs.append(
                            f"[OTOPİLOT] Tur {cycle_idx}/{max_cycles} tamamlandı. Ücretsiz kota yenilenmesi için {round(cycle_wait_sec / 3600.0, 2)} saat bekleniyor..."
                        )
                    wait_deadline = time.monotonic() + cycle_wait_sec
                    while time.monotonic() < wait_deadline:
                        with self._lock:
                            if self._cancel_requested:
                                cancelled_midway = True
                                break
                        time.sleep(min(0.2, max(0.02, wait_deadline - time.monotonic())))
                    if cancelled_midway:
                        break

            if cancelled_midway:
                with self._lock:
                    for s in job.steps:
                        if s["status"] == "pending":
                            s["status"] = "cancelled"
        finally:
            after_counts = _read_pipeline_snapshot(self.config_path)
            seq_dur = round(time.monotonic() - seq_t0, 1)
            delta: dict[str, int] | None = None
            if before_counts is not None and after_counts is not None:
                delta = {
                    "new_photos": after_counts["total_photos"] - before_counts["total_photos"],
                    "analyzed_delta": after_counts["analyzed"] - before_counts["analyzed"],
                    "planned_delta": after_counts["planned"] - before_counts["planned"],
                    "organized_delta": after_counts["organized"] - before_counts["organized"],
                    "new_albums": after_counts["owned_albums"] - before_counts["owned_albums"],
                }
            with self._lock:
                ok_cnt = sum(1 for s in job.steps if s["status"] == "completed")
                fail_cnt = sum(1 for s in job.steps if s["status"] == "failed")
                to_cnt = sum(1 for s in job.steps if s["status"] == "timed_out")
                cancel_cnt = sum(1 for s in job.steps if s["status"] == "cancelled")
                job.summary = {
                    "total_steps": total,
                    "completed_steps": ok_cnt,
                    "failed_steps": fail_cnt,
                    "timed_out_steps": to_cnt,
                    "cancelled_steps": cancel_cnt,
                    "duration_sec": seq_dur,
                    "delta": delta,
                }

                job.logs.append(
                    f"══════════ [OTOPİLOT ÖZETİ] Tamamlanan: {ok_cnt}/{total} · "
                    f"Hata: {fail_cnt} · Zaman Aşımı: {to_cnt} · İptal: {cancel_cnt} ══════════"
                )
                job.finished_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                if self._cancel_requested or cancelled_midway:
                    job.status = "cancelled"
                    job.exit_code = 130
                elif ok_cnt > 0:
                    job.status = "failed" if had_failure else "completed"
                    job.exit_code = 2 if had_failure else 0
                else:
                    job.status = "failed"
                    job.exit_code = 1
                self._last_job = job
                if self._active_job is job:
                    self._active_job = None
                    self._active_proc = None

    def _pump_output(self, job: JobRecord, proc: subprocess.Popen[str]) -> None:
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    cleaned = strip_ansi(raw_line.rstrip("\r\n"))
                    if cleaned:
                        with self._lock:
                            job.logs.append(cleaned)
        finally:
            with contextlib.suppress(OSError):
                if proc.stdout is not None:
                    proc.stdout.close()
            rc = proc.wait()
            with self._lock:
                job.exit_code = int(rc)
                job.finished_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                if self._cancel_requested:
                    job.status = "cancelled"
                elif rc == 0:
                    job.status = "completed"
                else:
                    job.status = "failed"
                self._last_job = job
                if self._active_job is job:
                    self._active_job = None
                    self._active_proc = None

    def cancel_active_job(self) -> dict[str, Any]:
        with self._lock:
            if self._active_job is None:
                return {"cancelled": False, "message": "Çalışan aktif işlem yok."}
            self._cancel_requested = True
            proc = self._active_proc
        if proc is not None:
            with contextlib.suppress(OSError):
                proc.terminate()
        return {"cancelled": True}
