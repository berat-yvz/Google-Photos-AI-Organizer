"""Phase 3b: Self-contained interactive HTML visual gallery & local edit server."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import threading
import time
import webbrowser
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np
from PIL import Image

from src.album_rebalancer import (
    analyze_similar_albums_and_reassignments,
    apply_rebalance_plan_updates,
)
from src.atomic_io import atomic_write_chunks, atomic_write_text
from src.auth_and_scraper import get_google_account_status, reset_google_browser_profile
from src.config import AppConfig
from src.database import Database
from src.embeddings import apply_abtt
from src.job_runner import BackgroundJobManager, JobBusyError
from src.maintenance import compute_library_health_score
from src.models import PlanDocument
from src.safety import SafetyViolationError, validate_thematic_album_title


def build_heatmap_svg(heatmap_days: list[dict[str, Any]]) -> str:
    """Build a zero-dependency 53x7 inline SVG activity calendar heatmap (WP-3.2)."""
    cell = 10
    gap = 2
    step = cell + gap
    cols = 53
    rows = 7
    width = cols * step + 4
    height = rows * step + 4
    max_cnt = max((int(d.get("count") or 0) for d in heatmap_days), default=0)
    palette = ("#1e293b", "#155e75", "#0891b2", "#06b6d4", "#22d3ee")

    rects: list[str] = []
    for idx, entry in enumerate(heatmap_days[: cols * rows]):
        cnt = int(entry.get("count") or 0)
        date_str = escape(str(entry.get("date") or ""))
        col = idx // rows
        row = idx % rows
        x = 2 + col * step
        y = 2 + row * step
        if cnt <= 0 or max_cnt <= 0:
            fill = palette[0]
        else:
            lvl = min(4, max(1, int(round((cnt / max_cnt) * 4))))
            fill = palette[lvl]
        rects.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}">'
            f"<title>{date_str}: {cnt}</title></rect>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="Activity Heatmap">'
        f"{''.join(rects)}</svg>"
    )

_WRITABLE_ACTION_TYPES = frozenset({"add_to_existing", "create_and_add", "noise_album"})
_ALLOWED_STATIC_IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
_EXECUTE_NONCE_TTL_SECONDS = 120.0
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


def _embedded_preview(path: str | None, size: int, *, quality: int = 72) -> str:
    if not path:
        return ""
    try:
        with Image.open(path) as image:
            image.thumbnail((size, size))
            buf = io.BytesIO()
            image.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except (OSError, ValueError, Image.DecompressionBombError):
        return ""


def compute_plan_silhouette_scores(
    doc: PlanDocument,
    db: Database,
    *,
    suggestions: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, tuple[float, str]]:
    """Compute ABTT cosine silhouette scores for comparable album placements (read-only, zero auto-move).

    Returns ``{media_key: (silhouette_score, nearest_alternative_album)}`` for items belonging to
    planned memory albums (``add_to_existing`` / ``create_and_add``) that have >= 2 comparable items
    across >= 2 albums. Items with ``silhouette_score < 0`` are flagged for Priority Review.
    """
    candidates = [
        act
        for act in doc.actions
        if act.action_type in ("add_to_existing", "create_and_add")
        and (act.target_album_title or "").strip()
    ]
    if len(candidates) < 4:
        return {}

    mkeys = [act.media_key for act in candidates]
    emb_map: dict[str, np.ndarray] = {}
    for start in range(0, len(mkeys), 500):
        chunk = mkeys[start : start + 500]
        ph = ",".join("?" for _ in chunk)
        rows = db.conn.execute(
            f"SELECT media_key, embedding_blob FROM vision_analyses "
            f"WHERE media_key IN ({ph}) AND embedding_blob IS NOT NULL",
            chunk,
        ).fetchall()
        for row in rows:
            blob = row["embedding_blob"]
            if not blob:
                continue
            vec = np.frombuffer(blob, dtype=np.float32)
            if vec.size > 0 and np.all(np.isfinite(vec)):
                emb_map[str(row["media_key"])] = vec

    if len(emb_map) < 4:
        return {}

    dom_dim = Counter(v.size for v in emb_map.values()).most_common(1)[0][0]
    by_album: dict[str, list[tuple[str, np.ndarray]]] = defaultdict(list)
    for act in candidates:
        vec = emb_map.get(act.media_key)
        if vec is not None and vec.size == dom_dim:
            by_album[(act.target_album_title or "").strip()].append((act.media_key, vec))

    valid_albums = {title: pairs for title, pairs in by_album.items() if len(pairs) >= 2}
    if len(valid_albums) < 2:
        return {}

    album_names = sorted(valid_albums.keys())
    keys: list[str] = []
    labels: list[int] = []
    vecs: list[np.ndarray] = []
    for alb_idx, title in enumerate(album_names):
        for mk, vec in valid_albums[title]:
            keys.append(mk)
            labels.append(alb_idx)
            vecs.append(vec)

    x_mat = np.vstack(vecs).astype(np.float32, copy=False)
    del vecs, valid_albums, by_album, emb_map, candidates, mkeys
    if len(x_mat) >= 12 and x_mat.shape[1] >= 4:
        x_mat, _ = apply_abtt(x_mat, n_components=1)
    norms = np.linalg.norm(x_mat, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    x_norm = x_mat
    x_norm /= norms
    labels_arr = np.asarray(labels, dtype=np.int32)
    n_items = len(keys)
    n_albs = len(album_names)
    out: dict[str, tuple[float, str]] = {}

    rejected = db.get_user_feedback_maps()[1] if suggestions is not None else {}

    def recommend(key: str, own_distance: float, distances: np.ndarray) -> None:
        if suggestions is None:
            return
        choices = []
        for index in np.argsort(distances, kind="stable"):
            delta = own_distance - float(distances[index])
            if delta <= 0:
                break
            title = album_names[index]
            if title.lower() in rejected.get(key, ()) or not validate_thematic_album_title(title)[0]:
                continue
            choices.append({"title": title, "gain": round(delta, 5)})
            if len(choices) == 3:
                break
        suggestions[key] = choices

    if n_items <= 4000:
        dist = np.clip(1.0 - (x_norm @ x_norm.T), 0.0, 2.0)
        alb_masks = [labels_arr == c for c in range(n_albs)]
        alb_counts = [int(m.sum()) for m in alb_masks]
        for i in range(n_items):
            c = int(labels_arr[i])
            a_i = float(dist[i, alb_masks[c]].sum() - dist[i, i]) / max(alb_counts[c] - 1, 1)
            distances = np.full(n_albs, np.inf)
            best_b = float("inf")
            best_alt = ""
            for o in range(n_albs):
                if o == c:
                    continue
                b_cand = float(dist[i, alb_masks[o]].mean())
                distances[o] = b_cand
                if b_cand < best_b:
                    best_b = b_cand
                    best_alt = album_names[o]
            denom = max(a_i, best_b, 1e-12)
            s_i = (best_b - a_i) / denom
            out[keys[i]] = (round(float(s_i), 4), best_alt)
            if out[keys[i]][0] < 0:
                recommend(keys[i], a_i, distances)
    else:
        # Bounded-memory O(N * K) centroid silhouette for very large plans (>4K comparable items)
        centroids = np.zeros((n_albs, x_norm.shape[1]), dtype=np.float32)
        for c in range(n_albs):
            mu = x_norm[labels_arr == c].mean(axis=0)
            nrm = float(np.linalg.norm(mu))
            centroids[c] = mu / nrm if nrm > 0.0 else mu
        # Limit the similarity workspace to 16 MiB even with thousands of albums.
        step = max(1, (16 << 20) // (4 * n_albs))
        for start in range(0, n_items, step):
            scores = x_norm[start:start + step] @ centroids.T
            row_ids = np.arange(len(scores))
            own = labels_arr[start:start + step]
            a = np.maximum(0.0, 1.0 - scores[row_ids, own].astype(np.float64))
            scores[row_ids, own] = -2.0
            alt = scores.argmax(axis=1)
            b = np.maximum(0.0, 1.0 - scores[row_ids, alt].astype(np.float64))
            values = (b - a) / np.maximum(np.maximum(a, b), 1e-12)
            for i, value in enumerate(values):
                out[keys[start + i]] = (round(float(value), 4), album_names[alt[i]])
                if out[keys[start + i]][0] < 0 and suggestions is not None:
                    recommend(keys[start + i], float(a[i]), 1.0 - scores[i])
            del scores
    return out


def _safe_json_for_script(payload: Any, *, ascii_only: bool = False) -> str:
    """Serialize JSON safely for inline <script> blocks (OWASP script-breakout escaping)."""
    raw = json.dumps(payload, ensure_ascii=ascii_only)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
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
    fusion_available: bool = False,
    csrf_token: str = "",
    csp_nonce: str = "",
) -> Path:
    """Generate a single-file offline HTML gallery for inspecting, editing, and filtering plan.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    compact = len(doc.actions) > 1000
    html_dir = output_path.parent
    preview_size = max(96, min(320, int((55_000_000 / max(len(doc.actions), 1)) ** 0.5)))
    preview_quality = 68 if len(doc.actions) > 300 else 76
    eff_lang = "en" if (language or "tr").strip().lower() == "en" else "tr"
    silhouette_map: dict[str, tuple[float, str]] = {}
    suggestions: dict[str, list[dict[str, Any]]] = {}
    with contextlib.suppress(Exception):
        silhouette_map = compute_plan_silhouette_scores(doc, db, suggestions=suggestions)

    def item_chunks() -> Iterator[bytes]:
        meta_map = {}
        batch = []
        images = []
        nonce = escape(csp_nonce, quote=True)
        for idx, act in enumerate(doc.actions):
            if idx % 500 == 0:
                meta_map = db.get_photo_preview_metadata([a.media_key for a in doc.actions[idx:idx+500]])
            meta = meta_map.get(act.media_key, {})
            orig_writable = act.action_type in _WRITABLE_ACTION_TYPES
            sil_entry = silhouette_map.get(act.media_key)
            sil_score = sil_entry[0] if sil_entry is not None else None
            is_priority_review = bool(sil_score is not None and sil_score < 0.0)
            alternatives = suggestions.get(act.media_key, []) if is_priority_review else []
            nearest_alt = alternatives[0]["title"] if alternatives else ""
            item = {
                "idx": idx,
                "media_key": act.media_key,
                "dedup_key": act.dedup_key,
                "action_type": act.action_type,
                "target_album_title": act.target_album_title,
                "target_album_key": act.target_album_key,
                "similarity_score": act.similarity_score,
                "silhouette_score": sil_score,
                "priority_review": is_priority_review,
                "nearest_alt_album": nearest_alt,
                "review_alternatives": alternatives,
                "reason": act.reason,
                "score_breakdown": dict(act.score_breakdown or {}),
                "candidate_albums": list(act.candidate_albums or []),
                "orig_writable": orig_writable,
                "included": orig_writable,
                "img_src": (
                    _to_preview_img_src(meta.get("thumb_path"), html_dir)
                    if serve_mode
                    else _embedded_preview(meta.get("thumb_path"), preview_size, quality=preview_quality)
                ),
                "file_name": meta.get("file_name") or "",
                "location_name": meta.get("location_name") or "",
                "is_video": bool(meta.get("is_video")),
                "url": "" if act.media_key.startswith(("local:", "takeout:")) else meta.get("url") or f"https://photos.google.com/photo/{act.media_key}",
                "visual_summary": meta.get("visual_summary") or "",
                "theme": meta.get("theme") or "",
                "confidence": meta.get("confidence"),
                "archetype": act.archetype or "",
            }
            if not compact:
                if idx:
                    yield b", "
                yield _safe_json_for_script(item).encode("utf-8")
                continue
            # Only our own base64 JPEGs enter the inert image bank. Leave
            # server URLs and all user-controlled text in escaped JSON.
            if not serve_mode and item["img_src"]:
                uri = item["img_src"]
                images.append(uri)
                item["img_src"] = [idx // 64, len(images) - 1]
            batch.append(list(item.values()))
            if len(batch) == 64 or idx + 1 == len(doc.actions):
                if images:
                    yield f'<script nonce="{nonce}" type="application/octet-stream" id="jpeg-{idx // 64}">'.encode()
                    yield "\n".join(images).encode("ascii")
                    yield b"</script>"
                yield f'<script nonce="{nonce}" type="application/json" class="plan-rows">'.encode()
                yield _safe_json_for_script(batch, ascii_only=True).encode("ascii")
                yield b"</script>"
                images.clear()
                batch.clear()
        if compact:
            # Field identifiers are fixed by the Python literal, never plan values.
            fields = ", ".join(item)
            yield f'<script nonce="{nonce}">const ITEMS = [];'.encode()
            yield b'for (const block of document.querySelectorAll("script.plan-rows")) {'
            yield f'for (const [{fields}] of JSON.parse(block.textContent)) ITEMS.push({{{fields}}});'.encode()
            yield b'block.remove();}'
        else:
            yield b"]"

    plan_meta_payload = {
        "fusion_available": fusion_available,
        "plan_run_id": doc.plan_run_id,
        "generated_at": doc.generated_at,
        "total_photos": doc.total_photos,
    }
    unassigned_payload = [u.model_dump() for u in doc.unassigned_review]
    pending_micro_payload: list[dict[str, Any]] = []
    with contextlib.suppress(Exception):
        for pm in db.get_pending_micro_clusters():
            pending_micro_payload.append(
                {
                    "cluster_sig": pm["cluster_sig"],
                    "archetype": pm["archetype"],
                    "primary_domain": pm["primary_domain"],
                    "suggested_title": pm["suggested_title"],
                    "member_count": pm["member_count"],
                    "target_min_size": pm["target_min_size"],
                }
            )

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
    placeholders = {
        "__HTML_LANG__": eff_lang,
        "__PAGE_TITLE__": page_title,
        "__CSRF_TOKEN__": escape(csrf_token, quote=True),
        "__CSP_NONCE__": escape(csp_nonce, quote=True),
        "__INLINE_CSS__": css_text,
        "__UI_LANG__": _safe_json_for_script(eff_lang),
        "__SERVE_MODE__": "true" if serve_mode else "false",
        "__PLAN_META_JSON__": _safe_json_for_script(plan_meta_payload),
        "__UNASSIGNED_REVIEW_JSON__": _safe_json_for_script(unassigned_payload),
        "__PENDING_MICRO_JSON__": _safe_json_for_script(pending_micro_payload),
        "__AVAILABLE_ALBUMS_JSON__": _safe_json_for_script(available_albums_payload),
        "__INLINE_JS__": js_text,
    }
    placeholder_re = re.compile("|".join(re.escape(k) for k in placeholders))

    def html_chunks() -> Iterator[bytes]:
        # Split the trusted template, never user-provided titles or filenames.
        marker = "const ITEMS = __ITEMS_JSON__;" if compact else "__ITEMS_JSON__"
        before, after = html_tpl.split(marker)
        yield placeholder_re.sub(lambda m: placeholders[m.group(0)], before).encode("utf-8")
        yield b"</script>" if compact else b"["
        yield from item_chunks()
        yield placeholder_re.sub(lambda m: placeholders[m.group(0)], after).encode("utf-8")

    atomic_write_chunks(output_path, html_chunks())
    return output_path


def build_preview_from_plan_file(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    output_path: Path | None = None,
    serve_mode: bool = False,
    csrf_token: str = "",
    csp_nonce: str = "",
) -> Path:
    """Load an existing plan.json and generate its interactive HTML preview."""
    from src.vector_index import model_dir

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
            fusion_available=serve_mode
            and src_plan.resolve() == config.resolve_path(config.paths.plan_path).resolve()
            and ((db.db_path.parent / "fusion-inputs.npz").is_file() or model_dir(config).is_dir()),
            csrf_token=csrf_token,
            csp_nonce=csp_nonce,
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
    proposed = {}
    if plan_path.exists():
        try:
            prev_doc = PlanDocument.model_validate_json(plan_path.read_text(encoding="utf-8"))
            for pa in prev_doc.actions:
                if pa.action_type == "unassigned_review":
                    for choice in pa.candidate_albums:
                        if choice.get("source") == "fusion" and choice.get("album_key") and choice.get("title"):
                            proposed[pa.media_key] = (choice["album_key"], choice["title"])
                            break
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
            proposal = proposed.get(act.media_key)
            rejected_key = (act.reason or "").removeprefix("fusion_reject:")
            if act.action_type == "unassigned_review" and (act.reason or "").startswith("fusion_reject:"):
                if not proposal or rejected_key != proposal[0]:
                    raise SafetyViolationError("Öneri değişti / Suggestion changed")
                feedback_entries.append((act.media_key, "reject_album", *proposal))
                act.reason = None
                act.candidate_albums = [c for c in act.candidate_albums if c.get("source") != "fusion"]
            if act.action_type in _WRITABLE_ACTION_TYPES:
                act.candidate_albums = [c for c in act.candidate_albums if c.get("source") != "fusion"]
                if proposal and proposal[1].casefold() != (act.target_album_title or "").strip().casefold():
                    feedback_entries.append((act.media_key, "reject_album", *proposal))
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

        atomic_write_text(plan_path, doc.model_dump_json(indent=2), encoding="utf-8")
        db.replace_plan_actions(doc.plan_run_id, doc.actions)
        if feedback_entries:
            db.record_user_feedback_batch(feedback_entries)

    return {
        "ok": True,
        "plan_run_id": doc.plan_run_id,
        "total_photos": doc.total_photos,
        "feedback_count": len(feedback_entries),
        "decision_count": len({entry[0] for entry in feedback_entries}),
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
    csrf_token = secrets.token_urlsafe(32)
    initial_nonce = secrets.token_urlsafe(16)
    src_plan = (plan_path or config.resolve_path(config.paths.plan_path)).resolve()
    html_path = build_preview_from_plan_file(
        config,
        plan_path=src_plan,
        output_path=output_path or src_plan.with_suffix(".live.html"),
        serve_mode=True,
        csrf_token=csrf_token,
        csp_nonce=initial_nonce,
    ).resolve()
    asset_root = html_path.parent.resolve()
    job_manager = BackgroundJobManager(
        workdir=Path.cwd(),
        config_path=config_path or Path("config.yaml"),
    )
    execute_nonce_lock = threading.Lock()
    execute_nonces: dict[str, tuple[str, float]] = {}
    html_render_lock = threading.Lock()

    def approval_scope(action: str, plan_id: str | None = None) -> str:
        if action == "autopilot":
            # Explicit approval for a future plan cannot authorize direct execution.
            return "autopilot"
        if action != "execute":
            return ""
        try:
            raw = src_plan.read_bytes()
            if plan_id is not None and PlanDocument.model_validate_json(raw).plan_run_id != plan_id:
                return ""
            return hashlib.sha256(raw).hexdigest()
        except (OSError, ValueError):
            return ""

    def issue_execute_nonce(scope: str) -> str:
        now = time.monotonic()
        token = secrets.token_urlsafe(24)
        with execute_nonce_lock:
            expired = [k for k, (_, exp) in execute_nonces.items() if exp <= now]
            for k in expired:
                execute_nonces.pop(k, None)
            execute_nonces[token] = (scope, now + _EXECUTE_NONCE_TTL_SECONDS)
        return token

    def consume_execute_nonce(token: str, action: str) -> str:
        if not token:
            return ""
        with execute_nonce_lock:
            entry = execute_nonces.pop(token, None)
        if entry is None:
            return ""
        scope, expires_at = entry
        return scope if scope == approval_scope(action) and expires_at > time.monotonic() else ""

    class PreviewRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _bound_port(self) -> int:
            return int(self.server.server_address[1])

        def _allowed_hosts(self) -> frozenset[str]:
            p = self._bound_port()
            hosts = {f"127.0.0.1:{p}", f"localhost:{p}", f"[::1]:{p}"}
            if p == 80:
                hosts.update({"127.0.0.1", "localhost", "[::1]"})
            return frozenset(hosts)

        def _allowed_origins(self) -> frozenset[str]:
            p = self._bound_port()
            origins = {f"http://127.0.0.1:{p}", f"http://localhost:{p}", f"http://[::1]:{p}"}
            if p == 80:
                origins.update({"http://127.0.0.1", "http://localhost", "http://[::1]"})
            return frozenset(origins)

        def _send_security_headers(
            self,
            *,
            is_html: bool = False,
            csp_nonce: str | None = None,
            is_api: bool = False,
        ) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            if is_api:
                self.send_header("Vary", "Sec-Fetch-Site, Origin")
            if is_html and csp_nonce:
                csp = (
                    "default-src 'self'; "
                    "img-src 'self' data: blob:; "
                    "style-src 'self' 'unsafe-inline'; "
                    f"script-src 'nonce-{csp_nonce}'; "
                    "object-src 'none'; "
                    "base-uri 'none'; "
                    "frame-ancestors 'none'"
                )
                self.send_header("Content-Security-Policy", csp)

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers(is_api=True)
            self.end_headers()
            self.wfile.write(raw)

        def _validate_loopback_host(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            if host not in self._allowed_hosts():
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Geçersiz Host başlığı (DNS Rebinding koruması)."},
                )
                return False
            return True

        def _validate_csrf(self, *, require_json_content_type: bool = True) -> bool:
            sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if sec_fetch_site and sec_fetch_site != "same-origin":
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Cross-site istek engellendi (Sec-Fetch-Site)."},
                )
                return False

            origin = (self.headers.get("Origin") or "").strip().lower()
            if origin and origin not in self._allowed_origins():
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "İzin verilmeyen Origin başlığı."},
                )
                return False

            if require_json_content_type:
                ctype = (self.headers.get("Content-Type") or "").strip().lower()
                if not ctype.startswith("application/json"):
                    self._send_json(
                        HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                        {"ok": False, "error": "Content-Type application/json olmalıdır."},
                    )
                    return False

            provided = (self.headers.get("X-CSRF-Token") or "").strip()
            if not provided or not hmac.compare_digest(provided, csrf_token):
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Eksik veya geçersiz X-CSRF-Token."},
                )
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if not self._validate_loopback_host():
                return
            parsed = urlparse(self.path)
            if parsed.path == "/api/status":
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        stats = db.get_pipeline_stats()
                    account = get_google_account_status(config)
                    self._send_json(HTTPStatus.OK, {"ok": True, "stats": stats, "account": account})
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            if parsed.path == "/api/account":
                try:
                    account = get_google_account_status(config)
                    self._send_json(HTTPStatus.OK, {"ok": True, "account": account})
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            if parsed.path == "/api/albums-overview":
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        albums = db.list_albums_overview(
                            exclude_dated=config.albums.exclude_dated_existing_albums,
                            exclude_catchall=config.albums.exclude_catchall_existing_albums,
                            allowlist=config.albums.allowlist_existing_albums,
                            blocklist=config.albums.blocklist_existing_albums,
                            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
                            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
                            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
                            narrow_event_min_items=config.albums.narrow_event_min_items,
                        )
                        stats = db.get_pipeline_stats()
                    self._send_json(HTTPStatus.OK, {"ok": True, "albums": albums, "stats": stats})
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            if parsed.path == "/api/jobs":
                self._send_json(HTTPStatus.OK, {"ok": True, **job_manager.get_snapshot()})
                return
            if parsed.path == "/api/search":
                qs = parse_qs(parsed.query)
                query = (qs.get("q") or [""])[0].strip()
                try:
                    lim = int((qs.get("limit") or ["50"])[0])
                except ValueError:
                    lim = 50
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        hits = db.search_photos_fts(query, limit=lim)
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "query": query, "count": len(hits), "results": hits},
                    )
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            if parsed.path == "/api/analytics":
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        summary = db.get_analytics_summary()
                        health = compute_library_health_score(db)
                    summary["health"] = health
                    summary["heatmap_svg"] = build_heatmap_svg(summary.get("heatmap_days") or [])
                    self._send_json(HTTPStatus.OK, {"ok": True, "analytics": summary})
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            if parsed.path == "/api/rebalance-analyze":
                try:
                    if src_plan.exists():
                        raw_doc = json.loads(src_plan.read_text(encoding="utf-8"))
                        plan_doc = PlanDocument.model_validate(raw_doc)
                    else:
                        plan_doc = PlanDocument(
                            plan_run_id="plan_empty",
                            generated_at=datetime.now(UTC).isoformat(),
                            total_photos=0,
                            actions=[],
                            unassigned_review=[],
                        )
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        report = analyze_similar_albums_and_reassignments(
                            db,
                            plan_doc,
                            html_dir=html_path.parent,
                        )
                    self._send_json(HTTPStatus.OK, {"ok": True, **report})
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return
            rel_path = unquote(parsed.path or "/").lstrip("/")
            if not rel_path or rel_path == "index.html":
                req_nonce = secrets.token_urlsafe(16)
                with html_render_lock:
                    try:
                        build_preview_from_plan_file(
                            config,
                            plan_path=src_plan,
                            output_path=html_path,
                            serve_mode=True,
                            csrf_token=csrf_token,
                            csp_nonce=req_nonce,
                        )
                        body = html_path.read_bytes()
                    except Exception:
                        cached_txt = html_path.read_text(encoding="utf-8")
                        cached_txt = re.sub(
                            r'<script\s+nonce="[^"]*">',
                            f'<script nonce="{escape(req_nonce, quote=True)}">',
                            cached_txt,
                            count=1,
                        )
                        body = cached_txt.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self._send_security_headers(is_html=True, csp_nonce=req_nonce)
                self.end_headers()
                self.wfile.write(body)
                return

            candidate = (asset_root / rel_path).resolve()
            if not candidate.is_relative_to(asset_root) or not candidate.exists() or not candidate.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Dosya bulunamadı."})
                return

            if candidate.suffix.lower() not in _ALLOWED_STATIC_IMAGE_EXTENSIONS:
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Bu dosya uzantısına statik erişim kapalıdır."},
                )
                return

            ctype, _ = mimetypes.guess_type(str(candidate))
            body = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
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

        def _drain_small_body(self, max_drain: int = 65_536) -> None:
            """Drain small unread POST bodies before closing on 403/415 to avoid Windows TCP RST."""
            try:
                cl = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                cl = 0
            if 0 < cl <= max_drain:
                with contextlib.suppress(Exception):
                    self.rfile.read(cl)

        def do_POST(self) -> None:  # noqa: N802
            if not self._validate_loopback_host():
                self._drain_small_body()
                return
            parsed = urlparse(self.path)
            require_json = parsed.path != "/api/jobs/cancel" or bool(
                (self.headers.get("Content-Type") or "").strip()
            )
            if not self._validate_csrf(require_json_content_type=require_json):
                self._drain_small_body()
                return

            if parsed.path == "/api/execute-token":
                payload_bytes = self._read_body(allow_empty=True)
                if payload_bytes is None:
                    return
                action = "execute"
                plan_run_id = ""
                if payload_bytes:
                    try:
                        body = json.loads(payload_bytes.decode("utf-8"))
                        if isinstance(body, dict):
                            action = str(body.get("action", "execute"))
                            plan_run_id = str(body.get("plan_run_id") or "")
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Geçersiz JSON."})
                        return
                scope = approval_scope(action, plan_run_id)
                if not scope:
                    self._send_json(HTTPStatus.CONFLICT, {
                        "ok": False, "error": "Planı yeniden inceleyin. / Review the current plan again."
                    })
                    return
                exec_tok = issue_execute_nonce(scope)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "execute_token": exec_tok,
                        "ttl_seconds": int(_EXECUTE_NONCE_TTL_SECONDS),
                    },
                )
                return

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
                    act_norm = action.strip().lower()
                    opts_dict = dict(options or {})
                    if act_norm == "plan" and opts_dict.get("fusion") is True:
                        if src_plan != config.resolve_path(config.paths.plan_path).resolve():
                            raise ValueError("Özel plan / Custom plan")
                        opts_dict["_fusion_plan"] = str(src_plan)
                        opts_dict["_fusion_db"] = str(config.resolve_path(config.paths.db_path).resolve())
                    needs_exec_token = (
                        (act_norm == "execute" and bool(opts_dict.get("confirmed")))
                        or (act_norm == "autopilot" and bool(opts_dict.get("include_execute")))
                    )
                    if needs_exec_token:
                        exec_tok = str(opts_dict.get("execute_token") or "")
                        scope = consume_execute_nonce(exec_tok, act_norm)
                        if not scope:
                            self._send_json(
                                HTTPStatus.FORBIDDEN,
                                {
                                    "ok": False,
                                    "error": "Geçersiz veya süresi dolmuş tek-kullanımlık execute onay jetonu.",
                                },
                            )
                            return
                        if act_norm == "execute":
                            opts_dict["_plan_digest"] = scope
                    job = job_manager.start_job(action, opts_dict)
                except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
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

            if parsed.path == "/api/account/reset":
                body = self._read_body()
                if body is None:
                    return
                try:
                    confirmation = json.loads(body)
                except (ValueError, UnicodeError):
                    confirmation = None
                if not isinstance(confirmation, dict) or confirmation.get("confirm") is not True:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Confirmation required"})
                    return
                try:
                    with job_manager.require_idle():
                        result = reset_google_browser_profile(config)
                except RuntimeError:
                    self._send_json(HTTPStatus.CONFLICT, {
                        "ok": False,
                        "error": "İşlem aktif veya profil yönetilemiyor. / Job active or profile unavailable.",
                    })
                    return
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Profile reset failed"})
                    return
                self._send_json(HTTPStatus.OK, result)
                return

            if parsed.path == "/api/albums/eligibility":
                payload_bytes = self._read_body()
                if payload_bytes is None:
                    return
                try:
                    body = json.loads(payload_bytes.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ValueError("JSON gövdesi bir nesne olmalıdır.")
                    album_key = str(body.get("album_media_key") or "").strip()
                    if not album_key:
                        raise ValueError("album_media_key zorunludur.")
                    if "eligible" not in body or not isinstance(body["eligible"], bool):
                        raise ValueError("eligible boolean olmalıdır.")
                    eligible = bool(body["eligible"])
                except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                    return
                try:
                    with Database(config.resolve_path(config.paths.db_path)) as db:
                        updated = db.set_album_thematic_eligible(album_key, eligible)
                        if not updated:
                            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Albüm bulunamadı."})
                            return
                        stats = db.get_pipeline_stats()
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "album_media_key": album_key, "eligible": eligible, "stats": stats},
                    )
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                return

            if parsed.path == "/api/rebalance-apply":
                payload_bytes = self._read_body()
                if payload_bytes is None:
                    return
                try:
                    body = json.loads(payload_bytes.decode("utf-8"))
                    if not isinstance(body, dict):
                        raise ValueError("JSON gövdesi bir nesne olmalıdır.")
                    moves = body.get("moves") or []
                    merges = body.get("merges") or []
                    if not isinstance(moves, list) or not isinstance(merges, list):
                        raise ValueError("moves ve merges listeleri geçerli olmalıdır.")
                    result = apply_rebalance_plan_updates(
                        config,
                        plan_path=src_plan,
                        moves=moves,
                        merges=merges,
                    )
                except (SafetyViolationError, ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                    return
                except Exception:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Local operation failed"})
                    return
                self._send_json(HTTPStatus.OK, result)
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
            except Exception:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Local operation failed"},
                )
                return

            self._send_json(HTTPStatus.OK, result)

    server = ThreadingHTTPServer(("127.0.0.1", int(port)), PreviewRequestHandler)
    server.csrf_token = csrf_token  # type: ignore[attr-defined]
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
