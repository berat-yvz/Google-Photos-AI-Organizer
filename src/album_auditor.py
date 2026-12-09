"""Offline existing-album auditor: detects frozen/noise albums and sprawling/overlapping album groups."""

from __future__ import annotations

import re
import shutil
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.config import AppConfig
from src.database import Database
from src.embeddings import apply_abtt
from src.safety import explain_existing_album_eligibility, is_noise_album_title

console = Console()

_TR_FOLD_MAP = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "İ": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
    }
)
_GENERIC_ALBUM_STOPWORDS = frozenset(
    {
        "ve",
        "ile",
        "icin",
        "bir",
        "de",
        "da",
        "the",
        "and",
        "of",
        "in",
        "to",
        "gezisi",
        "gezi",
        "anilari",
        "anilar",
        "secmeler",
        "albumu",
        "album",
        "arsivi",
        "arsiv",
        "vlog",
        "gunu",
        "gunleri",
        "haftasi",
        "etkinligi",
        "etkinlikleri",
        "calismalari",
        "calisma",
        "bulusmasi",
        "bulusma",
        "etkinlik",
        "guys",
        "girls",
        "friends",
        "sehir",
        "city",
        "park",
        "parklar",
        "sahil",
        "merkezi",
        "trip",
        "memories",
        "photos",
        "fotolar",
        "fotograflar",
        "kar",
        "altinda",
        "bahar",
        "yaz",
        "kis",
        "sonbahar",
        "ilkbahar",
        "aksam",
        "sabah",
    }
)


def _fold_ascii(text: str) -> str:
    folded = (text or "").translate(_TR_FOLD_MAP).lower()
    decomposed = unicodedata.normalize("NFKD", folded)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _meaningful_tokens(title: str) -> list[str]:
    ascii_text = _fold_ascii(title)
    raw_tokens = re.findall(r"[a-z0-9]{2,}", ascii_text)
    return [tok for tok in raw_tokens if tok not in _GENERIC_ALBUM_STOPWORDS]


def _tokens_match(tok_a: str, tok_b: str) -> bool:
    if tok_a == tok_b:
        return True
    if min(len(tok_a), len(tok_b)) >= 4:
        if tok_a.startswith(tok_b[:4]) and tok_b.startswith(tok_a[:4]):
            return True
        if SequenceMatcher(None, tok_a, tok_b).ratio() >= 0.82:
            return True
    return False


def _titles_overlap(title_a: str, title_b: str) -> tuple[bool, str | None]:
    norm_a = _fold_ascii(title_a).strip()
    norm_b = _fold_ascii(title_b).strip()
    if norm_a and norm_a == norm_b:
        return True, "Birebir aynı başlık"

    tokens_a = _meaningful_tokens(title_a)
    tokens_b = _meaningful_tokens(title_b)
    if not tokens_a or not tokens_b:
        return False, None

    matched_tokens: list[str] = []
    for ta in tokens_a:
        if any(_tokens_match(ta, tb) for tb in tokens_b):
            matched_tokens.append(ta)

    if not matched_tokens:
        return False, None

    # Require either >= 2 matching tokens, or 1 token when the shorter title only has 1 core token
    # (e.g. "Bosnia" vs "Bosna Hersek Gezisi ...", "viyana vlog" vs "Viyana Secmeler").
    min_len = min(len(tokens_a), len(tokens_b))
    if len(matched_tokens) >= 2 or (len(matched_tokens) == 1 and min_len == 1):
        return True, f"Ortak kök: {', '.join(dict.fromkeys(matched_tokens))}"
    return False, None


def _unpack_norm_centroid(blob: bytes | None) -> np.ndarray | None:
    if not blob:
        return None
    vec = np.frombuffer(blob, dtype=np.float32)
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-12:
        return None
    return (vec / norm).astype(np.float32)


