"""Phase 3b: Self-contained interactive HTML visual gallery & local edit server."""

from __future__ import annotations

import contextlib
import json
import mimetypes
import os
import webbrowser
from datetime import UTC, datetime
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from src.config import AppConfig
from src.database import Database
from src.job_runner import BackgroundJobManager, JobBusyError
from src.models import PlanDocument
from src.safety import SafetyViolationError, validate_thematic_album_title

_WRITABLE_ACTION_TYPES = frozenset({"add_to_existing", "create_and_add", "noise_album"})
_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_NOISE_TITLES_LOWER = frozenset(
    {
        "ekran görüntüleri",
        "belgeler ve fişler",
        "tahta ve slayt notları",
        "bulanık ve hatalı çekimler",
        "ürün ve alışveriş referansları",
        "indirilen görseller ve afişler",
        "screenshots",
        "documents and receipts",
        "slides and whiteboards",
        "blurry and accidental shots",
        "product and shopping references",
        "downloaded images and graphics",
    }
)


def _load_template_bundle() -> tuple[str, str, str]:
    """Load preview HTML, CSS, and JS assets from src/templates."""
    html_tpl = (_TEMPLATES_DIR / "preview.html").read_text(encoding="utf-8")
    css_text = (_TEMPLATES_DIR / "preview.css").read_text(encoding="utf-8")
    js_text = (_TEMPLATES_DIR / "preview.js").read_text(encoding="utf-8")
    return html_tpl, css_text, js_text


def _to_preview_img_src(thumb_path: str | None, html_dir: Path) -> str:
    """Resolve a local thumbnail path to a browser-friendly relative path or file URI."""
    if not thumb_path:
        return ""
    p = Path(thumb_path)
    if not p.exists() or not p.is_file():
        return ""
    try:
        rel = os.path.relpath(p.resolve(), html_dir.resolve())
        return rel.replace("\\", "/")
    except ValueError:
        return p.resolve().as_uri()


