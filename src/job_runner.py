"""Thread-safe, allowlisted subprocess job runner for the local Preview Control Center."""

from __future__ import annotations

import contextlib
import os
import re
import subprocess
import sys
import threading
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_ALLOWED_ALGORITHMS = frozenset({"agglomerative", "hdbscan", "finch"})
_ALLOWED_EMBED_PROVIDERS = frozenset({"gemini", "ollama", "local_tfidf"})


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
        limit = max(1, min(10000, int(opts.get("limit", 200))))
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
        if not bool(opts.get("confirmed")):
            raise ValueError("Google Fotoğraflar'a yazma işlemi için onay kutusu işaretlenmelidir.")
        args = ["execute", "--execute"]
        if opts.get("limit_actions"):
            args.extend(["--limit-actions", str(max(1, min(20000, int(opts["limit_actions"]))))])
        return args + cfg_arg

    if act == "init-login":
        return ["init-login", *cfg_arg]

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
    """State and buffered output of a single background CLI execution."""

    job_id: str
    action: str
    args: list[str]
    status: str = "running"  # running | completed | failed | cancelled
    started_at: str = ""
    finished_at: str | None = None
    exit_code: int | None = None
    logs: deque[str] = field(default_factory=lambda: deque(maxlen=400))

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "action": self.action,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "exit_code": self.exit_code,
            "logs": list(self.logs),
        }


class JobBusyError(RuntimeError):
    """Raised when attempting to launch a new job while another job is still running."""


class BackgroundJobManager:
    """Manages one active CLI subprocess at a time with live log capture."""

    def __init__(self, *, workdir: Path, config_path: Path = Path("config.yaml")) -> None:
        self.workdir = Path(workdir)
        self.config_path = Path(config_path)
        self._lock = threading.Lock()
        self._active_job: JobRecord | None = None
        self._active_proc: subprocess.Popen[str] | None = None
        self._last_job: JobRecord | None = None
        self._cancel_requested = False

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active_job": self._active_job.to_dict() if self._active_job else None,
                "last_job": self._last_job.to_dict() if self._last_job else None,
            }

    def start_job(self, action: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
        cli_args = build_allowlisted_cli_args(
            action,
            options,
            config_path=self.config_path,
        )
        cmd = [sys.executable, "-X", "utf8", "-u", "main.py", *cli_args]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONLEGACYWINDOWSSTDIO"] = "0"
        env["NO_COLOR"] = "1"
        env["TERM"] = "dumb"

        with self._lock:
            if self._active_job is not None and self._active_job.status == "running":
                raise JobBusyError(
                    f"Şu anda zaten '{self._active_job.action}' işlemi çalışıyor."
                )
            job = JobRecord(
                job_id=f"job_{uuid.uuid4().hex[:8]}",
                action=action.strip().lower(),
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

    def _pump_output(self, job: JobRecord, proc: subprocess.Popen[str]) -> None:
        try:
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    cleaned = strip_ansi(raw_line.rstrip("\r\n"))
                    if cleaned:
                        with self._lock:
                            job.logs.append(cleaned)
        finally:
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
            if self._active_proc is None or self._active_job is None:
                return {"cancelled": False, "message": "Çalışan aktif işlem yok."}
            self._cancel_requested = True
            proc = self._active_proc
        with contextlib.suppress(OSError):
            proc.terminate()
        return {"cancelled": True}
