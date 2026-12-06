"""SQLite WAL state management and resumable checkpoint layer."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

from src.models import RpcAlbum, RpcAlbumItem, RpcBulkMediaInfo, RpcLibraryItem

_PROTECTED_RE_SCAN_STATUSES = ("analyzed", "planned", "organized")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS albums (
    album_media_key TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    item_count INTEGER DEFAULT 0,
    is_shared INTEGER NOT NULL DEFAULT 0,
    auth_key TEXT,
    source TEXT NOT NULL DEFAULT 'existing',
    description_enriched TEXT,
    centroid_blob BLOB,
    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS album_photos (
    album_media_key TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    album_item_media_key TEXT,
    thumb_url TEXT,
    is_sample INTEGER NOT NULL DEFAULT 0,
    sample_thumb_path TEXT,
    PRIMARY KEY (album_media_key, dedup_key)
);

CREATE INDEX IF NOT EXISTS idx_album_photos_dedup_key
    ON album_photos(dedup_key);

CREATE TABLE IF NOT EXISTS photos (
    media_key TEXT PRIMARY KEY,
    dedup_key TEXT NOT NULL,
    url TEXT NOT NULL,
    thumbnail_url TEXT NOT NULL,
    thumb_path TEXT,
    phash TEXT,
    burst_group_id TEXT,
    is_burst_rep INTEGER NOT NULL DEFAULT 1,
    file_name TEXT,
    description TEXT,
    location_name TEXT,
    res_width INTEGER,
    res_height INTEGER,
    is_video INTEGER NOT NULL DEFAULT 0,
    is_archived INTEGER NOT NULL DEFAULT 0,
    is_owned INTEGER NOT NULL DEFAULT 1,
    in_existing_album INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT,
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_photos_dedup_key ON photos(dedup_key);
CREATE INDEX IF NOT EXISTS idx_photos_status ON photos(status);
CREATE INDEX IF NOT EXISTS idx_photos_burst_group ON photos(burst_group_id);

CREATE TABLE IF NOT EXISTS vision_analyses (
    media_key TEXT PRIMARY KEY REFERENCES photos(media_key),
    visual_summary TEXT NOT NULL,
    theme TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    suggested_album TEXT NOT NULL,
    matched_existing_album TEXT,
    is_noise INTEGER NOT NULL DEFAULT 0,
    noise_type TEXT NOT NULL DEFAULT 'none',
    confidence REAL NOT NULL,
    embedding_blob BLOB,
    model_used TEXT,
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS plan_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_run_id TEXT NOT NULL,
    media_key TEXT UNIQUE NOT NULL REFERENCES photos(media_key),
    action_type TEXT NOT NULL,
    target_album_title TEXT,
    target_album_key TEXT,
    similarity_score REAL,
    execution_status TEXT NOT NULL DEFAULT 'pending',
    executed_at TIMESTAMP,
    error_log TEXT
);

CREATE TABLE IF NOT EXISTS scan_state (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    """Thread-safe SQLite WAL repository for pipeline state."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA foreign_keys=ON;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def upsert_albums(self, albums: Iterable[RpcAlbum]) -> int:
        rows = [
            (
                a.album_media_key,
                a.title,
                a.url,
                a.item_count,
                1 if a.is_shared else 0,
                a.auth_key,
            )
            for a in albums
        ]
        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """
                INSERT INTO albums (
                    album_media_key, title, url, item_count, is_shared, auth_key, source, last_synced_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'existing', CURRENT_TIMESTAMP)
                ON CONFLICT(album_media_key) DO UPDATE SET
                    title = excluded.title,
                    url = excluded.url,
                    item_count = excluded.item_count,
                    is_shared = excluded.is_shared,
                    auth_key = COALESCE(excluded.auth_key, albums.auth_key),
                    last_synced_at = CURRENT_TIMESTAMP
                """,
                rows,
            )
        return len(rows)

    def replace_album_photos(
        self,
        album_media_key: str,
        items: list[RpcAlbumItem],
        sample_dedup_keys: set[str] | None = None,
        sample_paths: dict[str, str] | None = None,
    ) -> int:
        sample_set = sample_dedup_keys or set()
        paths_map = sample_paths or {}
        rows = [
            (
                album_media_key,
                item.dedup_key,
                item.album_item_media_key,
                item.thumb_url,
                1 if item.dedup_key in sample_set else 0,
                paths_map.get(item.dedup_key),
            )
            for item in items
            if item.dedup_key
        ]
        with self.conn:
            self.conn.execute(
                "DELETE FROM album_photos WHERE album_media_key = ?",
                (album_media_key,),
            )
            if rows:
                self.conn.executemany(
                    """
                    INSERT OR REPLACE INTO album_photos (
                        album_media_key, dedup_key, album_item_media_key, thumb_url, is_sample, sample_thumb_path
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
        return len(rows)

    def update_album_sample_paths(self, album_media_key: str, sample_paths: dict[str, str]) -> None:
        if not sample_paths:
            return
        rows = [(path, album_media_key, dedup_key) for dedup_key, path in sample_paths.items()]
        with self.conn:
            self.conn.executemany(
                """
                UPDATE album_photos
                SET is_sample = 1, sample_thumb_path = ?
                WHERE album_media_key = ? AND dedup_key = ?
                """,
                rows,
            )

    def get_all_albumed_dedup_keys(self) -> set[str]:
        cur = self.conn.execute("SELECT DISTINCT dedup_key FROM album_photos")
        return {row[0] for row in cur.fetchall()}

    def upsert_photos_batch(
        self,
        items: Iterable[RpcLibraryItem],
        *,
        albumed_dedup_keys: set[str] | None = None,
        status_override_map: dict[str, str] | None = None,
    ) -> int:
        album_keys = albumed_dedup_keys or set()
        overrides = status_override_map or {}
        rows = []
        for item in items:
            in_album = 1 if item.dedup_key in album_keys else 0
            status = overrides.get(item.media_key, "pending")
            rows.append(
                (
                    item.media_key,
                    item.dedup_key,
                    item.url,
                    item.thumbnail_url,
                    item.description_short,
                    item.location_name,
                    item.res_width,
                    item.res_height,
                    1 if item.video_duration is not None else 0,
                    1 if item.is_archived else 0,
                    1 if item.is_owned else 0,
                    in_album,
                    status,
                )
            )
        if not rows:
            return 0
        placeholders = ",".join("?" for _ in _PROTECTED_RE_SCAN_STATUSES)
        with self.conn:
            self.conn.executemany(
                f"""
                INSERT INTO photos (
                    media_key, dedup_key, url, thumbnail_url, description,
                    location_name, res_width, res_height, is_video,
                    is_archived, is_owned, in_existing_album, status, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(media_key) DO UPDATE SET
                    dedup_key = excluded.dedup_key,
                    thumbnail_url = excluded.thumbnail_url,
                    description = COALESCE(photos.description, excluded.description),
                    location_name = COALESCE(excluded.location_name, photos.location_name),
                    res_width = COALESCE(excluded.res_width, photos.res_width),
                    res_height = COALESCE(excluded.res_height, photos.res_height),
                    is_video = excluded.is_video,
                    is_archived = excluded.is_archived,
                    is_owned = excluded.is_owned,
                    in_existing_album = excluded.in_existing_album,
                    status = CASE
                        WHEN photos.status IN ({placeholders}) THEN photos.status
                        ELSE excluded.status
                    END,
                    updated_at = CURRENT_TIMESTAMP
                """,
                [row + _PROTECTED_RE_SCAN_STATUSES for row in rows],
            )
        return len(rows)

    def update_photo_metadata_batch(self, infos: Iterable[RpcBulkMediaInfo]) -> int:
        rows = [
            (info.file_name, info.description_full, info.media_key)
            for info in infos
        ]
        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """
                UPDATE photos
                SET file_name = COALESCE(?, file_name),
                    description = COALESCE(NULLIF(?, ''), description),
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                rows,
            )
        return len(rows)

    def update_photo_thumb_and_hash(
        self,
        media_key: str,
        thumb_path: str | None,
        phash: str | None,
        error_message: str | None = None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                UPDATE photos
                SET thumb_path = COALESCE(?, thumb_path),
                    phash = COALESCE(?, phash),
                    error_message = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                (thumb_path, phash, error_message, media_key),
            )

    def update_burst_groups(self, assignments: dict[str, tuple[str, bool]]) -> int:
        if not assignments:
            return 0
        rows = [
            (group_id, 1 if is_rep else 0, media_key)
            for media_key, (group_id, is_rep) in assignments.items()
        ]
        with self.conn:
            self.conn.executemany(
                """
                UPDATE photos
                SET burst_group_id = ?,
                    is_burst_rep = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                rows,
            )
        return len(rows)

    def get_photos_with_phash_pending(self) -> list[tuple[str, str]]:
        cur = self.conn.execute(
            """
            SELECT media_key, phash
            FROM photos
            WHERE status = 'pending' AND phash IS NOT NULL AND phash != ''
            ORDER BY discovered_at ASC, media_key ASC
            """
        )
        return [(row["media_key"], row["phash"]) for row in cur.fetchall()]

    def get_existing_protected_media_keys(self) -> set[str]:
        placeholders = ",".join("?" for _ in _PROTECTED_RE_SCAN_STATUSES)
        cur = self.conn.execute(
            f"SELECT media_key FROM photos WHERE status IN ({placeholders})",
            _PROTECTED_RE_SCAN_STATUSES,
        )
        return {row[0] for row in cur.fetchall()}

    def set_scan_state(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO scan_state (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key, value),
            )

    def get_scan_state(self, key: str) -> str | None:
        cur = self.conn.execute("SELECT value FROM scan_state WHERE key = ?", (key,))
        row = cur.fetchone()
        return row["value"] if row else None

    def get_pipeline_stats(self) -> dict[str, object]:
        album_row = self.conn.execute(
            """
            SELECT
                COUNT(*) AS total_albums,
                SUM(CASE WHEN is_shared = 0 THEN 1 ELSE 0 END) AS owned_albums,
                SUM(CASE WHEN is_shared = 1 THEN 1 ELSE 0 END) AS shared_albums
            FROM albums
            """
        ).fetchone()
        album_photos_count = self.conn.execute(
            "SELECT COUNT(DISTINCT dedup_key) AS cnt FROM album_photos"
        ).fetchone()["cnt"]
        sample_count = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM album_photos WHERE is_sample = 1 AND sample_thumb_path IS NOT NULL"
        ).fetchone()["cnt"]

        status_rows = self.conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM photos GROUP BY status"
        ).fetchall()
        by_status = {row["status"]: row["cnt"] for row in status_rows}
        total_photos = sum(by_status.values())

        burst_dups = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM photos WHERE status = 'pending' AND is_burst_rep = 0"
        ).fetchone()["cnt"]
        cached_thumbs = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM photos WHERE thumb_path IS NOT NULL"
        ).fetchone()["cnt"]

        return {
            "total_albums": album_row["total_albums"] or 0,
            "owned_albums": album_row["owned_albums"] or 0,
            "shared_albums": album_row["shared_albums"] or 0,
            "albumed_dedup_keys": album_photos_count or 0,
            "album_samples_cached": sample_count or 0,
            "total_photos": total_photos,
            "photos_by_status": by_status,
            "pending_burst_duplicates": burst_dups or 0,
            "cached_thumbnails": cached_thumbs or 0,
        }
