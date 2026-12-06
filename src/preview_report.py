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
            }
        )

    plan_meta_payload = {
        "plan_run_id": doc.plan_run_id,
        "generated_at": doc.generated_at,
        "total_photos": doc.total_photos,
    }
    unassigned_payload = [u.model_dump() for u in doc.unassigned_review]

    html_doc = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Google Photos AI Organizer — Görsel Plan Önizleme ({escape(doc.plan_run_id)})</title>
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
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.4;
  }}
  header.topbar {{
    position: sticky;
    top: 0;
    z-index: 40;
    background: rgba(14, 17, 23, 0.94);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--border);
    padding: 12px 20px;
  }}
  .topbar-row {{
    max-width: 1440px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }}
  .title-block h1 {{
    margin: 0;
    font-size: 1.05rem;
    font-weight: 600;
  }}
  .title-block .sub {{
    color: var(--muted);
    font-size: 0.8rem;
  }}
  .stats-pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .pill {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 4px 10px;
    font-size: 0.8rem;
  }}
  .pill b {{ color: var(--accent); }}
  .controls {{
    max-width: 1440px;
    margin: 10px auto 0;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  input.search {{
    flex: 1 1 240px;
    min-width: 200px;
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 0.88rem;
  }}
  .filter-group {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  button.btn {{
    background: var(--surface-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 0.82rem;
    cursor: pointer;
  }}
  button.btn:hover {{ border-color: var(--accent); }}
  button.btn.active {{
    background: var(--accent);
    color: #0b1016;
    border-color: var(--accent);
    font-weight: 600;
  }}
  button.btn.primary {{
    background: var(--green);
    color: #07140a;
    border-color: var(--green);
    font-weight: 600;
  }}
  button.btn.primary:hover {{ filter: brightness(1.08); }}
  main {{
    max-width: 1440px;
    margin: 18px auto 60px;
    padding: 0 20px;
  }}
  section.album-group {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 18px;
    overflow: hidden;
  }}
  .group-header {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: var(--surface-2);
    border-bottom: 1px solid var(--border);
  }}
  .group-title {{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .badge {{
    font-size: 0.72rem;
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
    gap: 6px;
    align-items: center;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
    gap: 12px;
    padding: 14px;
  }}
  .card {{
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transition: opacity 0.15s ease, border-color 0.15s ease;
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
  .chip-video, .chip-score {{
    position: absolute;
    font-size: 0.7rem;
    padding: 2px 6px;
    border-radius: 6px;
    background: rgba(14, 17, 23, 0.82);
    color: var(--text);
  }}
  .chip-video {{ top: 6px; left: 6px; color: var(--amber); }}
  .chip-score {{ top: 6px; right: 6px; }}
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
    border-top: 1px solid #1e242d;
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
  #lightbox {{
    position: fixed;
    inset: 0;
    background: rgba(5, 7, 11, 0.88);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 90;
    padding: 24px;
  }}
  #lightbox.open {{ display: flex; }}
  .lb-box {{
    max-width: 760px;
    width: 100%;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
  }}
  .lb-box img {{
    width: 100%;
    max-height: 62vh;
    object-fit: contain;
    background: #090b10;
    border-radius: 8px;
  }}
  .lb-meta {{
    margin-top: 10px;
    font-size: 0.86rem;
    color: var(--muted);
  }}
  .lb-meta p {{ margin: 4px 0; }}
  .empty-state {{
    text-align: center;
    color: var(--muted);
    padding: 40px 12px;
  }}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-row">
    <div class="title-block">
      <h1>Google Fotoğraflar AI Organizer — Görsel Plan Önizleme</h1>
      <div class="sub">Plan: <span id="meta-run-id"></span> · Tarih: <span id="meta-gen-at"></span> · Tarayıcıda değişiklik yapmaz (Dry-Run)</div>
    </div>
    <div class="stats-pills" id="stats-pills"></div>
    <button class="btn primary" id="export-btn" type="button">Güncel plan.json İndir</button>
  </div>
  <div class="controls">
    <input class="search" id="search-input" type="search" placeholder="Albüm adı, görsel özeti, dosya adı, neden veya media_key ara..." />
    <div class="filter-group" id="filter-buttons">
      <button class="btn active" data-filter="all" type="button">Tümü</button>
      <button class="btn" data-filter="add_to_existing" type="button">Mevcut Albüm</button>
      <button class="btn" data-filter="create_and_add" type="button">Yeni Albüm</button>
      <button class="btn" data-filter="noise_album" type="button">Gürültü</button>
      <button class="btn" data-filter="unassigned_review" type="button">İnceleme</button>
      <button class="btn" data-filter="skip" type="button">Atlanan</button>
    </div>
  </div>
</header>

<main id="main-container"></main>

<div id="lightbox" role="dialog" aria-modal="true">
  <div class="lb-box">
    <img id="lb-img" alt="Önizleme" />
    <div class="lb-meta" id="lb-meta"></div>
    <div style="margin-top: 12px; display: flex; justify-content: space-between; align-items: center;">
      <a id="lb-link" href="#" target="_blank" rel="noopener noreferrer" style="color: var(--accent);">Google Fotoğraflar'da Aç</a>
      <button class="btn" id="lb-close" type="button">Kapat (ESC)</button>
    </div>
  </div>
</div>

<script>
const PLAN_META = {_safe_json_for_script(plan_meta_payload)};
const UNASSIGNED_REVIEW = {_safe_json_for_script(unassigned_payload)};
const ITEMS = {_safe_json_for_script(items_payload)};

document.getElementById("meta-run-id").textContent = PLAN_META.plan_run_id;
document.getElementById("meta-gen-at").textContent = PLAN_META.generated_at;

let activeFilter = "all";
let searchQuery = "";

const TYPE_LABELS = {{
  add_to_existing: "Mevcut Albüme Ekle",
  create_and_add: "Yeni Çatı Albüm",
  noise_album: "Gürültü / Yardımcı",
  unassigned_review: "İnceleme Bekleyen",
  skip: "Atlanan"
}};

function updateStats() {{
  const pills = document.getElementById("stats-pills");
  pills.textContent = "";
  let writableIncluded = 0;
  let excludedCount = 0;
  let reviewCount = 0;
  for (const it of ITEMS) {{
    if (it.orig_writable) {{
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
    ["İnceleme", reviewCount]
  ];
  for (const [label, val] of defs) {{
    const span = document.createElement("span");
    span.className = "pill";
    const b = document.createElement("b");
    b.textContent = String(val);
    span.append(label + ": ", b);
    pills.appendChild(span);
  }}
}}

function matchesFilters(it) {{
  if (activeFilter !== "all" && it.action_type !== activeFilter) return false;
  if (!searchQuery) return true;
  const q = searchQuery.toLowerCase();
  const hay = [
    it.target_album_title || "",
    it.visual_summary || "",
    it.file_name || "",
    it.location_name || "",
    it.reason || "",
    it.media_key || ""
  ].join(" ").toLowerCase();
  return hay.includes(q);
}}

function renderGroups() {{
  updateStats();
  const container = document.getElementById("main-container");
  container.textContent = "";

  const visible = ITEMS.filter(matchesFilters);
  if (visible.length === 0) {{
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
      groupsMap.set(key, {{ action_type: it.action_type, title: gTitle, items: [] }});
    }}
    groupsMap.get(key).items.push(it);
  }}

  const groups = Array.from(groupsMap.values()).sort((a, b) => {{
    if (b.items.length !== a.items.length) return b.items.length - a.items.length;
    return a.title.localeCompare(b.title, "tr");
  }});

  for (const grp of groups) {{
    const sec = document.createElement("section");
    sec.className = "album-group";

    const hdr = document.createElement("div");
    hdr.className = "group-header";

    const titleBox = document.createElement("div");
    titleBox.className = "group-title";
    const badge = document.createElement("span");
    badge.className = "badge " + grp.action_type;
    badge.textContent = TYPE_LABELS[grp.action_type] || grp.action_type;
    const h2 = document.createElement("strong");
    h2.textContent = grp.title;
    const countSpan = document.createElement("span");
    countSpan.style.color = "var(--muted)";
    countSpan.style.fontSize = "0.84rem";
    const refreshGroupCount = () => {{
      if (grp.items[0].orig_writable) {{
        const sel = grp.items.filter(x => x.included).length;
        countSpan.textContent = `${{sel}} / ${{grp.items.length}} seçili`;
      }} else {{
        countSpan.textContent = `${{grp.items.length}} öğe`;
      }}
    }};
    refreshGroupCount();
    titleBox.append(badge, h2, countSpan);
    hdr.appendChild(titleBox);

    if (grp.items[0].orig_writable) {{
      const actBox = document.createElement("div");
      actBox.className = "group-actions";
      const btnAll = document.createElement("button");
      btnAll.className = "btn";
      btnAll.type = "button";
      btnAll.textContent = "Tümünü Seç";
      btnAll.onclick = () => {{
        for (const it of grp.items) it.included = true;
        renderGroups();
      }};
      const btnNone = document.createElement("button");
      btnNone.className = "btn";
      btnNone.type = "button";
      btnNone.textContent = "Tümünü Kaldır";
      btnNone.onclick = () => {{
        for (const it of grp.items) it.included = false;
        renderGroups();
      }};
      actBox.append(btnAll, btnNone);
      hdr.appendChild(actBox);
    }}

    const grid = document.createElement("div");
    grid.className = "grid";

    for (const it of grp.items) {{
      const card = document.createElement("article");
      card.className = "card" + (it.orig_writable && !it.included ? " excluded" : "");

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
      thumbWrap.onclick = () => openLightbox(it);

      const body = document.createElement("div");
      body.className = "card-body";
      const sum = document.createElement("div");
      sum.className = "card-summary";
      sum.textContent = it.visual_summary || it.file_name || it.media_key;
      const rsn = document.createElement("div");
      rsn.className = "card-reason";
      rsn.textContent = it.reason || "";

      const ftr = document.createElement("div");
      ftr.className = "card-footer";
      if (it.orig_writable) {{
        const lbl = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = it.included;
        cb.onchange = () => {{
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
        st.textContent = it.action_type;
        ftr.appendChild(st);
      }}

      const a = document.createElement("a");
      a.href = it.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = "Aç ↗";
      ftr.appendChild(a);

      body.append(sum, rsn, ftr);
      card.append(thumbWrap, body);
      grid.appendChild(card);
    }}

    sec.append(hdr, grid);
    container.appendChild(sec);
  }}
}}

function openLightbox(it) {{
  const lb = document.getElementById("lightbox");
  const img = document.getElementById("lb-img");
  img.src = it.img_src || "";
  img.style.display = it.img_src ? "block" : "none";
  document.getElementById("lb-link").href = it.url;

  const meta = document.getElementById("lb-meta");
  meta.textContent = "";
  const lines = [
    ["Hedef Albüm", it.target_album_title || "-"],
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
  lb.classList.add("open");
}}

document.getElementById("lb-close").onclick = () => {{
  document.getElementById("lightbox").classList.remove("open");
}};
document.getElementById("lightbox").onclick = (e) => {{
  if (e.target.id === "lightbox") e.target.classList.remove("open");
}};
document.addEventListener("keydown", (e) => {{
  if (e.key === "Escape") document.getElementById("lightbox").classList.remove("open");
}});

document.getElementById("search-input").addEventListener("input", (e) => {{
  searchQuery = e.target.value.trim();
  renderGroups();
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

document.getElementById("export-btn").onclick = () => {{
  const exportedActions = ITEMS.map((it) => {{
    if (it.orig_writable && !it.included) {{
      return {{
        media_key: it.media_key,
        dedup_key: it.dedup_key,
        action_type: "skip",
        target_album_title: null,
        target_album_key: null,
        similarity_score: it.similarity_score,
        reason: "Kullanıcı görsel önizlemede çıkardı"
      }};
    }}
    return {{
      media_key: it.media_key,
      dedup_key: it.dedup_key,
      action_type: it.action_type,
      target_album_title: it.target_album_title,
      target_album_key: it.target_album_key,
      similarity_score: it.similarity_score,
      reason: it.reason
    }};
  }});
  const outDoc = {{
    plan_run_id: PLAN_META.plan_run_id,
    generated_at: PLAN_META.generated_at,
    total_photos: exportedActions.length,
    actions: exportedActions,
    unassigned_review: UNASSIGNED_REVIEW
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
