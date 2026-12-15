"""Crash-safe atomic file writers and cross-platform OS kernel pipeline lock."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_WINDOWS_RETRY_DELAYS = (0.025, 0.050, 0.100)
_LOCK_METADATA_OFFSET = 16


def atomic_write_bytes(path: Path | str, data: bytes) -> Path:
    """Atomically write bytes via same-directory temp file, fsync, and retry-guarded os.replace."""
    return atomic_write_chunks(path, (data,))


def atomic_write_chunks(path: Path | str, chunks: Iterable[bytes]) -> Path:
    """Publish a byte stream only after the final chunk is successfully synced."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.parent / f".{target.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(tmp_path, "wb") as fh:
            for chunk in chunks:
                fh.write(chunk)
            fh.flush()
            os.fsync(fh.fileno())

        last_exc: PermissionError | None = None
        for attempt in range(len(_WINDOWS_RETRY_DELAYS) + 1):
            try:
                os.replace(tmp_path, target)
                last_exc = None
                break
            except PermissionError as exc:
                last_exc = exc
                if attempt < len(_WINDOWS_RETRY_DELAYS):
                    time.sleep(_WINDOWS_RETRY_DELAYS[attempt])
        if last_exc is not None:
            raise last_exc
    except BaseException:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise
    return target


def atomic_write_text(path: Path | str, content: str, *, encoding: str = "utf-8") -> Path:
    """Atomically write UTF-8 text using fsync + retry-guarded os.replace."""
    return atomic_write_bytes(path, content.encode(encoding))


class PipelineLockedError(RuntimeError):
    """Raised when another process already holds the cross-process pipeline write lock."""

    def __init__(
        self,
        message: str,
        *,
        holder_pid: int | None = None,
        holder_phase: str | None = None,
    ) -> None:
        super().__init__(message)
        self.holder_pid = holder_pid
        self.holder_phase = holder_phase


def _read_lock_metadata(lock_path: Path) -> dict[str, Any]:
    if not lock_path.exists():
        return {}
    try:
        with open(lock_path, "rb") as fh:
            fh.seek(_LOCK_METADATA_OFFSET)
            raw = fh.read(1024).rstrip(b"\x00 ").decode("utf-8", errors="ignore").strip()
        if not raw:
            return {}
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _try_lock_fd(fd: int) -> bool:
    if sys.platform == "win32":
        import msvcrt

        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    else:
        import fcntl

        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def _unlock_fd(fd: int) -> None:
    if sys.platform == "win32":
        import msvcrt

        with contextlib.suppress(OSError):
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        with contextlib.suppress(OSError):
            fcntl.flock(fd, fcntl.LOCK_UN)


class PipelineLock:
    """Cross-platform OS kernel lock (`.pipeline.lock`) that auto-releases on crash."""

    def __init__(self, lock_path: Path | str, *, phase: str = "pipeline") -> None:
        self.lock_path = Path(lock_path)
        self.phase = phase
        self._fd: int | None = None

    def acquire(self) -> PipelineLock:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        fd = os.open(str(self.lock_path), flags, 0o600)
        try:
            # Ensure lock byte 0 exists before Windows mandatory byte-range lock
            st_size = os.fstat(fd).st_size
            if st_size < _LOCK_METADATA_OFFSET:
                os.lseek(fd, 0, os.SEEK_SET)
                os.write(fd, b" " * _LOCK_METADATA_OFFSET)

            if not _try_lock_fd(fd):
                meta = _read_lock_metadata(self.lock_path)
                pid = meta.get("pid")
                phase = meta.get("phase")
                holder_desc = f"faz='{phase or '?'}', PID={pid or '?'}"
                raise PipelineLockedError(
                    f"Başka bir işlem şu anda pipeline kilidini tutuyor ({holder_desc}).",
                    holder_pid=int(pid) if isinstance(pid, int) else None,
                    holder_phase=str(phase) if phase else None,
                )

            meta_bytes = json.dumps(
                {
                    "pid": os.getpid(),
                    "phase": self.phase,
                    "acquired_at": datetime.now(UTC).isoformat(),
                },
                ensure_ascii=False,
            ).encode("utf-8")
            os.lseek(fd, _LOCK_METADATA_OFFSET, os.SEEK_SET)
            os.write(fd, meta_bytes)
            with contextlib.suppress(OSError):
                os.ftruncate(fd, _LOCK_METADATA_OFFSET + len(meta_bytes))
            self._fd = fd
            return self
        except BaseException:
            with contextlib.suppress(OSError):
                os.close(fd)
            raise

    def release(self) -> None:
        if self._fd is None:
            return
        fd = self._fd
        self._fd = None
        try:
            _unlock_fd(fd)
        finally:
            with contextlib.suppress(OSError):
                os.close(fd)

    def __enter__(self) -> PipelineLock:
        return self.acquire()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


def inspect_pipeline_lock(lock_path: Path | str) -> dict[str, Any]:
    """Non-destructively probe whether `.pipeline.lock` is currently held by a live process."""
    p = Path(lock_path)
    if not p.exists():
        return {"locked": False, "holder_pid": None, "holder_phase": None}
    try:
        with PipelineLock(p, phase="doctor_probe"):
            return {"locked": False, "holder_pid": None, "holder_phase": None}
    except PipelineLockedError as exc:
        return {
            "locked": True,
            "holder_pid": exc.holder_pid,
            "holder_phase": exc.holder_phase,
        }