def audit_existing_albums(
    config: AppConfig,
    *,
    vector_similarity_threshold: float = 0.65,
) -> dict[str, Any]:
    """Audit synced albums in SQLite for eligibility, noise isolation, and sprawl/duplicates."""
    db_path = config.resolve_path(config.paths.db_path)
    with Database(db_path) as db:
        db.recompute_album_eligibility(
            exclude_dated=config.albums.exclude_dated_existing_albums,
            exclude_catchall=config.albums.exclude_catchall_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )
        rows = db.get_all_albums_for_audit()

    living_albums: list[dict[str, Any]] = []
    noise_albums: list[dict[str, Any]] = []
    frozen_albums: list[dict[str, Any]] = []
    shared_albums: list[dict[str, Any]] = []

    for row in rows:
        title = str(row["title"])
        item_count = int(row["item_count"] or 0)
        is_shared = bool(row["is_shared"])
        source = str(row["source"] or "existing")
        eligible, reason = explain_existing_album_eligibility(
            title,
            exclude_dated=config.albums.exclude_dated_existing_albums,
            exclude_catchall=config.albums.exclude_catchall_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            source=source,
            item_count=item_count,
            start_ts_ms=row["start_ts_ms"],
            end_ts_ms=row["end_ts_ms"],
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )
        entry = {
            "album_media_key": str(row["album_media_key"]),
            "title": title,
            "item_count": item_count,
            "is_shared": is_shared,
            "source": source,
            "eligible": eligible,
            "reason": reason,
            "centroid": _unpack_norm_centroid(row["centroid_blob"]),
        }
        if is_shared:
            shared_albums.append(entry)
        elif is_noise_album_title(title):
            noise_albums.append(entry)
        elif eligible:
            living_albums.append(entry)
        else:
            frozen_albums.append(entry)

    # Detect overlapping / sprawling owned non-noise albums
    owned_thematic = [a for a in (living_albums + frozen_albums) if not a["is_shared"]]
    n = len(owned_thematic)

    # Apply ABTT mean-centering + top-PC removal across album centroids to remove anisotropy cone
    abtt_centroids: dict[int, np.ndarray] = {}
    centroid_indices = [idx for idx, a in enumerate(owned_thematic) if a["centroid"] is not None]
    if len(centroid_indices) >= 6:
        shapes = {owned_thematic[idx]["centroid"].shape for idx in centroid_indices}
        if len(shapes) == 1:
            mat = np.stack([owned_thematic[idx]["centroid"] for idx in centroid_indices])
            abtt_mat, _ = apply_abtt(mat, n_components=config.clustering.abtt_top_components)
            for pos, orig_idx in enumerate(centroid_indices):
                abtt_centroids[orig_idx] = abtt_mat[pos]

    parent = list(range(n))
    edge_reasons: dict[tuple[int, int], str] = {}

    def _find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: int, b: int) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            alb_i = owned_thematic[i]
            alb_j = owned_thematic[j]
            matched, why = _titles_overlap(alb_i["title"], alb_j["title"])
            if not matched and i in abtt_centroids and j in abtt_centroids:
                sim = float(np.dot(abtt_centroids[i], abtt_centroids[j]))
                if sim >= vector_similarity_threshold:
                    matched = True
                    why = f"ABTT vektör benzerliği ({sim:.2f})"
            if matched and why:
                _union(i, j)
                edge_reasons[(i, j)] = why

    components: dict[int, list[int]] = {}
    for idx in range(n):
        components.setdefault(_find(idx), []).append(idx)

    overlap_groups: list[dict[str, Any]] = []
    suggested_canonical_map: dict[str, str] = {}
    suggested_blocklist: list[str] = []

    for idxs in components.values():
        if len(idxs) < 2:
            continue
        members = sorted(
            (owned_thematic[idx] for idx in idxs),
            key=lambda a: (not a["eligible"], -a["item_count"], a["title"].lower()),
        )
        canonical = members[0]
        reasons = sorted(
            {
                edge_reasons[(min(a, b), max(a, b))]
                for a_pos, a in enumerate(idxs)
                for b in idxs[a_pos + 1 :]
                if (min(a, b), max(a, b)) in edge_reasons
            }
        )
        duplicates = [m for m in members[1:]]
        if canonical["eligible"]:
            for dup in duplicates:
                if dup["title"] != canonical["title"]:
                    suggested_canonical_map[dup["title"]] = canonical["title"]
                if dup["eligible"] and dup["title"] != canonical["title"]:
                    suggested_blocklist.append(dup["title"])

        overlap_groups.append(
            {
                "canonical_title": canonical["title"],
                "canonical_count": canonical["item_count"],
                "reason": " · ".join(reasons) or "Başlık/içerik örtüşmesi",
                "members": [
                    {
                        "title": m["title"],
                        "item_count": m["item_count"],
                        "eligible": m["eligible"],
                    }
                    for m in members
                ],
            }
        )

    overlap_groups.sort(key=lambda g: (-len(g["members"]), -g["canonical_count"]))

    return {
        "total_albums": len(rows),
        "living_albums": [{k: v for k, v in a.items() if k != "centroid"} for a in living_albums],
        "noise_albums": [{k: v for k, v in a.items() if k != "centroid"} for a in noise_albums],
        "frozen_albums": [{k: v for k, v in a.items() if k != "centroid"} for a in frozen_albums],
        "shared_albums": [{k: v for k, v in a.items() if k != "centroid"} for a in shared_albums],
        "overlap_groups": overlap_groups,
        "suggested_canonical_map": suggested_canonical_map,
        "suggested_blocklist": list(dict.fromkeys(suggested_blocklist)),
    }


