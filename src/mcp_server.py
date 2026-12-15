"""Read-only local stdio MCP (JSON-RPC 2.0) server for AI agent library queries (WP-4.4)."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, TextIO

from src.db_schema import fold_turkish_search_text

READONLY_MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_photos",
        "description": "Search analyzed Google Photos locally using Turkish-aware FTS5 BM25 (read-only).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query text"},
                "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
            "required": ["query"],
        },
    },
    {
        "name": "list_albums",
        "description": "List synced Google Photos albums and eligibility status (read-only).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 50, "minimum": 1, "maximum": 500},
            },
        },
    },
    {
        "name": "get_library_stats",
        "description": "Return high-level counts of photos, analyzed items, and albums (read-only, zero PII).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class ReadOnlyMcpServer:
    """
    Strictly read-only SQLite (URI `mode=ro`) JSON-RPC 2.0 MCP server over stdio.
    All logs go exclusively to `stderr`; `stdout` emits strictly newline-delimited JSON-RPC frames.
    Exposes ZERO write or destructive tools.
    """

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path).resolve()

    def _open_readonly_conn(self) -> sqlite3.Connection:
        uri = f"{self.db_path.as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        return conn

    def _execute_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "search_photos":
            query = str(args.get("query") or "").strip()
            limit = max(1, min(int(args.get("limit") or 20), 100))
            folded = fold_turkish_search_text(query)
            tokens = [t for t in re.findall(r"[a-z0-9]+", folded) if len(t) >= 2][:8]
            if not tokens:
                return {"results": [], "count": 0}
            fts_expr = " AND ".join(f'"{t}"*' for t in tokens)
            conn = self._open_readonly_conn()
            try:
                rows = conn.execute(
                    """
                    SELECT va.media_key, va.theme, va.primary_domain, va.visual_summary,
                           p.geo_city, p.taken_at_ms
                    FROM vision_fts
                    JOIN vision_analyses va ON va.rowid = vision_fts.rowid
                    LEFT JOIN photos p ON p.media_key = va.media_key
                    WHERE vision_fts MATCH ?
                    ORDER BY bm25(vision_fts) ASC
                    LIMIT ?
                    """,
                    (fts_expr, limit),
                ).fetchall()
                results = [
                    {
                        "media_key": str(r["media_key"]),
                        "theme": str(r["theme"] or ""),
                        "primary_domain": str(r["primary_domain"] or "other"),
                        "visual_summary": str(r["visual_summary"] or ""),
                        "geo_city": str(r["geo_city"] or ""),
                        "taken_at_ms": r["taken_at_ms"],
                    }
                    for r in rows
                ]
                return {"results": results, "count": len(results)}
            finally:
                conn.close()

        if name == "list_albums":
            limit = max(1, min(int(args.get("limit") or 50), 500))
            conn = self._open_readonly_conn()
            try:
                rows = conn.execute(
                    """
                    SELECT album_media_key, title, item_count, is_shared, is_thematic_eligible
                    FROM albums
                    ORDER BY item_count DESC, title ASC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                albums = [
                    {
                        "album_media_key": str(r["album_media_key"]),
                        "title": str(r["title"]),
                        "item_count": int(r["item_count"] or 0),
                        "is_shared": bool(r["is_shared"]),
                        "is_thematic_eligible": bool(r["is_thematic_eligible"]),
                    }
                    for r in rows
                ]
                return {"albums": albums, "count": len(albums)}
            finally:
                conn.close()

        if name == "get_library_stats":
            conn = self._open_readonly_conn()
            try:
                total_photos = int(conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0] or 0)
                analyzed = int(conn.execute("SELECT COUNT(*) FROM vision_analyses").fetchone()[0] or 0)
                albums = int(conn.execute("SELECT COUNT(*) FROM albums").fetchone()[0] or 0)
                return {
                    "total_photos": total_photos,
                    "analyzed_photos": analyzed,
                    "total_albums": albums,
                }
            finally:
                conn.close()

        raise KeyError(f"Unknown or disallowed MCP tool: '{name}'")

    def handle_request(self, req: Any) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
        if not isinstance(req, dict):
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: JSON-RPC message must be an object."},
            }
        req_id = req.get("id")
        method = str(req.get("method") or "")
        raw_params = req.get("params")
        if raw_params is not None and not isinstance(raw_params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: expected JSON object."},
            }
        params: dict[str, Any] = raw_params or {}

        if method == "notifications/initialized":
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "gphotos-ai-organizer-readonly", "version": "1.0.0"},
                },
            }

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": READONLY_MCP_TOOLS}}

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            raw_args = params.get("arguments")
            if raw_args is not None and not isinstance(raw_args, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: tool arguments must be a JSON object."},
                }
            tool_args: dict[str, Any] = raw_args or {}
            try:
                res = self._execute_tool(tool_name, tool_args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(
        self,
        *,
        in_stream: TextIO | None = None,
        out_stream: TextIO | None = None,
        err_stream: TextIO | None = None,
    ) -> None:
        """Serve JSON-RPC lines from stdin to stdout, writing diagnostics strictly to stderr."""
        inp = in_stream or sys.stdin
        out = out_stream or sys.stdout
        err = err_stream or sys.stderr
        print("gphotos-ai-organizer read-only MCP server listening on stdio", file=err, flush=True)
        for raw_line in inp:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as exc:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                out.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
                out.flush()
                continue
            resp = self.handle_request(req)
            if resp is not None:
                out.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out.flush()
