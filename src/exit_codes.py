"""Semantic <sysexits.h> CLI exit codes for deterministic scripting and automation (WP-4.5)."""

from __future__ import annotations

from src.safety import SafetyViolationError
from src.vision_analyzer import DailyQuotaExhaustedError, MissingApiKeyError

EX_OK = 0
EX_PARTIAL = 10
EX_USAGE = 64
EX_DATAERR = 65
EX_NOINPUT = 66
EX_UNAVAILABLE = 69
EX_TEMPFAIL_QUOTA = 75
EX_NOPERM_SAFETY = 77
EX_CONFIG_APIKEY = 78
EX_SIGINT = 130


def map_exception_to_exit_code(exc: BaseException) -> int:
    """Map domain exceptions to semantic <sysexits.h> exit codes."""
    if isinstance(exc, KeyboardInterrupt):
        return EX_SIGINT
    if isinstance(exc, MissingApiKeyError):
        return EX_CONFIG_APIKEY
    if isinstance(exc, SafetyViolationError):
        return EX_NOPERM_SAFETY
    if isinstance(exc, DailyQuotaExhaustedError):
        return EX_TEMPFAIL_QUOTA
    if isinstance(exc, FileNotFoundError):
        return EX_NOINPUT
    if isinstance(exc, ValueError):
        return EX_DATAERR
    return 1