def apply_audit_suggestions_to_config(
    report: dict[str, Any],
    *,
    config_path: Path,
) -> tuple[Path | None, int, int]:
    """Merge suggested blocklist and canonical album mappings into config.yaml with a .bak backup."""
    suggested_bl = list(report.get("suggested_blocklist") or [])
    suggested_canon = dict(report.get("suggested_canonical_map") or {})
    if not suggested_bl and not suggested_canon:
        return None, 0, 0

    target = Path(config_path)
    backup_path: Path | None = None
    if target.exists():
        backup_path = Path(f"{target}.bak")
        shutil.copy2(target, backup_path)
        raw_cfg = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    else:
        raw_cfg = {}

    albums_sec = raw_cfg.setdefault("albums", {})
    if not isinstance(albums_sec, dict):
        albums_sec = {}
        raw_cfg["albums"] = albums_sec

    existing_bl = [str(x) for x in (albums_sec.get("blocklist_existing_albums") or []) if str(x)]
    merged_bl = list(dict.fromkeys([*existing_bl, *suggested_bl]))
    added_bl_count = len(merged_bl) - len(existing_bl)
    albums_sec["blocklist_existing_albums"] = merged_bl

    existing_canon = {
        str(k): str(v)
        for k, v in (albums_sec.get("canonical_album_map") or {}).items()
    }
    before_canon = len(existing_canon)
    existing_canon.update(suggested_canon)
    added_canon_count = len(existing_canon) - before_canon
    albums_sec["canonical_album_map"] = existing_canon

    target.write_text(
        yaml.safe_dump(raw_cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return backup_path, added_bl_count, added_canon_count


def run_audit_albums(
    config: AppConfig,
    *,
    apply_to_config: bool = False,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Run offline album audit, render Rich summary + hints, and optionally merge suggestions into config.yaml."""
    config.ensure_directories()
    report = audit_existing_albums(config)

    summary = Table(title="Albüm Denetimi (Çevrimdışı)")
    summary.add_column("Kategori", style="cyan")
    summary.add_column("Adet", style="bold green", justify="right")
    summary.add_row("Toplam Albüm", str(report["total_albums"]))
    summary.add_row("Aktif Tematik Albüm (Hedef)", str(len(report["living_albums"])))
    summary.add_row("Yardımcı / Gürültü Albümü (İzole)", str(len(report["noise_albums"])))
    summary.add_row("Dondurulmuş / Salt-Okunur Albüm", str(len(report["frozen_albums"])))
    summary.add_row("Paylaşılan Albüm (Salt-Okunur)", str(len(report["shared_albums"])))
    summary.add_row("Örtüşen / Benzer Albüm Grubu", str(len(report["overlap_groups"])))
    console.print(summary)

    if report["frozen_albums"]:
        frozen_tbl = Table(title="Dondurulmuş Albümler ve Nedenleri")
        frozen_tbl.add_column("Albüm Başlığı", style="yellow")
        frozen_tbl.add_column("Öğe", justify="right")
        frozen_tbl.add_column("Neden", style="white")
        for alb in report["frozen_albums"][:25]:
            frozen_tbl.add_row(alb["title"], str(alb["item_count"]), alb["reason"])
        console.print(frozen_tbl)

    if report["overlap_groups"]:
        ov_tbl = Table(title="Örtüşen / Benzer Albüm Grupları")
        ov_tbl.add_column("Önerilen Ana Albüm", style="green")
        ov_tbl.add_column("Gruptaki Albümler", style="cyan")
        ov_tbl.add_column("Neden", style="magenta")
        for grp in report["overlap_groups"]:
            members_str = ", ".join(
                f"{m['title']} ({m['item_count']})" for m in grp["members"]
            )
            ov_tbl.add_row(grp["canonical_title"], members_str, grp["reason"])
        console.print(ov_tbl)

        yaml_snippet = yaml.safe_dump(
            {
                "albums": {
                    "blocklist_existing_albums": report["suggested_blocklist"],
                    "canonical_album_map": report["suggested_canonical_map"],
                }
            },
            allow_unicode=True,
            sort_keys=False,
        )
        console.print(
            Panel(
                yaml_snippet.strip(),
                title="config.yaml Birleştirme Önerisi",
                border_style="cyan",
            )
        )
        if apply_to_config:
            target_cfg = config_path or Path("config.yaml")
            bak, added_bl, added_canon = apply_audit_suggestions_to_config(
                report, config_path=target_cfg
            )
            console.print(
                f"[bold green]Öneriler '{target_cfg}' dosyasına uygulandı[/bold green] "
                f"(+{added_bl} blocklist, +{added_canon} canonical_album_map"
                + (f" · yedek: {bak}" if bak else "")
                + ")."
            )
    else:
        console.print("[green]Örtüşen veya parçalanmış albüm grubu bulunamadı.[/green]")

    return report
