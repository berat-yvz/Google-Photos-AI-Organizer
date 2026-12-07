"""Phase 3b: Self-contained interactive HTML visual gallery for Dry-Run plan review."""

from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path
from typing import Any

from src.config import AppConfig
from src.database import Database
from src.models import PlanDocument

_WRITABLE_ACTION_TYPES = frozenset({"add_to_existing", "create_and_add", "noise_album"})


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
) -> Path:
    """Generate a single-file offline HTML gallery for inspecting and filtering plan.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    meta_map = db.get_photo_preview_metadata([a.media_key for a in doc.actions])
    html_dir = output_path.parent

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

    html_doc = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Google Photos AI Organizer — Plan Önizleme ({escape(doc.plan_run_id)})</title>
<style>
  :root {{
    --bg: #0e1117;
    --surface: #161b22;
    --surface-2: #1f2630;
    --border: #2d3643;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #58a6ff;
    --green: #3fb950;
    --amber: #d29922;
    --purple: #a371f7;
    --red: #f85149;
    --cyan: #7dd3fc;
    --header-bg: rgba(14, 17, 23, 0.94);
    --card-min: 205px;
    --shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
  }}
  :root[data-theme="light"] {{
    --bg: #f4f6f9;
    --surface: #ffffff;
    --surface-2: #eef2f6;
    --border: #d0d7de;
    --text: #1f2328;
    --muted: #59636e;
    --accent: #0969da;
    --green: #1a7f37;
    --amber: #9a6700;
    --purple: #8250df;
    --red: #cf222e;
    --cyan: #0284c7;
    --header-bg: rgba(244, 246, 249, 0.94);
    --shadow: 0 6px 20px rgba(31, 35, 40, 0.08);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.45;
  }}
  header.topbar {{
    position: sticky;
    top: 0;
    z-index: 40;
    background: var(--header-bg);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
  }}
  .topbar-row {{
    max-width: 1640px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }}
  .title-block h1 {{
    margin: 0;
    font-size: 1.08rem;
    font-weight: 600;
  }}
  .title-block .sub {{
    color: var(--muted);
    font-size: 0.8rem;
  }}
  .topbar-actions {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  .stats-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .pill {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 0.78rem;
  }}
  .pill b {{ color: var(--accent); }}
  .controls {{
    max-width: 1640px;
    margin: 10px auto 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .controls-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  input.search {{
    flex: 1 1 250px;
    min-width: 200px;
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 0.86rem;
  }}
  input.search:focus, select.ctrl-select:focus {{
    outline: none;
    border-color: var(--accent);
  }}
  select.ctrl-select {{
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 0.8rem;
    cursor: pointer;
  }}
  .filter-group {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .divider-v {{
    width: 1px;
    height: 20px;
    background: var(--border);
    margin: 0 2px;
  }}
  button.btn {{
    background: var(--surface-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 0.8rem;
    cursor: pointer;
    transition: border-color 0.14s ease, background 0.14s ease, opacity 0.14s ease;
  }}
  button.btn:hover:not(:disabled) {{ border-color: var(--accent); }}
  button.btn:disabled {{
    opacity: 0.45;
    cursor: not-allowed;
  }}
  button.btn.active {{
    background: var(--accent);
    color: #ffffff;
    border-color: var(--accent);
    font-weight: 600;
  }}
  button.btn.primary {{
    background: var(--green);
    color: #ffffff;
    border-color: var(--green);
    font-weight: 600;
  }}
  button.btn.primary:hover:not(:disabled) {{ filter: brightness(1.08); }}
  .layout-shell {{
    max-width: 1640px;
    margin: 18px auto 72px;
    padding: 0 20px;
    display: flex;
    gap: 18px;
    align-items: flex-start;
  }}
  aside.sidebar {{
    width: 280px;
    flex: 0 0 280px;
    position: sticky;
    top: 132px;
    max-height: calc(100vh - 152px);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow: var(--shadow);
  }}
  aside.sidebar.hidden {{
    display: none;
  }}
  .sidebar-header {{
    padding: 10px 14px;
    background: var(--surface-2);
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.82rem;
    font-weight: 600;
  }}
  .sidebar-list {{
    overflow-y: auto;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .sidebar-item {{
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 8px;
    border-radius: 8px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text);
    text-align: left;
    font-size: 0.78rem;
    cursor: pointer;
    width: 100%;
  }}
  .sidebar-item:hover {{
    background: var(--surface-2);
    border-color: var(--border);
  }}
  .sidebar-item .sb-title {{
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .sidebar-item .sb-count {{
    color: var(--muted);
    font-size: 0.72rem;
    font-variant-numeric: tabular-nums;
  }}
  .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex: 0 0 8px;
  }}
  .dot.add_to_existing {{ background: var(--accent); }}
  .dot.create_and_add {{ background: var(--green); }}
  .dot.noise_album {{ background: var(--amber); }}
  .dot.unassigned_review {{ background: var(--purple); }}
  .dot.skip {{ background: var(--muted); }}
  main {{
    flex: 1 1 auto;
    min-width: 0;
  }}
  section.album-group {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 18px;
    overflow: hidden;
    scroll-margin-top: 138px;
  }}
  .group-header {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    justify-content: space-between;
    padding: 11px 16px;
    background: var(--surface-2);
    border-bottom: 1px solid var(--border);
  }}
  .album-group.collapsed .group-header {{
    border-bottom: none;
  }}
  .group-title {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    cursor: pointer;
  }}
  .collapse-btn {{
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text);
    border-radius: 6px;
    width: 24px;
    height: 24px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.8rem;
    cursor: pointer;
  }}
  .badge {{
    font-size: 0.7rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    text-transform: uppercase;
  }}
  .badge.add_to_existing {{ background: rgba(88,166,255,0.18); color: var(--accent); }}
  .badge.create_and_add {{ background: rgba(63,185,80,0.18); color: var(--green); }}
  .badge.noise_album {{ background: rgba(210,153,34,0.18); color: var(--amber); }}
  .badge.unassigned_review {{ background: rgba(163,113,247,0.18); color: var(--purple); }}
  .badge.skip {{ background: rgba(139,148,158,0.18); color: var(--muted); }}
  .group-actions {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(var(--card-min), 1fr));
    gap: 12px;
    padding: 14px;
  }}
  .group-more-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 0 14px 14px;
  }}
  .card {{
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transition: opacity 0.15s ease, border-color 0.15s ease, transform 0.15s ease;
  }}
  .card:hover {{
    border-color: var(--accent);
    transform: translateY(-1px);
  }}
  .card.excluded {{
    opacity: 0.45;
    border-color: var(--red);
  }}
  .thumb-wrap {{
    position: relative;
    aspect-ratio: 1 / 1;
    background: #090b10;
    cursor: pointer;
    overflow: hidden;
  }}
  .thumb-wrap img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .thumb-placeholder {{
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--muted);
    font-size: 0.78rem;
    text-align: center;
    padding: 8px;
  }}
  .chip-video, .chip-score, .chip-loc, .chip-edited {{
    position: absolute;
    font-size: 0.68rem;
    padding: 2px 6px;
    border-radius: 6px;
    background: rgba(14, 17, 23, 0.84);
    color: #e6edf3;
    max-width: 72%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .chip-video {{ top: 6px; left: 6px; color: #f0b429; }}
  .chip-score {{ top: 6px; right: 6px; font-variant-numeric: tabular-nums; }}
  .chip-loc {{ bottom: 6px; left: 6px; }}
  .chip-edited {{ bottom: 6px; right: 6px; background: rgba(9, 105, 218, 0.9); color: #ffffff; }}
  .card-body {{
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    flex: 1;
  }}
  .card-summary {{
    font-size: 0.8rem;
    color: var(--text);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}
  .card-reason {{
    font-size: 0.72rem;
    color: var(--muted);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}
  .card-footer {{
    margin-top: auto;
    padding-top: 6px;
    border-top: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.76rem;
  }}
  .card-footer label {{
    display: flex;
    align-items: center;
    gap: 5px;
    cursor: pointer;
  }}
  .card-footer a {{
    color: var(--accent);
    text-decoration: none;
  }}
  .album-select, .bulk-move-select {{
    width: 100%;
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 4px 6px;
    font-size: 0.74rem;
    cursor: pointer;
  }}
  .bulk-move-select {{
    width: auto;
    max-width: 210px;
    padding: 5px 8px;
    font-size: 0.78rem;
  }}
  .badge.edited {{
    background: rgba(88, 166, 255, 0.22);
    color: var(--accent);
    border: 1px solid rgba(88, 166, 255, 0.4);
  }}
  .badge.archetype {{
    background: rgba(56, 189, 248, 0.16);
    color: var(--cyan);
    border: 1px solid rgba(56, 189, 248, 0.35);
  }}
  #lightbox {{
    position: fixed;
    inset: 0;
    background: rgba(5, 7, 11, 0.88);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 90;
    padding: 20px;
  }}
  #lightbox.open {{ display: flex; }}
  .lb-box {{
    max-width: 820px;
    width: 100%;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
    box-shadow: var(--shadow);
  }}
  .lb-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .lb-nav {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .lb-box img {{
    width: 100%;
    max-height: 58vh;
    object-fit: contain;
    background: #090b10;
    border-radius: 8px;
  }}
  .lb-meta {{
    margin-top: 10px;
    font-size: 0.84rem;
    color: var(--muted);
  }}
  .lb-meta p {{ margin: 4px 0; }}
  .lb-quick-actions {{
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    justify-content: space-between;
  }}
  .lb-quick-actions .album-select {{
    max-width: 300px;
  }}
  #toast-container {{
    position: fixed;
    bottom: 20px;
    right: 20px;
    z-index: 120;
    display: flex;
    flex-direction: column;
    gap: 8px;
    pointer-events: none;
  }}
  .toast {{
    background: var(--surface-2);
    color: var(--text);
    border: 1px solid var(--accent);
    border-radius: 8px;
    padding: 9px 14px;
    font-size: 0.82rem;
    box-shadow: var(--shadow);
  }}
  #scroll-top-btn {{
    position: fixed;
    bottom: 20px;
    left: 20px;
    z-index: 80;
    display: none;
    box-shadow: var(--shadow);
  }}
  #scroll-top-btn.visible {{ display: inline-flex; }}
  .empty-state {{
    text-align: center;
    color: var(--muted);
    padding: 40px 12px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
  }}
  @media (max-width: 1024px) {{
    .layout-shell {{ flex-direction: column; padding: 0 12px; }}
    aside.sidebar {{
      width: 100%;
      flex: none;
      position: static;
      max-height: 260px;
    }}
  }}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-row">
    <div class="title-block">
      <h1>Google Photos AI Organizer — Plan Önizleme</h1>
      <div class="sub">Plan: <span id="meta-run-id"></span> · Oluşturulma: <span id="meta-gen-at"></span> · Salt-okunur önizleme (Dry-Run)</div>
    </div>
    <div class="stats-pills" id="stats-pills"></div>
    <div class="topbar-actions">
      <button class="btn" id="sidebar-toggle" type="button">Albüm Listesi</button>
      <button class="btn" id="undo-btn" type="button" disabled title="Ctrl+Z">Geri Al</button>
      <button class="btn" id="theme-toggle" type="button">Açık Tema</button>
      <button class="btn primary" id="export-btn" type="button">Güncel plan.json İndir</button>
    </div>
  </div>
  <div class="controls">
    <div class="controls-row">
      <input class="search" id="search-input" type="search" placeholder="Albüm adı, görsel özeti, dosya adı, konum, neden veya media_key ara..." />
      <select class="ctrl-select" id="sort-select" aria-label="Sıralama">
        <option value="count_desc">Grup: En Çok Fotoğraf</option>
        <option value="title_asc">Grup: Albüm Adı (A–Z)</option>
        <option value="sim_asc">Kartlar: Düşük Benzerlik Önce</option>
        <option value="sim_desc">Kartlar: Yüksek Benzerlik Önce</option>
      </select>
      <select class="ctrl-select" id="density-select" aria-label="Kart Boyutu">
        <option value="155">Kompakt (155px)</option>
        <option value="205" selected>Standart (205px)</option>
        <option value="265">Büyük (265px)</option>
      </select>
      <button class="btn" id="collapse-all-btn" type="button">Tümünü Daralt</button>
      <button class="btn" id="expand-all-btn" type="button">Tümünü Genişlet</button>
    </div>
    <div class="controls-row">
      <div class="filter-group" id="filter-buttons">
        <button class="btn active" data-filter="all" type="button">Tümü</button>
        <button class="btn" data-filter="add_to_existing" type="button">Mevcut Albüm</button>
        <button class="btn" data-filter="create_and_add" type="button">Yeni Albüm</button>
        <button class="btn" data-filter="noise_album" type="button">Gürültü</button>
        <button class="btn" data-filter="unassigned_review" type="button">İnceleme</button>
        <button class="btn" data-filter="skip" type="button">Atlanan</button>
      </div>
      <span class="divider-v"></span>
      <div class="filter-group" id="archetype-buttons">
        <button class="btn active" data-archetype="all" type="button">Tüm Arketipler</button>
        <button class="btn" data-archetype="travel_destination" type="button">Gezi</button>
        <button class="btn" data-archetype="event_celebration" type="button">Etkinlik</button>
        <button class="btn" data-archetype="people_pets" type="button">Kişiler</button>
        <button class="btn" data-archetype="ongoing_theme" type="button">Tema</button>
      </div>
      <span class="divider-v"></span>
      <button class="btn" id="toggle-modified" type="button">Sadece Düzenlenenler</button>
      <button class="btn" id="toggle-excluded" type="button">Sadece Çıkarılanlar</button>
    </div>
  </div>
</header>

<div class="layout-shell">
  <aside class="sidebar" id="album-sidebar" aria-label="Albüm Gezgini">
    <div class="sidebar-header">
      <span>Albüm Gezgini</span>
      <span id="sidebar-group-count" style="color: var(--muted); font-weight: 500;">0 grup</span>
    </div>
    <div class="sidebar-list" id="sidebar-list"></div>
  </aside>
  <main id="main-container"></main>
</div>

<div id="lightbox" role="dialog" aria-modal="true">
  <div class="lb-box">
    <div class="lb-top">
      <div class="lb-nav">
        <button class="btn" id="lb-prev" type="button">← Önceki</button>
        <span id="lb-counter" style="font-size: 0.82rem; color: var(--muted);">0 / 0</span>
        <button class="btn" id="lb-next" type="button">Sonraki →</button>
      </div>
      <button class="btn" id="lb-close" type="button">Kapat (ESC)</button>
    </div>
    <img id="lb-img" alt="Önizleme" />
    <div class="lb-meta" id="lb-meta"></div>
    <div class="lb-quick-actions" id="lb-quick-actions"></div>
    <div style="margin-top: 10px; display: flex; justify-content: space-between; align-items: center; font-size: 0.78rem; color: var(--muted);">
      <span>Kısayollar: ← / → Gezinme · Boşluk Ekle/Çıkar · ESC Kapat</span>
      <a id="lb-link" href="#" target="_blank" rel="noopener noreferrer" style="color: var(--accent);">Google Fotoğraflar'da Aç ↗</a>
    </div>
  </div>
</div>

<button class="btn" id="scroll-top-btn" type="button">↑ Yukarı</button>
<div id="toast-container" aria-live="polite"></div>

<script>
const PLAN_META = {_safe_json_for_script(plan_meta_payload)};
const UNASSIGNED_REVIEW = {_safe_json_for_script(unassigned_payload)};
const AVAILABLE_ALBUMS = {_safe_json_for_script(available_albums_payload)};
const ITEMS = {_safe_json_for_script(items_payload)};

document.getElementById("meta-run-id").textContent = PLAN_META.plan_run_id;
document.getElementById("meta-gen-at").textContent = PLAN_META.generated_at;

const PAGE_SIZE = 48;
let activeFilter = "all";
let activeArchetype = "all";
let onlyModified = false;
let onlyExcluded = false;
let sortMode = "count_desc";
let searchQuery = "";
let hasUnsavedChanges = false;
const collapsedGroups = new Set();
const groupVisibleLimits = new Map();
const undoStack = [];
let lastRenderedGroups = [];
let lbGroupItems = [];
let lbIndex = -1;

const DATE_WARNING_RE = /\\b(?:199\\d|20[0-3]\\d|ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık|january|february|march|april|may|june|july|august|september|october|november|december)\\b/i;

function isWritableType(t) {{
  return t === "add_to_existing" || t === "create_and_add" || t === "noise_album";
}}

function showToast(msg) {{
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => {{ el.remove(); }}, 2600);
}}

function updateUndoButton() {{
  const btn = document.getElementById("undo-btn");
  btn.disabled = undoStack.length === 0;
  btn.textContent = undoStack.length > 0 ? `Geri Al (${{undoStack.length}})` : "Geri Al";
}}

function pushUndoSnapshot() {{
  const snap = ITEMS.map((it) => ({{
    action_type: it.action_type,
    target_album_title: it.target_album_title,
    target_album_key: it.target_album_key,
    orig_writable: it.orig_writable,
    included: it.included,
    user_modified: Boolean(it.user_modified),
    reason: it.reason
  }}));
  undoStack.push(snap);
  if (undoStack.length > 30) undoStack.shift();
  hasUnsavedChanges = true;
  updateUndoButton();
}}

function undoLastAction() {{
  if (undoStack.length === 0) return;
  const snap = undoStack.pop();
  for (let i = 0; i < ITEMS.length; i++) {{
    Object.assign(ITEMS[i], snap[i]);
  }}
  updateUndoButton();
  renderGroups();
  if (document.getElementById("lightbox").classList.contains("open") && lbIndex >= 0 && lbGroupItems[lbIndex]) {{
    renderLightboxCurrent();
  }}
  showToast("Son işlem geri alındı");
}}

(function initTheme() {{
  try {{
    const saved = localStorage.getItem("gphotos_preview_theme");
    if (saved === "light") {{
      document.documentElement.setAttribute("data-theme", "light");
    }}
  }} catch (_e) {{}}
  const btn = document.getElementById("theme-toggle");
  const syncLabel = () => {{
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    btn.textContent = isLight ? "Koyu Tema" : "Açık Tema";
  }};
  syncLabel();
  btn.onclick = () => {{
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    if (isLight) {{
      document.documentElement.removeAttribute("data-theme");
      try {{ localStorage.setItem("gphotos_preview_theme", "dark"); }} catch (_e) {{}}
    }} else {{
      document.documentElement.setAttribute("data-theme", "light");
      try {{ localStorage.setItem("gphotos_preview_theme", "light"); }} catch (_e) {{}}
    }}
    syncLabel();
  }};
}})();

function ensureAlbumEntry(title, albumKey, kind) {{
  const clean = (title || "").trim();
  if (!clean) return null;
  let found = AVAILABLE_ALBUMS.find(a => a.title.toLowerCase() === clean.toLowerCase());
  if (!found) {{
    found = {{ title: clean, album_media_key: albumKey || null, kind: kind || "new" }};
    AVAILABLE_ALBUMS.push(found);
    AVAILABLE_ALBUMS.sort((a, b) => a.title.localeCompare(b.title, "tr"));
  }}
  return found;
}}

function assignItemToAlbum(it, targetTitle) {{
  const clean = (targetTitle || "").trim();
  if (!clean) return;
  const entry = ensureAlbumEntry(clean, null, "new");
  if (entry && entry.album_media_key) {{
    it.action_type = "add_to_existing";
    it.target_album_key = entry.album_media_key;
    it.target_album_title = entry.title;
  }} else {{
    it.action_type = entry && entry.kind === "noise" ? "noise_album" : "create_and_add";
    it.target_album_key = null;
    it.target_album_title = entry ? entry.title : clean;
  }}
  it.orig_writable = true;
  it.included = true;
  it.user_modified = true;
  it.reason = "Önizlemede manuel atandı";
}}

function promptNewAlbumTitle(defaultVal) {{
  const raw = window.prompt("Yeni albüm adını girin (tarih, ay veya yıl içermemeli):", defaultVal || "");
  if (!raw) return null;
  const clean = raw.trim();
  if (!clean) return null;
  if (DATE_WARNING_RE.test(clean)) {{
    window.alert("Uyarı: Başlık tarih, ay veya yıl içeriyor olabilir. Uygulama sırasında tarih filtresi bu adı reddedebilir.");
  }}
  return clean;
}}

function buildAlbumSelect(currentTitle, placeholderLabel, onSelected) {{
  const sel = document.createElement("select");
  sel.className = "album-select";

  const optCur = document.createElement("option");
  optCur.value = "";
  optCur.textContent = placeholderLabel;
  sel.appendChild(optCur);

  const optNew = document.createElement("option");
  optNew.value = "__NEW__";
  optNew.textContent = "+ Yeni albüm oluştur...";
  sel.appendChild(optNew);

  for (const alb of AVAILABLE_ALBUMS) {{
    const opt = document.createElement("option");
    opt.value = alb.title;
    const prefix = alb.kind === "existing" ? "[Mevcut] " : (alb.kind === "noise" ? "[Gürültü] " : "[Yeni] ");
    opt.textContent = prefix + alb.title;
    if (currentTitle && alb.title.toLowerCase() === currentTitle.toLowerCase()) {{
      opt.selected = true;
    }}
    sel.appendChild(opt);
  }}

  sel.onchange = () => {{
    const val = sel.value;
    if (!val) return;
    if (val === "__NEW__") {{
      const newName = promptNewAlbumTitle("");
      if (!newName) {{
        sel.value = currentTitle || "";
        return;
      }}
      onSelected(newName);
    }} else {{
      onSelected(val);
    }}
  }};
  return sel;
}}

const TYPE_LABELS = {{
  add_to_existing: "Mevcut Albüme Ekle",
  create_and_add: "Yeni Albüm",
  noise_album: "Gürültü / Yardımcı",
  unassigned_review: "İnceleme Bekleyen",
  skip: "Atlanan"
}};
const FILTER_BASE_LABELS = {{
  all: "Tümü",
  add_to_existing: "Mevcut Albüm",
  create_and_add: "Yeni Albüm",
  noise_album: "Gürültü",
  unassigned_review: "İnceleme",
  skip: "Atlanan"
}};
const ARCHETYPE_LABELS = {{
  travel_destination: "Gezi",
  event_celebration: "Etkinlik",
  people_pets: "Kişiler",
  ongoing_theme: "Tema"
}};

function updateStats() {{
  const pills = document.getElementById("stats-pills");
  pills.textContent = "";
  let writableIncluded = 0;
  let excludedCount = 0;
  let reviewCount = 0;
  let editedCount = 0;
  const countsByType = {{
    all: ITEMS.length,
    add_to_existing: 0,
    create_and_add: 0,
    noise_album: 0,
    unassigned_review: 0,
    skip: 0
  }};
  for (const it of ITEMS) {{
    if (countsByType[it.action_type] !== undefined) countsByType[it.action_type]++;
    if (it.user_modified) editedCount++;
    if (isWritableType(it.action_type)) {{
      if (it.included) writableIncluded++;
      else excludedCount++;
    }} else if (it.action_type === "unassigned_review") {{
      reviewCount++;
    }}
  }}
  const defs = [
    ["Toplam", ITEMS.length],
    ["Yazılacak", writableIncluded],
    ["Çıkarılan", excludedCount],
    ["İnceleme", reviewCount],
    ["Düzenlenen", editedCount]
  ];
  for (const [label, val] of defs) {{
    const span = document.createElement("span");
    span.className = "pill";
    const b = document.createElement("b");
    b.textContent = String(val);
    span.append(label + ": ", b);
    pills.appendChild(span);
  }}
  for (const btn of document.querySelectorAll("#filter-buttons button[data-filter]")) {{
    const fk = btn.dataset.filter;
    const base = FILTER_BASE_LABELS[fk] || fk;
    btn.textContent = `${{base}} (${{countsByType[fk] || 0}})`;
  }}
}}

function matchesFilters(it) {{
  if (activeFilter !== "all" && it.action_type !== activeFilter) return false;
  if (activeArchetype !== "all" && (it.archetype || "") !== activeArchetype) return false;
  if (onlyModified && !it.user_modified) return false;
  if (onlyExcluded && !(isWritableType(it.action_type) && !it.included)) return false;
  if (!searchQuery) return true;
  const q = searchQuery.toLowerCase();
  const hay = [
    it.target_album_title || "",
    it.visual_summary || "",
    it.file_name || "",
    it.location_name || "",
    it.reason || "",
    it.media_key || "",
    it.archetype || ""
  ].join(" ").toLowerCase();
  return hay.includes(q);
}}

function renderSidebar(groups) {{
  const list = document.getElementById("sidebar-list");
  const countEl = document.getElementById("sidebar-group-count");
  list.textContent = "";
  countEl.textContent = `${{groups.length}} grup`;
  for (const grp of groups) {{
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sidebar-item";
    const dot = document.createElement("span");
    dot.className = "dot " + grp.action_type;
    const titleSpan = document.createElement("span");
    titleSpan.className = "sb-title";
    titleSpan.textContent = grp.title;
    titleSpan.title = grp.title;
    const cnt = document.createElement("span");
    cnt.className = "sb-count";
    cnt.textContent = String(grp.items.length);
    btn.append(dot, titleSpan, cnt);
    btn.onclick = () => {{
      if (collapsedGroups.has(grp.key)) {{
        collapsedGroups.delete(grp.key);
        renderGroups();
      }}
      const sec = document.querySelector(`section.album-group[data-group-key="${{CSS.escape(grp.key)}}"]`);
      if (sec) sec.scrollIntoView({{ behavior: "smooth", block: "start" }});
    }};
    list.appendChild(btn);
  }}
}}

function renderGroups() {{
  updateStats();
  const container = document.getElementById("main-container");
  container.textContent = "";

  const visible = ITEMS.filter(matchesFilters);
  if (visible.length === 0) {{
    lastRenderedGroups = [];
    renderSidebar([]);
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "Filtrelere uyan öğe bulunamadı.";
    container.appendChild(empty);
    return;
  }}

  const groupsMap = new Map();
  for (const it of visible) {{
    let gTitle = it.target_album_title || "";
    if (it.action_type === "unassigned_review") gTitle = "İncelemeye Ayrılan Kareler";
    if (it.action_type === "skip") gTitle = "Atlanan Kareler";
    const key = it.action_type + "::" + gTitle;
    if (!groupsMap.has(key)) {{
      groupsMap.set(key, {{ key, action_type: it.action_type, title: gTitle, archetype: it.archetype || "", items: [] }});
    }} else if (!groupsMap.get(key).archetype && it.archetype) {{
      groupsMap.get(key).archetype = it.archetype;
    }}
    groupsMap.get(key).items.push(it);
  }}

  const groups = Array.from(groupsMap.values());
  if (sortMode === "sim_asc") {{
    for (const g of groups) {{
      g.items.sort((a, b) => (a.similarity_score ?? 2) - (b.similarity_score ?? 2));
    }}
  }} else if (sortMode === "sim_desc") {{
    for (const g of groups) {{
      g.items.sort((a, b) => (b.similarity_score ?? -1) - (a.similarity_score ?? -1));
    }}
  }}

  groups.sort((a, b) => {{
    if (sortMode === "title_asc") {{
      return a.title.localeCompare(b.title, "tr");
    }}
    if (b.items.length !== a.items.length) return b.items.length - a.items.length;
    return a.title.localeCompare(b.title, "tr");
  }});

  lastRenderedGroups = groups;
  renderSidebar(groups);

  for (const grp of groups) {{
    const isCollapsed = collapsedGroups.has(grp.key);
    const sec = document.createElement("section");
    sec.className = "album-group" + (isCollapsed ? " collapsed" : "");
    sec.dataset.groupKey = grp.key;

    const hdr = document.createElement("div");
    hdr.className = "group-header";

    const titleBox = document.createElement("div");
    titleBox.className = "group-title";
    const collapseBtn = document.createElement("button");
    collapseBtn.type = "button";
    collapseBtn.className = "collapse-btn";
    collapseBtn.textContent = isCollapsed ? "▸" : "▾";
    collapseBtn.title = isCollapsed ? "Grubu Genişlet" : "Grubu Daralt";

    const badge = document.createElement("span");
    badge.className = "badge " + grp.action_type;
    badge.textContent = TYPE_LABELS[grp.action_type] || grp.action_type;
    const h2 = document.createElement("strong");
    h2.textContent = grp.title;
    const countSpan = document.createElement("span");
    countSpan.style.color = "var(--muted)";
    countSpan.style.fontSize = "0.84rem";
    const refreshGroupCount = () => {{
      if (isWritableType(grp.action_type)) {{
        const sel = grp.items.filter(x => x.included).length;
        countSpan.textContent = `${{sel}} / ${{grp.items.length}} seçili`;
      }} else {{
        countSpan.textContent = `${{grp.items.length}} öğe`;
      }}
    }};
    refreshGroupCount();
    titleBox.append(collapseBtn, badge);
    if (grp.archetype && ARCHETYPE_LABELS[grp.archetype]) {{
      const ab = document.createElement("span");
      ab.className = "badge archetype";
      ab.textContent = ARCHETYPE_LABELS[grp.archetype];
      titleBox.append(ab);
    }}
    titleBox.append(h2, countSpan);
    titleBox.onclick = (e) => {{
      if (e.target.closest("select") || e.target.closest("a")) return;
      if (collapsedGroups.has(grp.key)) collapsedGroups.delete(grp.key);
      else collapsedGroups.add(grp.key);
      renderGroups();
    }};
    hdr.appendChild(titleBox);

    const actBox = document.createElement("div");
    actBox.className = "group-actions";

    if (grp.action_type === "create_and_add") {{
      const btnRename = document.createElement("button");
      btnRename.className = "btn";
      btnRename.type = "button";
      btnRename.textContent = "Başlığı Düzenle";
      btnRename.onclick = () => {{
        const renamed = promptNewAlbumTitle(grp.title);
        if (!renamed || renamed === grp.title) return;
        pushUndoSnapshot();
        const oldLower = grp.title.toLowerCase();
        const targetItems = ITEMS.filter(
          x => x.action_type === "create_and_add" && (x.target_album_title || "") === grp.title
        );
        const existingIdx = AVAILABLE_ALBUMS.findIndex(a => a.title.toLowerCase() === oldLower && a.kind === "new");
        if (existingIdx !== -1) AVAILABLE_ALBUMS.splice(existingIdx, 1);
        for (const it of targetItems) {{
          const wasIncluded = it.included;
          assignItemToAlbum(it, renamed);
          it.included = wasIncluded;
          it.reason = "Önizlemede albüm başlığı düzenlendi";
        }}
        showToast(`Albüm başlığı "${{renamed}}" olarak güncellendi`);
        renderGroups();
      }};
      actBox.appendChild(btnRename);
    }}

    const bulkMove = buildAlbumSelect("", "Grubu Taşı...", (targetTitle) => {{
      pushUndoSnapshot();
      for (const it of grp.items) {{
        assignItemToAlbum(it, targetTitle);
      }}
      showToast(`${{grp.items.length}} öğe "${{targetTitle}}" albümüne taşındı`);
      renderGroups();
    }});
    bulkMove.className = "bulk-move-select";
    actBox.appendChild(bulkMove);

    if (isWritableType(grp.action_type)) {{
      const btnAll = document.createElement("button");
      btnAll.className = "btn";
      btnAll.type = "button";
      btnAll.textContent = "Tümünü Seç";
      btnAll.onclick = () => {{
        pushUndoSnapshot();
        for (const it of grp.items) it.included = true;
        renderGroups();
      }};
      const btnNone = document.createElement("button");
      btnNone.className = "btn";
      btnNone.type = "button";
      btnNone.textContent = "Tümünü Kaldır";
      btnNone.onclick = () => {{
        pushUndoSnapshot();
        for (const it of grp.items) it.included = false;
        renderGroups();
      }};
      actBox.append(btnAll, btnNone);
    }}
    hdr.appendChild(actBox);
    sec.appendChild(hdr);

    if (!isCollapsed) {{
      const limit = groupVisibleLimits.get(grp.key) || PAGE_SIZE;
      const shown = grp.items.slice(0, limit);
      const grid = document.createElement("div");
      grid.className = "grid";

      shown.forEach((it, itemPos) => {{
        const card = document.createElement("article");
        const writable = isWritableType(it.action_type);
        card.className = "card" + (writable && !it.included ? " excluded" : "");

        const thumbWrap = document.createElement("div");
        thumbWrap.className = "thumb-wrap";
        if (it.img_src) {{
          const img = document.createElement("img");
          img.loading = "lazy";
          img.src = it.img_src;
          img.alt = it.visual_summary || it.media_key;
          thumbWrap.appendChild(img);
        }} else {{
          const ph = document.createElement("div");
          ph.className = "thumb-placeholder";
          ph.textContent = it.file_name || "Önizleme yok";
          thumbWrap.appendChild(ph);
        }}
        if (it.is_video) {{
          const vc = document.createElement("span");
          vc.className = "chip-video";
          vc.textContent = "VIDEO";
          thumbWrap.appendChild(vc);
        }}
        if (it.similarity_score !== null && it.similarity_score !== undefined) {{
          const sc = document.createElement("span");
          sc.className = "chip-score";
          sc.textContent = Number(it.similarity_score).toFixed(3);
          thumbWrap.appendChild(sc);
        }}
        if (it.location_name) {{
          const lc = document.createElement("span");
          lc.className = "chip-loc";
          lc.textContent = it.location_name;
          thumbWrap.appendChild(lc);
        }}
        if (it.user_modified) {{
          const ec = document.createElement("span");
          ec.className = "chip-edited";
          ec.textContent = "Düzenlendi";
          thumbWrap.appendChild(ec);
        }}
        thumbWrap.onclick = () => openLightbox(it, grp.items, itemPos);

        const body = document.createElement("div");
        body.className = "card-body";
        const sum = document.createElement("div");
        sum.className = "card-summary";
        sum.textContent = it.visual_summary || it.file_name || it.media_key;
        const rsn = document.createElement("div");
        rsn.className = "card-reason";
        rsn.textContent = it.reason || "";

        const selAlbum = buildAlbumSelect(
          it.target_album_title || "",
          writable ? "Albüm değiştir..." : "Albüme ata...",
          (targetTitle) => {{
            pushUndoSnapshot();
            assignItemToAlbum(it, targetTitle);
            showToast(`Kare "${{targetTitle}}" albümüne taşındı`);
            renderGroups();
          }}
        );

        const ftr = document.createElement("div");
        ftr.className = "card-footer";
        if (writable) {{
          const lbl = document.createElement("label");
          const cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = it.included;
          cb.onchange = () => {{
            pushUndoSnapshot();
            it.included = cb.checked;
            card.classList.toggle("excluded", !it.included);
            refreshGroupCount();
            updateStats();
          }};
          lbl.append(cb, "Ekle");
          ftr.appendChild(lbl);
        }} else {{
          const st = document.createElement("span");
          st.style.color = "var(--muted)";
          st.textContent = TYPE_LABELS[it.action_type] || it.action_type;
          ftr.appendChild(st);
        }}

        const a = document.createElement("a");
        a.href = it.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = "Aç ↗";
        ftr.appendChild(a);

        body.append(sum, rsn, selAlbum, ftr);
        card.append(thumbWrap, body);
        grid.appendChild(card);
      }});

      sec.appendChild(grid);

      if (grp.items.length > shown.length) {{
        const remaining = grp.items.length - shown.length;
        const bar = document.createElement("div");
        bar.className = "group-more-bar";
        const btnMore = document.createElement("button");
        btnMore.type = "button";
        btnMore.className = "btn";
        btnMore.textContent = `Daha fazla göster (+${{Math.min(PAGE_SIZE, remaining)}}) — kalan ${{remaining}}`;
        btnMore.onclick = () => {{
          groupVisibleLimits.set(grp.key, shown.length + PAGE_SIZE);
          renderGroups();
        }};
        const btnAllItems = document.createElement("button");
        btnAllItems.type = "button";
        btnAllItems.className = "btn";
        btnAllItems.textContent = `Tümünü Göster (${{grp.items.length}})`;
        btnAllItems.onclick = () => {{
          groupVisibleLimits.set(grp.key, grp.items.length);
          renderGroups();
        }};
        bar.append(btnMore, btnAllItems);
        sec.appendChild(bar);
      }}
    }}

    container.appendChild(sec);
  }}
}}

function renderLightboxCurrent() {{
  if (lbIndex < 0 || lbIndex >= lbGroupItems.length) return;
  const it = lbGroupItems[lbIndex];
  const img = document.getElementById("lb-img");
  img.src = it.img_src || "";
  img.style.display = it.img_src ? "block" : "none";
  document.getElementById("lb-link").href = it.url;
  document.getElementById("lb-counter").textContent = `${{lbIndex + 1}} / ${{lbGroupItems.length}}`;
  document.getElementById("lb-prev").disabled = lbIndex <= 0;
  document.getElementById("lb-next").disabled = lbIndex >= lbGroupItems.length - 1;

  const meta = document.getElementById("lb-meta");
  meta.textContent = "";
  const lines = [
    ["Hedef Albüm", it.target_album_title || "-"],
    ["Durum / Arketip", [TYPE_LABELS[it.action_type] || it.action_type, ARCHETYPE_LABELS[it.archetype] || ""].filter(Boolean).join(" · ")],
    ["Görsel Özeti", it.visual_summary || "-"],
    ["Dosya / Konum", [it.file_name, it.location_name].filter(Boolean).join(" · ") || "-"],
    ["Neden", it.reason || "-"],
    ["Media Key", it.media_key]
  ];
  for (const [k, v] of lines) {{
    const p = document.createElement("p");
    const strong = document.createElement("strong");
    strong.style.color = "var(--text)";
    strong.textContent = k + ": ";
    p.append(strong, v);
    meta.appendChild(p);
  }}

  const qa = document.getElementById("lb-quick-actions");
  qa.textContent = "";
  const writable = isWritableType(it.action_type);
  if (writable) {{
    const lbl = document.createElement("label");
    lbl.style.display = "inline-flex";
    lbl.style.alignItems = "center";
    lbl.style.gap = "6px";
    lbl.style.cursor = "pointer";
    lbl.style.fontSize = "0.84rem";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = it.included;
    cb.onchange = () => {{
      pushUndoSnapshot();
      it.included = cb.checked;
      renderGroups();
      showToast(it.included ? "Kare plana dahil edildi" : "Kare plandan çıkarıldı");
    }};
    lbl.append(cb, "Plana Dahil Et (Boşluk)");
    qa.appendChild(lbl);
  }}
  const sel = buildAlbumSelect(
    it.target_album_title || "",
    writable ? "Albüm değiştir..." : "Albüme ata...",
    (targetTitle) => {{
      pushUndoSnapshot();
      assignItemToAlbum(it, targetTitle);
      renderGroups();
      renderLightboxCurrent();
      showToast(`Kare "${{targetTitle}}" albümüne atandı`);
    }}
  );
  qa.appendChild(sel);
}}

function openLightbox(it, groupItems, indexInGroup) {{
  lbGroupItems = groupItems || [it];
  lbIndex = typeof indexInGroup === "number" ? indexInGroup : 0;
  renderLightboxCurrent();
  document.getElementById("lightbox").classList.add("open");
}}

document.getElementById("lb-prev").onclick = () => {{
  if (lbIndex > 0) {{
    lbIndex--;
    renderLightboxCurrent();
  }}
}};
document.getElementById("lb-next").onclick = () => {{
  if (lbIndex < lbGroupItems.length - 1) {{
    lbIndex++;
    renderLightboxCurrent();
  }}
}};
document.getElementById("lb-close").onclick = () => {{
  document.getElementById("lightbox").classList.remove("open");
}};
document.getElementById("lightbox").onclick = (e) => {{
  if (e.target.id === "lightbox") e.target.classList.remove("open");
}};

document.addEventListener("keydown", (e) => {{
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  const lbOpen = document.getElementById("lightbox").classList.contains("open");
  if (e.key === "Escape" && lbOpen) {{
    document.getElementById("lightbox").classList.remove("open");
    return;
  }}
  if (inInput) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {{
    e.preventDefault();
    undoLastAction();
    return;
  }}
  if (!lbOpen) return;
  if (e.key === "ArrowLeft" && lbIndex > 0) {{
    e.preventDefault();
    lbIndex--;
    renderLightboxCurrent();
  }} else if (e.key === "ArrowRight" && lbIndex < lbGroupItems.length - 1) {{
    e.preventDefault();
    lbIndex++;
    renderLightboxCurrent();
  }} else if (e.key === " ") {{
    const it = lbGroupItems[lbIndex];
    if (it && isWritableType(it.action_type)) {{
      e.preventDefault();
      pushUndoSnapshot();
      it.included = !it.included;
      renderGroups();
      renderLightboxCurrent();
      showToast(it.included ? "Kare plana dahil edildi" : "Kare plandan çıkarıldı");
    }}
  }}
}});

document.getElementById("undo-btn").onclick = undoLastAction;

document.getElementById("sidebar-toggle").onclick = () => {{
  document.getElementById("album-sidebar").classList.toggle("hidden");
}};

document.getElementById("collapse-all-btn").onclick = () => {{
  for (const grp of lastRenderedGroups) collapsedGroups.add(grp.key);
  renderGroups();
}};
document.getElementById("expand-all-btn").onclick = () => {{
  collapsedGroups.clear();
  renderGroups();
}};

document.getElementById("search-input").addEventListener("input", (e) => {{
  searchQuery = e.target.value.trim();
  renderGroups();
}});

document.getElementById("sort-select").addEventListener("change", (e) => {{
  sortMode = e.target.value;
  renderGroups();
}});

document.getElementById("density-select").addEventListener("change", (e) => {{
  document.documentElement.style.setProperty("--card-min", e.target.value + "px");
}});

document.getElementById("filter-buttons").addEventListener("click", (e) => {{
  const btn = e.target.closest("button[data-filter]");
  if (!btn) return;
  activeFilter = btn.dataset.filter;
  for (const b of document.querySelectorAll("#filter-buttons button")) {{
    b.classList.toggle("active", b === btn);
  }}
  renderGroups();
}});

document.getElementById("archetype-buttons").addEventListener("click", (e) => {{
  const btn = e.target.closest("button[data-archetype]");
  if (!btn) return;
  activeArchetype = btn.dataset.archetype;
  for (const b of document.querySelectorAll("#archetype-buttons button")) {{
    b.classList.toggle("active", b === btn);
  }}
  renderGroups();
}});

document.getElementById("toggle-modified").onclick = (e) => {{
  onlyModified = !onlyModified;
  e.currentTarget.classList.toggle("active", onlyModified);
  renderGroups();
}};

document.getElementById("toggle-excluded").onclick = (e) => {{
  onlyExcluded = !onlyExcluded;
  e.currentTarget.classList.toggle("active", onlyExcluded);
  renderGroups();
}};

window.addEventListener("scroll", () => {{
  document.getElementById("scroll-top-btn").classList.toggle("visible", window.scrollY > 400);
}});
document.getElementById("scroll-top-btn").onclick = () => {{
  window.scrollTo({{ top: 0, behavior: "smooth" }});
}};

window.addEventListener("beforeunload", (e) => {{
  if (hasUnsavedChanges) {{
    e.preventDefault();
    e.returnValue = "";
  }}
}});

document.getElementById("export-btn").onclick = () => {{
  const assignedKeys = new Set();
  const exportedActions = ITEMS.map((it) => {{
    if (isWritableType(it.action_type) && !it.included) {{
      return {{
        media_key: it.media_key,
        dedup_key: it.dedup_key,
        action_type: "skip",
        target_album_title: null,
        target_album_key: null,
        similarity_score: it.similarity_score,
        reason: "Önizlemede çıkarıldı",
        archetype: it.archetype || null
      }};
    }}
    if (isWritableType(it.action_type)) {{
      assignedKeys.add(it.media_key);
    }}
    return {{
      media_key: it.media_key,
      dedup_key: it.dedup_key,
      action_type: it.action_type,
      target_album_title: it.target_album_title,
      target_album_key: it.target_album_key,
      similarity_score: it.similarity_score,
      reason: it.reason,
      archetype: it.archetype || null
    }};
  }});
  const remainingUnassigned = UNASSIGNED_REVIEW.map((u) => {{
    const remKeys = (u.media_keys || []).filter(k => !assignedKeys.has(k));
    return {{
      cluster_id: u.cluster_id,
      suggested_title: u.suggested_title,
      photo_count: remKeys.length,
      best_candidate_album: u.best_candidate_album,
      best_similarity: u.best_similarity,
      archetype: u.archetype || null,
      media_keys: remKeys
    }};
  }}).filter(u => u.photo_count > 0);
  const outDoc = {{
    plan_run_id: PLAN_META.plan_run_id,
    generated_at: PLAN_META.generated_at,
    total_photos: exportedActions.length,
    actions: exportedActions,
    unassigned_review: remainingUnassigned
  }};
  const blob = new Blob([JSON.stringify(outDoc, null, 2)], {{ type: "application/json;charset=utf-8" }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "plan.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  hasUnsavedChanges = false;
  showToast("Güncel plan.json indirildi");
}};

renderGroups();
</script>
</body>
</html>
"""
    output_path.write_text(html_doc, encoding="utf-8")
    return output_path


def build_preview_from_plan_file(
    config: AppConfig,
    *,
    plan_path: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    """Load an existing plan.json and generate its interactive HTML preview."""
    config.ensure_directories()
    src_plan = plan_path or config.resolve_path(config.paths.plan_path)
    if not src_plan.exists():
        raise FileNotFoundError(
            f"Plan dosyası bulunamadı: {src_plan}. Lütfen önce 'plan' komutunu çalıştırın."
        )
    doc = PlanDocument.model_validate_json(src_plan.read_text(encoding="utf-8"))
    target_html = output_path or (
        src_plan.with_suffix(".html")
        if plan_path is not None
        else config.resolve_path(config.paths.plan_preview_path)
    )
    with Database(config.resolve_path(config.paths.db_path)) as db:
        return generate_plan_preview_html(doc, db, target_html)
