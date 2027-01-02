"""Read-only local sources. Persist only derived JPEGs and catalog metadata."""

from __future__ import annotations

import hashlib
import io
import subprocess
from pathlib import Path

import imagehash
from PIL import Image, ImageOps

from src.atomic_io import PipelineLock, atomic_write_bytes
from src.backends.local_fs import LocalFsBackend
from src.backends.takeout_importer import TakeoutBackend
from src.config import AppConfig
from src.database import Database
from src.vector_index import auto_update, frame_paths
from src.video_keyframes import compose_2x2_keyframe_grid, extract_video_keyframes_ffmpeg


def _thumbnail(path: Path, video: bool, destinations=()) -> Image.Image:
    if video:
        frames = extract_video_keyframes_ffmpeg(path)
        if not frames:
            raise ValueError("No video frames")
        if len(frames) != 4:
            raise ValueError("Incomplete video")
        for dest, frame in zip(destinations, frames, strict=False):
            data = io.BytesIO()
            frame.convert("RGB").save(data, "JPEG", quality=90, exif=b"")
            atomic_write_bytes(dest, data.getvalue())
        return compose_2x2_keyframe_grid(frames)
    with Image.open(path) as image:
        image.thumbnail((512, 512))
        return ImageOps.exif_transpose(image).convert("RGB")


def import_library(
    config: AppConfig, backend: str, root: Path, limit: int | None, skip_videos: bool | None
) -> dict[str, int]:
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected a directory")
    adapter = {"local": LocalFsBackend, "takeout": TakeoutBackend}[backend](root)
    skip = config.vision.skip_videos if skip_videos is None else skip_videos
    config.ensure_directories()
    cache = config.resolve_path(config.paths.thumbnails_dir).resolve()
    database = config.resolve_path(config.paths.db_path)
    stats = {"imported": 0, "skipped": 0, "errors": 0}
    touched = set()
    with PipelineLock(database.parent / ".pipeline.lock", phase="import"), Database(database) as db:
        for item in adapter.list_photos():
            if limit is not None and stats["imported"] >= limit:
                break
            path = Path(item.local_path or "").resolve()
            video = path.suffix.lower() in {".mov", ".mp4"}
            if not path.is_relative_to(root) or path.is_relative_to(cache) or (skip and video):
                stats["skipped"] += 1
                continue
            digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()
            key = f"{backend}:{digest}"
            target = cache / f"{backend}_{digest}.jpg"
            stamp = cache / f"{backend}_{digest}.stamp"
            stat = path.stat()
            version = f"{stat.st_size}:{stat.st_mtime_ns}".encode()
            frames = frame_paths(database.parent, key) if video else []
            touched.add(key)
            known = db.conn.execute("SELECT 1 FROM photos WHERE media_key=?", (key,)).fetchone()
            if (
                known
                and target.exists()
                and stamp.is_file()
                and stamp.read_bytes() == version
                and all(p.is_file() for p in frames)
            ):
                stats["skipped"] += 1
                continue
            try:
                image = _thumbnail(path, video, frames)
                buf = io.BytesIO()
                image.save(buf, format="JPEG", quality=88, exif=b"")
                fingerprint = str(imagehash.dhash(image))
                atomic_write_bytes(target, buf.getvalue())
                atomic_write_bytes(stamp, version)
            except (OSError, ValueError, subprocess.SubprocessError, Image.DecompressionBombError):
                stats["errors"] += 1
                continue
            with db.conn:
                db.conn.execute(
                    """
                    INSERT INTO photos (media_key, dedup_key, url, thumbnail_url, file_name, description,
                        taken_at_ms, geo_lat, geo_lon, source_hint, is_video, thumb_path, phash)
                    VALUES (?, ?, '', '', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(media_key) DO UPDATE SET thumb_path=excluded.thumb_path, phash=excluded.phash
                """,
                    (
                        key,
                        key,
                        item.file_name,
                        item.description,
                        item.taken_at_ms,
                        item.geo_lat,
                        item.geo_lon,
                        item.source_hint,
                        int(video),
                        str(target),
                        fingerprint,
                    ),
                )
            stats["imported"] += 1
    index = auto_update(config, touched)
    if index:
        stats.update({f"index_{k}": v for k, v in index.items()})
    return stats
