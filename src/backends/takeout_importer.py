"""5-stage Google Takeout sidecar JSON matcher & read-only TakeoutBackend (WP-4.4)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from src.backends.base import AlbumRecordDTO, PhotoRecordDTO
from src.geo_intelligence import normalize_wgs84_coords
from src.metadata_utils import classify_media_source, parse_date_from_filename

_MEDIA_EXTS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif", ".bmp", ".dng", ".mp4", ".mov"}
)
_DUP_NUM_RE = re.compile(r"^(?P<base>.+?)\((?P<num>\d+)\)(?P<ext>\.[^.]+)$")
_EDITED_SUFFIX_RE = re.compile(r"-(?:edited|düzenlendi|duzenlendi|bearbeitet|modifie)$", re.IGNORECASE)


def _utf16_truncate(text: str, max_units: int) -> str:
    """Truncate a string to at most `max_units` UTF-16 code units (matching Google Takeout truncation)."""
    units = 0
    out: list[str] = []
    for ch in text:
        u = 2 if ord(ch) > 0xFFFF else 1
        if units + u > max_units:
            break
        out.append(ch)
        units += u
    return "".join(out)


def find_takeout_sidecar_json(media_path: Path) -> Path | None:
    """
    5-stage Google Takeout sidecar matcher (K-055):
    1. Exact `<name>.supplemental-metadata.json` / `<name>.json`
    2. 46-unit UTF-16 / 51-char truncated filename + `.supplemental-metadata.json` / `.json`
    3. Asymmetric duplicate numbering: `IMG(1).jpg` -> `IMG.jpg(1).json` / `IMG.jpg.supplemental-metadata(1).json`
    4. Edited copy stripping: `IMG-edited.jpg` -> `IMG.jpg.json` / `IMG.jpg.supplemental-metadata.json`
    5. Case-insensitive truncated prefix match within the same directory.
    """
    parent = media_path.parent
    name = media_path.name
    stem = media_path.stem
    ext = media_path.suffix

    # Stage 1: Exact sidecar names
    for sfx in (".supplemental-metadata.json", ".supplemental-meta.json", ".json"):
        cand = parent / f"{name}{sfx}"
        if cand.exists():
            return cand

    # Stage 2: 46 UTF-16 / 51 char truncation (Takeout long-filename quirk)
    for limit in (46, 47, 51):
        trunc = _utf16_truncate(name, limit)
        for sfx in (".supplemental-metadata.json", ".json"):
            cand = parent / f"{trunc}{sfx}"
            if cand.exists():
                return cand
        # Full JSON filename truncated to 51 chars including ".json"
        for base_sfx in (".supplemental-metadata", ""):
            full_trunc = _utf16_truncate(f"{name}{base_sfx}", 46)
            cand2 = parent / f"{full_trunc}.json"
            if cand2.exists():
                return cand2

    # Stage 3: Asymmetric duplicate counter IMG(1).jpg <-> IMG.jpg(1).json
    dup_m = _DUP_NUM_RE.match(name)
    if dup_m:
        base_name = f"{dup_m.group('base')}{dup_m.group('ext')}"
        num = dup_m.group("num")
        for pattern in (
            f"{base_name}({num}).json",
            f"{base_name}.supplemental-metadata({num}).json",
            f"{_utf16_truncate(base_name, 46)}({num}).json",
        ):
            cand = parent / pattern
            if cand.exists():
                return cand

    # Stage 4: Edited suffix stripping IMG-edited.jpg <-> IMG.jpg.json
    cleaned_stem = _EDITED_SUFFIX_RE.sub("", stem)
    if cleaned_stem != stem:
        un_edited = f"{cleaned_stem}{ext}"
        for sfx in (".supplemental-metadata.json", ".json"):
            cand = parent / f"{un_edited}{sfx}"
            if cand.exists():
                return cand

    # Stage 5: Case-insensitive stem prefix lookup in directory
    prefix_46 = _utf16_truncate(name, 46).casefold()
    stem_cf = cleaned_stem.casefold()
    try:
        for child in parent.iterdir():
            if child.suffix.lower() != ".json" or not child.is_file():
                continue
            cname_cf = child.name.casefold()
            if cname_cf.startswith(prefix_46) or (len(stem_cf) >= 6 and cname_cf.startswith(stem_cf + ext.casefold())):
                return child
    except OSError:
        return None
    return None


class TakeoutBackend:
    """Read-only PhotoReadBackend backed by an extracted Google Takeout directory."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir)

    def list_photos(self, *, limit: int | None = None) -> list[PhotoRecordDTO]:
        if not self.root_dir.exists():
            return []
        records: list[PhotoRecordDTO] = []
        for fp in sorted(self.root_dir.rglob("*")):
            if not fp.is_file() or fp.suffix.lower() not in _MEDIA_EXTS:
                continue
            taken_ms = parse_date_from_filename(fp.name)
            lat: float | None = None
            lon: float | None = None
            desc = ""

            sidecar = find_takeout_sidecar_json(fp)
            if sidecar is not None:
                try:
                    meta = json.loads(sidecar.read_text(encoding="utf-8"))
                    pt = (meta.get("photoTakenTime") or {}).get("timestamp")
                    if pt is not None and str(pt).isdigit():
                        taken_ms = int(pt) * 1000
                    norm = None
                    for geo_key in ("geoDataExif", "geoData"):
                        geo = meta.get(geo_key)
                        if isinstance(geo, dict):
                            norm = normalize_wgs84_coords(geo.get("latitude"), geo.get("longitude"))
                            if norm is not None:
                                break
                    if norm is not None:
                        lat, lon = norm
                    desc = str(meta.get("description") or "").strip()
                except Exception:
                    pass

            rel = fp.relative_to(self.root_dir).as_posix()
            mkey = "TK_" + hashlib.sha1(rel.encode("utf-8")).hexdigest()[:16]
            records.append(
                PhotoRecordDTO(
                    media_key=mkey,
                    file_name=fp.name,
                    local_path=str(fp),
                    taken_at_ms=taken_ms,
                    geo_lat=lat,
                    geo_lon=lon,
                    description=desc,
                    source_hint=classify_media_source(fp.name),
                )
            )
            if limit is not None and len(records) >= limit:
                break
        return records

    def list_albums(self) -> list[AlbumRecordDTO]:
        if not self.root_dir.exists():
            return []
        albums: list[AlbumRecordDTO] = []
        for sub in sorted(p for p in self.root_dir.iterdir() if p.is_dir()):
            cnt = sum(1 for f in sub.iterdir() if f.is_file() and f.suffix.lower() in _MEDIA_EXTS)
            if cnt > 0:
                albums.append(
                    AlbumRecordDTO(
                        album_key="TKA_" + hashlib.sha1(sub.name.encode("utf-8")).hexdigest()[:12],
                        title=sub.name,
                        item_count=cnt,
                        is_shared=False,
                    )
                )
        return albums
