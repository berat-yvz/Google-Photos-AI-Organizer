"""Read-only Local Filesystem / NAS PhotoReadBackend adapter (WP-4.4)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from src.backends.base import AlbumRecordDTO, PhotoRecordDTO
from src.metadata_utils import classify_media_source, parse_date_from_filename

_IMAGE_EXTS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".dng", ".mp4", ".mov"})


class LocalFsBackend:
    """Read-only PhotoReadBackend scanning a local folder or mounted NAS directory."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir)

    def list_photos(self, *, limit: int | None = None) -> list[PhotoRecordDTO]:
        if not self.root_dir.exists():
            return []
        out: list[PhotoRecordDTO] = []
        for fp in sorted(self.root_dir.rglob("*")):
            if not fp.is_file() or fp.suffix.lower() not in _IMAGE_EXTS:
                continue
            rel = fp.relative_to(self.root_dir).as_posix()
            mkey = "FS_" + hashlib.sha1(rel.encode("utf-8")).hexdigest()[:16]
            out.append(
                PhotoRecordDTO(
                    media_key=mkey,
                    file_name=fp.name,
                    local_path=str(fp),
                    taken_at_ms=parse_date_from_filename(fp.name),
                    source_hint=classify_media_source(fp.name),
                )
            )
            if limit is not None and len(out) >= limit:
                break
        return out

    def list_albums(self) -> list[AlbumRecordDTO]:
        if not self.root_dir.exists():
            return []
        albums: list[AlbumRecordDTO] = []
        for sub in sorted(p for p in self.root_dir.iterdir() if p.is_dir()):
            cnt = sum(1 for f in sub.iterdir() if f.is_file() and f.suffix.lower() in _IMAGE_EXTS)
            if cnt > 0:
                albums.append(
                    AlbumRecordDTO(
                        album_key="FSA_" + hashlib.sha1(sub.name.encode("utf-8")).hexdigest()[:12],
                        title=sub.name,
                        item_count=cnt,
                        is_shared=False,
                    )
                )
        return albums