def _safe_json_for_script(payload: Any) -> str:
    """Serialize JSON safely for inline <script> blocks (blocks tag breakout)."""
    raw = json.dumps(payload, ensure_ascii=False)
    return (
        raw.replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def generate_plan_preview_html(
    doc: PlanDocument,
    db: Database,
    output_path: Path,
    *,
    language: str = "tr",
    serve_mode: bool = False,
) -> Path:
    """Generate a single-file offline HTML gallery for inspecting, editing, and filtering plan.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    meta_map = db.get_photo_preview_metadata([a.media_key for a in doc.actions])
    html_dir = output_path.parent
    eff_lang = "en" if (language or "tr").strip().lower() == "en" else "tr"

    items_payload: list[dict[str, Any]] = []
    for idx, act in enumerate(doc.actions):
        meta = meta_map.get(act.media_key, {})
        orig_writable = act.action_type in _WRITABLE_ACTION_TYPES
        items_payload.append(
            {
                "idx": idx,
                "media_key": act.media_key,
                "dedup_key": act.dedup_key,
                "action_type": act.action_type,
                "target_album_title": act.target_album_title,
                "target_album_key": act.target_album_key,
                "similarity_score": act.similarity_score,
                "reason": act.reason,
                "orig_writable": orig_writable,
                "included": orig_writable,
                "img_src": _to_preview_img_src(meta.get("thumb_path"), html_dir),
                "file_name": meta.get("file_name") or "",
                "location_name": meta.get("location_name") or "",
                "is_video": bool(meta.get("is_video")),
                "url": meta.get("url") or f"https://photos.google.com/photo/{act.media_key}",
                "visual_summary": meta.get("visual_summary") or "",
                "theme": meta.get("theme") or "",
                "confidence": meta.get("confidence"),
                "archetype": act.archetype or "",
            }
        )

    plan_meta_payload = {
        "plan_run_id": doc.plan_run_id,
        "generated_at": doc.generated_at,
        "total_photos": doc.total_photos,
    }
    unassigned_payload = [u.model_dump() for u in doc.unassigned_review]

    albums_by_title_lower: dict[str, dict[str, Any]] = {}
    for alb in db.get_owned_albums_catalog(
        include_shared=False,
        only_eligible=True,
        exclude_noise_albums=True,
    ):
        t = str(alb["title"]).strip()
        if t:
            albums_by_title_lower[t.lower()] = {
                "title": t,
                "album_media_key": str(alb["album_media_key"]),
                "kind": "existing",
            }
    for act in doc.actions:
        t = (act.target_album_title or "").strip()
        if not t:
            continue
        if t.lower() not in albums_by_title_lower:
            albums_by_title_lower[t.lower()] = {
                "title": t,
                "album_media_key": act.target_album_key,
                "kind": (
                    "existing"
                    if act.target_album_key
                    else ("noise" if act.action_type == "noise_album" else "new")
                ),
            }
    available_albums_payload = sorted(
        albums_by_title_lower.values(),
        key=lambda a: (0 if a["kind"] == "existing" else (1 if a["kind"] == "new" else 2), a["title"].lower()),
    )

    page_title = (
        f"Google Photos AI Organizer — Plan Preview ({escape(doc.plan_run_id)})"
        if eff_lang == "en"
        else f"Google Photos AI Organizer — Plan Önizleme ({escape(doc.plan_run_id)})"
    )
    html_tpl, css_text, js_text = _load_template_bundle()
    html_doc = (
        html_tpl.replace("__HTML_LANG__", eff_lang)
        .replace("__PAGE_TITLE__", page_title)
        .replace("__INLINE_CSS__", css_text)
        .replace("__UI_LANG__", _safe_json_for_script(eff_lang))
        .replace("__SERVE_MODE__", "true" if serve_mode else "false")
        .replace("__PLAN_META_JSON__", _safe_json_for_script(plan_meta_payload))
        .replace("__UNASSIGNED_REVIEW_JSON__", _safe_json_for_script(unassigned_payload))
        .replace("__AVAILABLE_ALBUMS_JSON__", _safe_json_for_script(available_albums_payload))
        .replace("__ITEMS_JSON__", _safe_json_for_script(items_payload))
        .replace("__INLINE_JS__", js_text)
    )
    output_path.write_text(html_doc, encoding="utf-8")
    return output_path


def build_preview_from_plan_file(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    output_path: Path | None = None,
    serve_mode: bool = False,
) -> Path:
    """Load an existing plan.json and generate its interactive HTML preview."""
    config.ensure_directories()
    src_plan = plan_path or config.resolve_path(config.paths.plan_path)
    if not src_plan.exists():
        if not serve_mode:
            raise FileNotFoundError(
                f"Plan dosyası bulunamadı: {src_plan}. Lütfen önce 'plan' komutunu çalıştırın."
            )
        doc = PlanDocument(
            plan_run_id="plan_empty",
            generated_at=datetime.now(UTC).isoformat(),
            total_photos=0,
            actions=[],
        )
    else:
        doc = PlanDocument.model_validate_json(src_plan.read_text(encoding="utf-8"))
    target_html = output_path or (
        src_plan.with_suffix(".html")
        if plan_path is not None
        else config.resolve_path(config.paths.plan_preview_path)
    )
    with Database(config.resolve_path(config.paths.db_path)) as db:
        return generate_plan_preview_html(
            doc,
            db,
            target_html,
            language=config.vision.language,
            serve_mode=serve_mode,
        )


def save_edited_plan_payload(
    payload_bytes: bytes,
    *,
    config: AppConfig,
    plan_path: Path,
) -> dict[str, Any]:
    """Validate an edited PlanDocument JSON payload against safety rules and persist to disk & SQLite."""
    doc = PlanDocument.model_validate_json(payload_bytes)
    db_path = config.resolve_path(config.paths.db_path)

    prev_actions_by_key: dict[str, tuple[str, str | None, str]] = {}
    if plan_path.exists():
        try:
            prev_doc = PlanDocument.model_validate_json(plan_path.read_text(encoding="utf-8"))
            for pa in prev_doc.actions:
                prev_actions_by_key[pa.media_key] = (
                    pa.action_type,
                    pa.target_album_key,
                    (pa.target_album_title or "").strip(),
                )
        except Exception:
            prev_actions_by_key = {}

    with Database(db_path) as db:
        feedback_entries: list[tuple[str, str, str | None, str]] = []
        for act in doc.actions:
            old = prev_actions_by_key.get(act.media_key)
            if act.action_type not in _WRITABLE_ACTION_TYPES:
                if (
                    old is not None
                    and old[0] in _WRITABLE_ACTION_TYPES
                    and act.action_type == "skip"
                    and ("önizlemede çıkarıldı" in (act.reason or "").lower() or "excluded in preview" in (act.reason or "").lower())
                ):
                    feedback_entries.append((act.media_key, "exclude", None, ""))
                    if old[2]:
                        feedback_entries.append((act.media_key, "reject_album", old[1], old[2]))
                continue
            title = (act.target_album_title or "").strip()
            if not title:
                raise SafetyViolationError("Yazılacak öğede hedef albüm başlığı boş olamaz.")
            if act.action_type == "create_and_add":
                ok_title, title_reason = validate_thematic_album_title(title)
                if not ok_title:
                    raise SafetyViolationError(
                        title_reason or f"Geçersiz tematik albüm başlığı: '{title}'."
                    )
            elif act.action_type == "add_to_existing":
                row = db.conn.execute(
                    """
                    SELECT album_media_key, title, is_shared, is_thematic_eligible
                    FROM albums
                    WHERE album_media_key = ? OR LOWER(title) = LOWER(?)
                    LIMIT 1
                    """,
                    (act.target_album_key or "", title),
                ).fetchone()
                if row is not None:
                    if row["is_shared"] and not config.albums.allow_shared_album_writes:
                        raise SafetyViolationError(
                            f"Paylaşılan albüme yazma kapalı: '{row['title']}'."
                        )
                    if not row["is_thematic_eligible"] and title.lower() not in _NOISE_TITLES_LOWER:
                        raise SafetyViolationError(
                            f"Dondurulmuş / hariç tutulan mevcut albüme yazma engellendi: '{row['title']}'."
                        )
            if old is not None and (old[2].lower() != title.lower() or old[0] not in _WRITABLE_ACTION_TYPES):
                feedback_entries.append((act.media_key, "prefer_album", act.target_album_key, title))
                if old[0] in _WRITABLE_ACTION_TYPES and old[2]:
                    feedback_entries.append((act.media_key, "reject_album", old[1], old[2]))

        plan_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = plan_path.with_suffix(".json.tmp")
        tmp_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
        tmp_path.replace(plan_path)
        db.replace_plan_actions(doc.plan_run_id, doc.actions)
        if feedback_entries:
            db.record_user_feedback_batch(feedback_entries)

    return {
        "ok": True,
        "plan_run_id": doc.plan_run_id,
        "total_photos": doc.total_photos,
    }


def create_preview_http_server(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    output_path: Path | None = None,
    port: int = 8765,
    config_path: Path | None = None,
) -> tuple[ThreadingHTTPServer, Path, Path]:
    """Create a loopback HTTP server that serves the preview UI, thumbnails, and control APIs."""
    src_plan = (plan_path or config.resolve_path(config.paths.plan_path)).resolve()
    html_path = build_preview_from_plan_file(
        config,
        plan_path=src_plan,
        output_path=output_path,
        serve_mode=True,
    ).resolve()
    asset_root = html_path.parent.resolve()
    job_manager = BackgroundJobManager(
        workdir=Path.cwd(),
        config_path=config_path or Path("config.yaml"),
    )

    class PreviewRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/status":
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        stats = db.get_pipeline_stats()
                    self._send_json(HTTPStatus.OK, {"ok": True, "stats": stats})
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
                return
            if parsed.path == "/api/jobs":
                self._send_json(HTTPStatus.OK, {"ok": True, **job_manager.get_snapshot()})
                return
            rel_path = unquote(parsed.path or "/").lstrip("/")
            if not rel_path or rel_path == "index.html":
                # Re-render on refresh so saved edits reflect immediately
                with contextlib.suppress(Exception):
                    build_preview_from_plan_file(
                        config,
                        plan_path=src_plan,
                        output_path=html_path,
                        serve_mode=True,
                    )
                body = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            candidate = (asset_root / rel_path).resolve()
            if not candidate.is_relative_to(asset_root) or not candidate.exists() or not candidate.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return

            ctype, _ = mimetypes.guess_type(str(candidate))
            body = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_body(self, *, allow_empty: bool = False) -> bytes | None:
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Geçersiz Content-Length."})
                return None
            if content_length == 0 and allow_empty:
                return b""
            if content_length <= 0 or content_length > 64 * 1024 * 1024:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "İstek boyutu geçersiz."})
                return None
            return self.rfile.read(content_length)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/jobs/run":
                payload_bytes = self._read_body()
                if payload_bytes is None:
                    return
                try:
                    body = json.loads(payload_bytes.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ValueError("JSON gövdesi bir nesne olmalıdır.")
                    action = str(body.get("action") or "")
                    options = body.get("options")
                    if options is not None and not isinstance(options, dict):
                        raise ValueError("options bir nesne olmalıdır.")
                    job = job_manager.start_job(action, options)
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                    return
                except JobBusyError as exc:
                    self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": str(exc)})
                    return
                self._send_json(HTTPStatus.ACCEPTED, {"ok": True, "job": job})
                return

            if parsed.path == "/api/jobs/cancel":
                if self._read_body(allow_empty=True) is None:
                    return
                result = job_manager.cancel_active_job()
                self._send_json(HTTPStatus.OK, {"ok": True, **result})
                return

            if parsed.path != "/api/save-plan":
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Bilinmeyen endpoint."})
                return
            payload_bytes = self._read_body()
            if payload_bytes is None:
                return
            try:
                result = save_edited_plan_payload(
                    payload_bytes,
                    config=config,
                    plan_path=src_plan,
                )
            except (SafetyViolationError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return
            except Exception as exc:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": str(exc)},
                )
                return

            self._send_json(HTTPStatus.OK, result)

    server = ThreadingHTTPServer(("127.0.0.1", int(port)), PreviewRequestHandler)
    return server, src_plan, html_path


def serve_plan_preview(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    output_path: Path | None = None,
    port: int = 8765,
    open_browser: bool = True,
    config_path: Path | None = None,
) -> None:
    """Serve the interactive preview over localhost so edits save directly to plan.json & SQLite."""
    from rich.console import Console

    console = Console()
    server, src_plan, _ = create_preview_http_server(
        config,
        plan_path=plan_path,
        output_path=output_path,
        port=port,
        config_path=config_path,
    )
    bound_port = int(server.server_address[1])
    url = f"http://127.0.0.1:{bound_port}/"
    console.print(f"[bold green]Önizleme sunucusu çalışıyor:[/bold green] {url}")
    console.print(f"[dim]Hedef plan: {src_plan} · Durdurmak için Ctrl+C[/dim]")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        console.print("\n[yellow]Önizleme sunucusu kapatıldı.[/yellow]")
    finally:
        server.server_close()
