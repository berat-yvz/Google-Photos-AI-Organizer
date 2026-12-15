"""Centralized CLI UI console (NO_COLOR/FORCE_COLOR, stderr routing, pure stdout JSON & cursor restore, WP-4.5)."""

from __future__ import annotations

import atexit
import json
import os
import sys
from typing import Any

from rich.console import Console


def _restore_cursor_on_exit() -> None:
    try:
        if sys.stderr.isatty():
            sys.stderr.write("\x1b[?25h")
            sys.stderr.flush()
    except Exception:
        pass


atexit.register(_restore_cursor_on_exit)


def create_cli_console(*, stderr: bool = True) -> Console:
    """Create a Rich Console respecting NO_COLOR and FORCE_COLOR standards."""
    no_color = bool((os.environ.get("NO_COLOR") or "").strip())
    force_color = bool((os.environ.get("FORCE_COLOR") or "").strip())
    return Console(
        stderr=stderr,
        no_color=no_color,
        force_terminal=True if (force_color and not no_color) else None,
    )


def emit_json_stdout(payload: Any) -> None:
    """Emit strictly valid, ANSI-free UTF-8 JSON to stdout for piping (`--json`)."""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n")
    sys.stdout.flush()
