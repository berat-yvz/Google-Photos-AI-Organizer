"""Central stdlib-only structured JSONL logging, PII redaction, and rotating gzip logs."""

from __future__ import annotations

import contextlib
import gzip
import json
import logging
import os
import re
import shutil
import time
from collections.abc import Iterator
from contextvars import ContextVar
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

RUN_ID_VAR: ContextVar[str] = ContextVar("gphotos_run_id", default="")
PHASE_VAR: ContextVar[str] = ContextVar("gphotos_phase", default="")

_OTEL_SEVERITY = {
    logging.DEBUG: 5,
    logging.INFO: 9,
    logging.WARNING: 13,
    logging.ERROR: 17,
    logging.CRITICAL: 21,
}

_API_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[A-Za-z0-9\-_]{16,})\b")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9\-_]{8,}\.[A-Za-z0-9\-_]{8,}\.[A-Za-z0-9\-_]{8,}\b")
_RPC_SECRET_RE = re.compile(r"(?i)\b(at|auth_key|authkey|snlm0e|fdrfje|key)=([^&\s\"';,]+)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_WIN_HOME_RE = re.compile(r"(?i)[A-Z]:\\Users\\[^\\/\s\"']+")
_POSIX_HOME_RE = re.compile(r"(?:/Users/|/home/)[^/\s\"']+")
_MAX_LOG_MSG_CHARS = 4096


@contextlib.contextmanager
def bind_run_context(*, run_id: str = "", phase: str = "") -> Iterator[None]:
    """Bind correlation metadata (`run_id`, `phase`) to contextvars for structured logs."""
    tok_run = RUN_ID_VAR.set(run_id) if run_id else None
    tok_phase = PHASE_VAR.set(phase) if phase else None
    try:
        yield
    finally:
        if tok_phase is not None:
            PHASE_VAR.reset(tok_phase)
        if tok_run is not None:
            RUN_ID_VAR.reset(tok_run)


def redact_sensitive_text(text: str) -> str:
    """Deterministically mask API keys, tokens, emails, RPC secrets, and local home paths."""
    if not text:
        return ""
    out = str(text)
    home_str = str(Path.home())
    if home_str and len(home_str) > 3:
        out = out.replace(home_str, "<HOME>")
        out = out.replace(home_str.replace("\\", "/"), "<HOME>")
    out = _WIN_HOME_RE.sub("<HOME>", out)
    out = _POSIX_HOME_RE.sub("<HOME>", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", out)
    out = _JWT_RE.sub("[REDACTED_TOKEN]", out)
    out = _RPC_SECRET_RE.sub(
        lambda m: m.group(0) if m.group(2).startswith("[REDACTED") else f"{m.group(1)}=[REDACTED]",
        out,
    )
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    return out


class PrivacyRedactionFilter(logging.Filter):
    """Logging filter that redacts PII, emails, tokens, and local user paths from every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        cleaned = redact_sensitive_text(rendered)
        if len(cleaned) > _MAX_LOG_MSG_CHARS:
            cleaned = cleaned[:_MAX_LOG_MSG_CHARS] + "...[truncated]"
        record.msg = cleaned
        record.args = ()
        if record.exc_text:
            record.exc_text = redact_sensitive_text(record.exc_text)
        return True


class JsonlFormatter(logging.Formatter):
    """OpenTelemetry-aligned single-line JSONL formatter immune to CRLF log injection."""

    def format(self, record: logging.LogRecord) -> str:
        msg = redact_sensitive_text(record.getMessage())
        msg = msg.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
        if len(msg) > _MAX_LOG_MSG_CHARS:
            msg = msg[:_MAX_LOG_MSG_CHARS] + "...[truncated]"

        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "severity_number": _OTEL_SEVERITY.get(record.levelno, 9),
            "logger": record.name,
            "run_id": getattr(record, "run_id", "") or RUN_ID_VAR.get(),
            "phase": getattr(record, "phase", "") or PHASE_VAR.get(),
            "msg": msg,
        }
        if record.exc_info:
            payload["exc"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class _SafeGzipRotatingFileHandler(RotatingFileHandler):
    """RotatingFileHandler with gzip archival and fail-safe emit (never crashes pipeline)."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            super().emit(record)
        except OSError:
            # OWASP Logging guideline: log I/O failure must not abort main workflow/checkpoint
            return


def _gzip_namer(default_name: str) -> str:
    return f"{default_name}.gz"


def _gzip_rotator(source: str, dest: str) -> None:
    try:
        with open(source, "rb") as src_f, gzip.open(dest, "wb") as dst_f:
            shutil.copyfileobj(src_f, dst_f)
        with contextlib.suppress(OSError):
            os.remove(source)
    except OSError:
        return


def create_rotating_jsonl_handler(
    log_path: Path,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 5,
    level: int = logging.INFO,
) -> RotatingFileHandler:
    """Create a PrivacyRedactionFilter-guarded rotating JSONL+gzip file handler."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = _SafeGzipRotatingFileHandler(
        log_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.namer = _gzip_namer
    handler.rotator = _gzip_rotator
    handler.setLevel(level)
    handler.addFilter(PrivacyRedactionFilter())
    handler.setFormatter(JsonlFormatter())
    return handler


def prune_old_logs(
    logs_dir: Path,
    *,
    retention_days: int = 30,
    execute: bool = False,
) -> tuple[int, int, int]:
    """Identify and optionally delete log files older than `retention_days` inside `logs_dir`.

    Returns `(candidate_count, candidate_bytes, deleted_count)`.
    """
    if not logs_dir.exists():
        return 0, 0, 0
    cutoff = time.time() - max(1, int(retention_days)) * 86400.0
    allowed_suffixes = {".log", ".jsonl", ".gz"}
    candidates: list[tuple[Path, int]] = []
    for p in logs_dir.iterdir():
        if not p.is_file() or p.suffix.lower() not in allowed_suffixes:
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_mtime < cutoff:
            candidates.append((p, st.st_size))

    deleted = 0
    if execute:
        for p, _ in candidates:
            try:
                p.unlink()
                deleted += 1
            except OSError:
                pass
    return len(candidates), sum(sz for _, sz in candidates), deleted
