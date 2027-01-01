"""SQLite WAL state management and resumable checkpoint layer."""

from __future__ import annotations

import contextlib
import json
import math
import re
import sqlite3
from bisect import bisect_left
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from src.db_schema import CURRENT_SCHEMA_VERSION as CURRENT_SCHEMA_VERSION
from src.db_schema import SCHEMA_SQL as SCHEMA_SQL
from src.db_schema import apply_schema_migrations, fold_turkish_search_text
from src.geo_intelligence import (
    OfflineGeoResolver,
    classify_mobility_state,
    infer_home_bases,
    normalize_wgs84_coords,
)
from src.metadata_utils import classify_media_source, parse_date_from_filename
from src.models import (
    PlanActionItem,
    RpcAlbum,
    RpcAlbumItem,
    RpcBulkMediaInfo,
    RpcLibraryItem,
    RpcPersonCluster,
)
from src.safety import (
    explain_existing_album_eligibility,
    is_existing_album_eligible,
    is_noise_album_title,
)

_PROTECTED_RE_SCAN_STATUSES = ("analyzed", "planned", "organized", "skipped", "skipped_video", "sensitive_excluded")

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
        self.conn.execute("PRAGMA busy_timeout=30000;")
        self.conn.execute("PRAGMA temp_store=MEMORY;")
        self.conn.execute("PRAGMA cache_size=-32000;")
        self._ensure_schema_migrations()
        self.conn.commit()

    def _ensure_schema_migrations(self) -> bool:
        """Apply version-gated idempotent schema/column migrations (fast-path when up to date)."""
        return apply_schema_migrations(self.conn)

    @property
    def schema_version(self) -> int:
        row = self.conn.execute("PRAGMA user_version").fetchone()
        return int(row[0]) if row else 0

    @contextlib.contextmanager
    def write_transaction(self) -> Iterator[sqlite3.Connection]:
        """Acquire a SQLite write lock up front with BEGIN IMMEDIATE to avoid WAL upgrade deadlocks."""
        if self.conn.in_transaction:
            yield self.conn
            return
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
        except BaseException:
            with contextlib.suppress(sqlite3.Error):
                self.conn.rollback()
            raise
        else:
            self.conn.commit()

    def close(self) -> None:
        with contextlib.suppress(sqlite3.Error):
            self.conn.execute("PRAGMA optimize;")
        self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def upsert_albums(
        self,
        albums: Iterable[RpcAlbum],
        *,
        exclude_dated: bool = True,
        exclude_catchall: bool = True,
        allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
        blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
        exclude_narrow_event_albums: bool = False,
        narrow_event_max_span_days: float = 4.0,
        narrow_event_min_age_days: float = 30.0,
        narrow_event_min_items: int = 10,
        prune_missing: bool = False,
    ) -> int:
        album_list = list(albums)
        existing_sources = {
            str(r["album_media_key"]): str(r["source"] or "existing")
            for r in self.conn.execute("SELECT album_media_key, source FROM albums").fetchall()
        }
        rows = [
            (
                a.album_media_key,
                a.title,
                a.url,
                a.item_count,
                1 if a.is_shared else 0,
                1
                if is_existing_album_eligible(
                    a.title,
                    exclude_dated=exclude_dated,
                    exclude_catchall=exclude_catchall,
                    allowlist=allowlist,
                    blocklist=blocklist,
                    source=existing_sources.get(a.album_media_key, "existing"),
                    item_count=a.item_count,
                    start_ts_ms=a.start_ts_ms,
                    end_ts_ms=a.end_ts_ms,
                    exclude_narrow_event_albums=exclude_narrow_event_albums,
                    narrow_event_max_span_days=narrow_event_max_span_days,
                    narrow_event_min_age_days=narrow_event_min_age_days,
                    narrow_event_min_items=narrow_event_min_items,
                )
                else 0,
                a.auth_key,
                a.start_ts_ms,
                a.end_ts_ms,
                a.modified_ts_ms,
            )
            for a in album_list
        ]
        with self.write_transaction():
            if rows:
                self.conn.executemany(
                    """
                    INSERT INTO albums (
                        album_media_key, title, url, item_count, is_shared, is_thematic_eligible,
                        auth_key, start_ts_ms, end_ts_ms, modified_ts_ms, source, last_synced_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'existing', CURRENT_TIMESTAMP)
                    ON CONFLICT(album_media_key) DO UPDATE SET
                        title = excluded.title,
                        url = excluded.url,
                        item_count = excluded.item_count,
                        is_shared = excluded.is_shared,
                        is_thematic_eligible = excluded.is_thematic_eligible,
                        centroid_blob = CASE
                            WHEN albums.title != excluded.title THEN NULL
                            ELSE albums.centroid_blob
                        END,
                        embedding_model = CASE
                            WHEN albums.title != excluded.title THEN NULL
                            ELSE albums.embedding_model
                        END,
                        embedding_dim = CASE
                            WHEN albums.title != excluded.title THEN NULL
                            ELSE albums.embedding_dim
                        END,
                        auth_key = COALESCE(excluded.auth_key, albums.auth_key),
                        start_ts_ms = COALESCE(excluded.start_ts_ms, albums.start_ts_ms),
                        end_ts_ms = COALESCE(excluded.end_ts_ms, albums.end_ts_ms),
                        modified_ts_ms = COALESCE(excluded.modified_ts_ms, albums.modified_ts_ms),
                        last_synced_at = CURRENT_TIMESTAMP
                    """,
                    rows,
                )
            if prune_missing:
                synced_keys = [a.album_media_key for a in album_list]
                if synced_keys:
                    self.conn.execute(
                        "CREATE TEMP TABLE IF NOT EXISTS _synced_album_keys (k TEXT PRIMARY KEY)"
                    )
                    self.conn.execute("DELETE FROM _synced_album_keys")
                    self.conn.executemany(
                        "INSERT OR IGNORE INTO _synced_album_keys (k) VALUES (?)",
                        [(k,) for k in synced_keys],
                    )
                    self.conn.execute(
                        "DELETE FROM album_photos WHERE album_media_key NOT IN (SELECT k FROM _synced_album_keys)"
                    )
                    self.conn.execute(
                        "DELETE FROM albums WHERE album_media_key NOT IN (SELECT k FROM _synced_album_keys)"
                    )
                else:
                    self.conn.execute("DELETE FROM album_photos")
                    self.conn.execute("DELETE FROM albums")
        return len(rows)

    def recompute_album_eligibility(
        self,
        *,
        exclude_dated: bool = True,
        exclude_catchall: bool = True,
        allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
        blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
        exclude_narrow_event_albums: bool = False,
        narrow_event_max_span_days: float = 4.0,
        narrow_event_min_age_days: float = 30.0,
        narrow_event_min_items: int = 10,
    ) -> dict[str, list[str]]:
        """Re-evaluate is_thematic_eligible for all albums against current config rules."""
        rows = self.conn.execute(
            """
            SELECT album_media_key, title, is_shared, is_thematic_eligible,
                   source, item_count, start_ts_ms, end_ts_ms
            FROM albums
            """
        ).fetchall()
        updates: list[tuple[int, str]] = []
        eligible_titles: list[str] = []
        frozen_titles: list[str] = []
        for row in rows:
            eligible = is_existing_album_eligible(
                str(row["title"]),
                exclude_dated=exclude_dated,
                exclude_catchall=exclude_catchall,
                allowlist=allowlist,
                blocklist=blocklist,
                source=str(row["source"] or "existing"),
                item_count=int(row["item_count"] or 0),
                start_ts_ms=row["start_ts_ms"],
                end_ts_ms=row["end_ts_ms"],
                exclude_narrow_event_albums=exclude_narrow_event_albums,
                narrow_event_max_span_days=narrow_event_max_span_days,
                narrow_event_min_age_days=narrow_event_min_age_days,
                narrow_event_min_items=narrow_event_min_items,
            )
            val = 1 if eligible else 0
            if int(row["is_thematic_eligible"]) != val:
                updates.append((val, str(row["album_media_key"])))
            if not row["is_shared"]:
                if eligible:
                    eligible_titles.append(str(row["title"]))
                else:
                    frozen_titles.append(str(row["title"]))
        if updates:
            with self.conn:
                self.conn.executemany(
                    "UPDATE albums SET is_thematic_eligible = ? WHERE album_media_key = ?",
                    updates,
                )
        return {
            "updated": [u[1] for u in updates],
            "eligible_owned_titles": eligible_titles,
            "frozen_owned_titles": frozen_titles,
        }

    def get_frozen_owned_albums(self) -> list[tuple[str, int]]:
        """Return (title, item_count) for owned albums marked ineligible (frozen)."""
        cur = self.conn.execute(
            """
            SELECT title, item_count
            FROM albums
            WHERE is_shared = 0 AND is_thematic_eligible = 0
            ORDER BY item_count DESC, title ASC
            """
        )
        return [(str(row["title"]), int(row["item_count"] or 0)) for row in cur.fetchall()]

    def list_albums_overview(
        self,
        *,
        exclude_dated: bool = True,
        exclude_catchall: bool = True,
        allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
        blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
        exclude_narrow_event_albums: bool = False,
        narrow_event_max_span_days: float = 4.0,
        narrow_event_min_age_days: float = 30.0,
        narrow_event_min_items: int = 10,
    ) -> list[dict[str, Any]]:
        """Return all albums with eligibility status and human-readable reason."""
        rows = self.conn.execute(
            """
            SELECT album_media_key, title, url, item_count, is_shared,
                   is_thematic_eligible, source, start_ts_ms, end_ts_ms
            FROM albums
            ORDER BY is_shared ASC, is_thematic_eligible ASC, item_count DESC, title ASC
            """
        ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            title = str(row["title"])
            source = str(row["source"] or "existing")
            item_count = int(row["item_count"] or 0)
            is_shared = bool(row["is_shared"])
            is_eligible = bool(row["is_thematic_eligible"])
            rule_eligible, rule_reason = explain_existing_album_eligibility(
                title,
                exclude_dated=exclude_dated,
                exclude_catchall=exclude_catchall,
                allowlist=allowlist,
                blocklist=blocklist,
                source=source,
                item_count=item_count,
                start_ts_ms=row["start_ts_ms"],
                end_ts_ms=row["end_ts_ms"],
                exclude_narrow_event_albums=exclude_narrow_event_albums,
                narrow_event_max_span_days=narrow_event_max_span_days,
                narrow_event_min_age_days=narrow_event_min_age_days,
                narrow_event_min_items=narrow_event_min_items,
            )
            if is_shared:
                reason = "Paylaşılan albüm (hedef olarak kullanılmaz)"
            elif is_eligible != rule_eligible:
                reason = (
                    "Kullanıcı tarafından hedef albüme açıldı"
                    if is_eligible
                    else "Kullanıcı tarafından donduruldu"
                )
            else:
                reason = rule_reason
            result.append(
                {
                    "album_media_key": str(row["album_media_key"]),
                    "title": title,
                    "url": str(row["url"] or ""),
                    "item_count": item_count,
                    "is_shared": is_shared,
                    "is_thematic_eligible": is_eligible,
                    "source": source,
                    "reason": reason,
                }
            )
        return result

    def set_album_thematic_eligible(self, album_media_key: str, eligible: bool) -> bool:
        """Manually override is_thematic_eligible for a single album."""
        with self.conn:
            cur = self.conn.execute(
                "UPDATE albums SET is_thematic_eligible = ? WHERE album_media_key = ?",
                (1 if eligible else 0, album_media_key),
            )
        return cur.rowcount > 0

    def get_album_sync_fingerprints(self) -> dict[str, dict[str, Any]]:
        """Return per-album stored item/sample counts to allow incremental delta syncing."""
        cur = self.conn.execute(
            """
            SELECT a.album_media_key,
                   a.title,
                   a.item_count,
                   a.is_shared,
                   a.is_thematic_eligible,
                   a.source,
                   a.modified_ts_ms,
                   COUNT(ap.dedup_key) AS stored_photo_rows,
                   SUM(
                       CASE
                           WHEN ap.is_sample = 1
                            AND ap.sample_thumb_path IS NOT NULL
                            AND ap.sample_thumb_path != ''
                           THEN 1
                           ELSE 0
                       END
                   ) AS stored_sample_count
            FROM albums a
            LEFT JOIN album_photos ap ON ap.album_media_key = a.album_media_key
            GROUP BY a.album_media_key
            """
        )
        fingerprints: dict[str, dict[str, Any]] = {}
        for row in cur.fetchall():
            fingerprints[str(row["album_media_key"])] = {
                "title": str(row["title"]),
                "item_count": int(row["item_count"] or 0),
                "is_shared": bool(row["is_shared"]),
                "is_thematic_eligible": bool(row["is_thematic_eligible"]),
                "source": str(row["source"] or "existing"),
                "modified_ts_ms": row["modified_ts_ms"],
                "stored_photo_rows": int(row["stored_photo_rows"] or 0),
                "stored_sample_count": int(row["stored_sample_count"] or 0),
            }
        return fingerprints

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
                item.timestamp,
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
                        album_media_key, dedup_key, album_item_media_key, thumb_url,
                        taken_at_ms, is_sample, sample_thumb_path
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
        return len(rows)

    def backfill_album_time_ranges_from_items(self) -> int:
        """Populate missing albums.start_ts_ms / end_ts_ms from album_photos (or joined photos) timestamps."""
        cur = self.conn.execute(
            """
            SELECT a.album_media_key,
                   MIN(COALESCE(ap.taken_at_ms, p.taken_at_ms)) AS min_ts,
                   MAX(COALESCE(ap.taken_at_ms, p.taken_at_ms)) AS max_ts
            FROM albums a
            JOIN album_photos ap ON ap.album_media_key = a.album_media_key
            LEFT JOIN photos p ON p.dedup_key = ap.dedup_key
            WHERE (a.start_ts_ms IS NULL OR a.end_ts_ms IS NULL)
              AND COALESCE(ap.taken_at_ms, p.taken_at_ms) IS NOT NULL
            GROUP BY a.album_media_key
            """
        )
        updates = [
            (int(r["min_ts"]), int(r["max_ts"]), str(r["album_media_key"]))
            for r in cur.fetchall()
            if r["min_ts"] is not None and r["max_ts"] is not None
        ]
        if not updates:
            return 0
        with self.conn:
            self.conn.executemany(
                """
                UPDATE albums
                SET start_ts_ms = COALESCE(start_ts_ms, ?),
                    end_ts_ms = COALESCE(end_ts_ms, ?)
                WHERE album_media_key = ?
                """,
                updates,
            )
        return len(updates)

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
            raw_taken = item.timestamp if item.timestamp is not None else item.creation_timestamp
            taken_at_ms = (
                int(raw_taken) * 1000
                if raw_taken is not None and 100_000_000 <= int(raw_taken) < 10_000_000_000
                else raw_taken
            )
            uploaded_at_ms = (
                int(item.creation_timestamp) * 1000
                if item.creation_timestamp is not None
                and 100_000_000 <= int(item.creation_timestamp) < 10_000_000_000
                else item.creation_timestamp
            )
            norm_coords = (
                normalize_wgs84_coords(item.location_coords[0], item.location_coords[1])
                if item.location_coords and len(item.location_coords) >= 2
                else None
            )
            geo_lat = norm_coords[0] if norm_coords is not None else None
            geo_lon = norm_coords[1] if norm_coords is not None else None
            rows.append(
                (
                    item.media_key,
                    item.dedup_key,
                    item.url,
                    item.thumbnail_url,
                    item.description_short,
                    item.location_name,
                    taken_at_ms,
                    item.timezone_offset,
                    uploaded_at_ms,
                    geo_lat,
                    geo_lon,
                    item.res_width,
                    item.res_height,
                    1 if item.video_duration is not None else 0,
                    item.video_duration,
                    1 if item.is_favorite else 0,
                    1 if item.is_live_photo else 0,
                    1 if item.is_archived else 0,
                    1 if item.is_owned else 0,
                    in_album,
                    status,
                )
            )
        if not rows:
            return 0
        placeholders = ",".join("?" for _ in _PROTECTED_RE_SCAN_STATUSES)
        with self.write_transaction():
            self.conn.executemany(
                f"""
                INSERT INTO photos (
                    media_key, dedup_key, url, thumbnail_url, description,
                    location_name, taken_at_ms, timezone_offset_ms, uploaded_at_ms,
                    geo_lat, geo_lon, res_width, res_height, is_video, video_duration_ms,
                    is_favorite, is_live_photo,
                    is_archived, is_owned, in_existing_album, status, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(media_key) DO UPDATE SET
                    dedup_key = excluded.dedup_key,
                    thumbnail_url = excluded.thumbnail_url,
                    description = COALESCE(photos.description, excluded.description),
                    location_name = COALESCE(excluded.location_name, photos.location_name),
                    taken_at_ms = COALESCE(excluded.taken_at_ms, photos.taken_at_ms),
                    timezone_offset_ms = COALESCE(excluded.timezone_offset_ms, photos.timezone_offset_ms),
                    uploaded_at_ms = COALESCE(excluded.uploaded_at_ms, photos.uploaded_at_ms),
                    geo_lat = COALESCE(excluded.geo_lat, photos.geo_lat),
                    geo_lon = COALESCE(excluded.geo_lon, photos.geo_lon),
                    res_width = COALESCE(excluded.res_width, photos.res_width),
                    res_height = COALESCE(excluded.res_height, photos.res_height),
                    is_video = excluded.is_video,
                    video_duration_ms = COALESCE(excluded.video_duration_ms, photos.video_duration_ms),
                    is_favorite = excluded.is_favorite,
                    is_live_photo = excluded.is_live_photo,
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
        info_list = list(infos)
        if not info_list:
            return 0

        existing_flags: dict[str, tuple[bool, str | None]] = {}
        keys = [info.media_key for info in info_list]
        for start in range(0, len(keys), 400):
            chunk = keys[start : start + 400]
            placeholders = ",".join("?" for _ in chunk)
            cur = self.conn.execute(
                f"SELECT media_key, is_live_photo, server_noise_hint FROM photos WHERE media_key IN ({placeholders})",
                chunk,
            )
            for row in cur.fetchall():
                existing_flags[str(row["media_key"])] = (
                    bool(row["is_live_photo"]),
                    row["server_noise_hint"],
                )

        rows = []
        for info in info_list:
            is_live, srv_hint = existing_flags.get(info.media_key, (False, None))
            fn_ts = parse_date_from_filename(info.file_name)
            src_hint = classify_media_source(
                info.file_name,
                is_live_photo=is_live,
                server_noise_hint=srv_hint,
            )
            rows.append(
                (
                    info.file_name,
                    info.description_full,
                    info.timestamp,
                    fn_ts,
                    info.timezone_offset,
                    info.creation_timestamp,
                    fn_ts,
                    src_hint,
                    info.media_key,
                )
            )
        with self.conn:
            self.conn.executemany(
                """
                UPDATE photos
                SET file_name = COALESCE(?, file_name),
                    description = COALESCE(NULLIF(?, ''), description),
                    taken_at_ms = COALESCE(taken_at_ms, ?, ?),
                    timezone_offset_ms = COALESCE(timezone_offset_ms, ?),
                    uploaded_at_ms = COALESCE(uploaded_at_ms, ?),
                    filename_parsed_ts_ms = COALESCE(?, filename_parsed_ts_ms),
                    source_hint = COALESCE(?, source_hint),
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                rows,
            )
        return len(rows)

    def backfill_photo_metadata(self, *, skip_videos: bool = True) -> dict[str, int]:
        """Backfill filename_parsed_ts_ms, missing taken_at_ms, source_hint, and video skip status offline."""
        cur = self.conn.execute(
            """
            SELECT media_key, file_name, taken_at_ms, filename_parsed_ts_ms,
                   source_hint, is_live_photo, server_noise_hint
            FROM photos
            WHERE (file_name IS NOT NULL AND file_name != '' AND (filename_parsed_ts_ms IS NULL OR taken_at_ms IS NULL OR source_hint IS NULL))
               OR (source_hint IS NULL AND (is_live_photo = 1 OR server_noise_hint IS NOT NULL))
            """
        )
        rows = cur.fetchall()
        updates: list[tuple[int | None, int | None, str | None, str]] = []
        fn_ts_filled = 0
        taken_at_recovered = 0
        src_hint_filled = 0

        for r in rows:
            fname = r["file_name"]
            old_fn_ts = r["filename_parsed_ts_ms"]
            parsed_fn_ts = old_fn_ts if old_fn_ts is not None else parse_date_from_filename(fname)
            if old_fn_ts is None and parsed_fn_ts is not None:
                fn_ts_filled += 1

            old_taken = r["taken_at_ms"]
            new_taken = old_taken if old_taken is not None else parsed_fn_ts
            if old_taken is None and new_taken is not None:
                taken_at_recovered += 1

            old_src = r["source_hint"]
            new_src = old_src
            if not old_src:
                cand_src = classify_media_source(
                    fname,
                    is_live_photo=bool(r["is_live_photo"]),
                    server_noise_hint=r["server_noise_hint"],
                )
                if cand_src:
                    new_src = cand_src
                    src_hint_filled += 1

            if (
                parsed_fn_ts != old_fn_ts
                or new_taken != old_taken
                or new_src != old_src
            ):
                updates.append((parsed_fn_ts, new_taken, new_src, str(r["media_key"])))

        if updates:
            with self.conn:
                self.conn.executemany(
                    """
                    UPDATE photos
                    SET filename_parsed_ts_ms = COALESCE(filename_parsed_ts_ms, ?),
                        taken_at_ms = COALESCE(taken_at_ms, ?),
                        source_hint = COALESCE(source_hint, ?),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE media_key = ?
                    """,
                    updates,
                )
        videos_normalized = 0
        if skip_videos:
            with self.conn:
                v_cur = self.conn.execute(
                    """
                    UPDATE photos
                    SET status = 'skipped_video', updated_at = CURRENT_TIMESTAMP
                    WHERE is_video = 1 AND status IN ('pending', 'planned')
                    """
                )
                videos_normalized = max(0, int(v_cur.rowcount))

        return {
            "inspected": len(rows),
            "filename_ts_filled": fn_ts_filled,
            "taken_at_recovered": taken_at_recovered,
            "source_hint_filled": src_hint_filled,
            "videos_normalized": videos_normalized,
        }

    def update_photo_thumb_and_hash(
        self,
        media_key: str,
        thumb_path: str | None,
        phash: str | None,
        error_message: str | None = None,
        sharpness_score: float | None = None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                UPDATE photos
                SET thumb_path = COALESCE(?, thumb_path),
                    phash = COALESCE(?, phash),
                    sharpness_score = COALESCE(?, sharpness_score),
                    error_message = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                (thumb_path, phash, sharpness_score, error_message, media_key),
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

    def get_photos_for_burst_grouping(
        self,
    ) -> list[tuple[str, str, int | None, float | None, int]]:
        cur = self.conn.execute(
            """
            SELECT media_key, phash, taken_at_ms, sharpness_score, is_favorite
            FROM photos
            WHERE status = 'pending' AND phash IS NOT NULL AND phash != ''
            ORDER BY COALESCE(taken_at_ms, 0) ASC, discovered_at ASC, media_key ASC
            """
        )
        return [
            (
                str(row["media_key"]),
                str(row["phash"]),
                row["taken_at_ms"],
                row["sharpness_score"],
                int(row["is_favorite"] or 0),
            )
            for row in cur.fetchall()
        ]

    def get_existing_protected_media_keys(self) -> set[str]:
        placeholders = ",".join("?" for _ in _PROTECTED_RE_SCAN_STATUSES)
        cur = self.conn.execute(
            f"SELECT media_key FROM photos WHERE status IN ({placeholders})",
            _PROTECTED_RE_SCAN_STATUSES,
        )
        return {row[0] for row in cur.fetchall()}

    def get_ready_pending_media_keys(self) -> set[str]:
        """Return media_keys already in 'pending' status with a valid cached thumbnail."""
        cur = self.conn.execute(
            """
            SELECT media_key, thumb_path
            FROM photos
            WHERE status = 'pending' AND thumb_path IS NOT NULL AND thumb_path != ''
            """
        )
        return {
            str(row["media_key"])
            for row in cur.fetchall()
            if Path(str(row["thumb_path"])).exists()
        }

    def get_albums_needing_enrichment(
        self,
        *,
        include_shared: bool = False,
        only_eligible: bool = True,
        exclude_noise_albums: bool = True,
    ) -> list[sqlite3.Row]:
        shared_clause = "" if include_shared else "AND is_shared = 0"
        eligible_clause = "AND is_thematic_eligible = 1" if only_eligible else ""
        cur = self.conn.execute(
            f"""
            SELECT album_media_key, title, item_count, is_shared
            FROM albums
            WHERE (description_enriched IS NULL OR description_enriched = '')
            {shared_clause}
            {eligible_clause}
            ORDER BY item_count DESC, title ASC
            """
        )
        rows = cur.fetchall()
        if exclude_noise_albums:
            rows = [r for r in rows if not is_noise_album_title(r["title"])]
        return rows

    def get_album_sample_paths(self, album_media_key: str) -> list[Path]:
        cur = self.conn.execute(
            """
            SELECT sample_thumb_path
            FROM album_photos
            WHERE album_media_key = ?
              AND is_sample = 1
              AND sample_thumb_path IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM photos p WHERE p.dedup_key = album_photos.dedup_key
                  AND p.status = 'sensitive_excluded'
              )
            ORDER BY rowid ASC
            """,
            (album_media_key,),
        )
        paths: list[Path] = []
        for row in cur.fetchall():
            p = Path(row["sample_thumb_path"])
            if p.exists() and p.is_file():
                paths.append(p)
        return paths

    def update_album_enrichment(self, album_media_key: str, enriched_json: str) -> None:
        with self.write_transaction():
            self.conn.execute(
                """
                UPDATE albums
                SET centroid_blob = CASE
                        WHEN COALESCE(description_enriched, '') != ? THEN NULL
                        ELSE centroid_blob
                    END,
                    embedding_model = CASE
                        WHEN COALESCE(description_enriched, '') != ? THEN NULL
                        ELSE embedding_model
                    END,
                    embedding_dim = CASE
                        WHEN COALESCE(description_enriched, '') != ? THEN NULL
                        ELSE embedding_dim
                    END,
                    description_enriched = ?,
                    last_synced_at = CURRENT_TIMESTAMP
                WHERE album_media_key = ?
                """,
                (enriched_json, enriched_json, enriched_json, enriched_json, album_media_key),
            )

    def get_owned_albums_catalog(
        self,
        *,
        include_shared: bool = False,
        only_eligible: bool = True,
        exclude_noise_albums: bool = True,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        if not include_shared:
            clauses.append("is_shared = 0")
        if only_eligible:
            clauses.append("is_thematic_eligible = 1")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        cur = self.conn.execute(
            f"""
            SELECT album_media_key, title, item_count, description_enriched
            FROM albums
            {where_sql}
            ORDER BY item_count DESC, title ASC
            """
        )
        catalog: list[dict[str, Any]] = []
        for row in cur.fetchall():
            if exclude_noise_albums and is_noise_album_title(row["title"]):
                continue
            summary = ""
            raw_desc = row["description_enriched"]
            if raw_desc:
                try:
                    parsed = json.loads(raw_desc)
                    summary = str(parsed.get("summary") or "")
                except Exception:
                    summary = str(raw_desc)
            catalog.append(
                {
                    "album_media_key": row["album_media_key"],
                    "title": row["title"],
                    "item_count": row["item_count"],
                    "summary": summary,
                }
            )
        return catalog

    def get_pending_photos_for_analysis(
        self,
        *,
        skip_in_albums: bool = True,
        skip_videos: bool = True,
        only_representatives: bool = True,
        limit: int | None = None,
    ) -> list[sqlite3.Row]:
        clauses = ["status = 'pending'", "thumb_path IS NOT NULL", "thumb_path != ''"]
        if skip_in_albums:
            clauses.append("in_existing_album = 0")
        if skip_videos:
            clauses.append("is_video = 0")
        if only_representatives:
            clauses.append("is_burst_rep = 1")
        where_sql = " AND ".join(clauses)
        limit_sql = f"LIMIT {int(limit)}" if limit is not None else ""
        cur = self.conn.execute(
            f"""
            SELECT media_key, dedup_key, thumb_path, file_name, description, location_name,
                   taken_at_ms, timezone_offset_ms, res_width, res_height, geo_lat,
                   geo_city, geo_country_code, geo_country_name, distance_from_home_km, mobility_state,
                   server_noise_hint, is_video, video_duration_ms, is_favorite, is_live_photo,
                   source_hint, sharpness_score, phash, burst_group_id, is_burst_rep, in_existing_album
            FROM photos
            WHERE {where_sql}
            ORDER BY COALESCE(taken_at_ms, 0) ASC, discovered_at ASC, media_key ASC
            {limit_sql}
            """
        )
        return [row for row in cur.fetchall() if Path(row["thumb_path"]).exists()]

    def propagate_temporal_locations(
        self,
        *,
        max_gap_minutes: int = 60,
        max_distance_meters: float = 2000.0,
    ) -> int:
        """
        Propagate location_name (and missing GPS coords) from nearest time-window neighbor
        within `max_gap_minutes` when both photos are taken in the same area.
        """
        rows = self.conn.execute(
            """
            SELECT media_key, taken_at_ms, location_name, geo_lat, geo_lon
            FROM photos
            WHERE taken_at_ms IS NOT NULL
            ORDER BY taken_at_ms ASC, media_key ASC
            """
        ).fetchall()
        if not rows:
            return 0

        sources: list[tuple[int, str, float | None, float | None]] = []
        source_ts: list[int] = []
        for r in rows:
            loc = (r["location_name"] or "").strip()
            if not loc:
                continue
            ts = int(r["taken_at_ms"])
            lat = float(r["geo_lat"]) if r["geo_lat"] is not None else None
            lon = float(r["geo_lon"]) if r["geo_lon"] is not None else None
            sources.append((ts, loc, lat, lon))
            source_ts.append(ts)

        if not sources:
            return 0

        max_gap_ms = max(1, int(max_gap_minutes)) * 60_000

        def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
            r_earth = 6_371_000.0
            p1, p2 = math.radians(lat1), math.radians(lat2)
            dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
            a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
            return 2.0 * r_earth * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

        updates: list[tuple[str, float | None, float | None, str]] = []
        for r in rows:
            if (r["location_name"] or "").strip():
                continue
            ts = int(r["taken_at_ms"])
            r_lat = float(r["geo_lat"]) if r["geo_lat"] is not None else None
            r_lon = float(r["geo_lon"]) if r["geo_lon"] is not None else None

            pos = bisect_left(source_ts, ts)
            candidates: list[tuple[int, str, float | None, float | None]] = []
            for idx in (pos - 1, pos):
                if 0 <= idx < len(sources):
                    c_ts, c_loc, c_lat, c_lon = sources[idx]
                    gap = abs(c_ts - ts)
                    if gap > max_gap_ms:
                        continue
                    if (
                        r_lat is not None
                        and r_lon is not None
                        and c_lat is not None
                        and c_lon is not None
                        and _haversine_m(r_lat, r_lon, c_lat, c_lon) > max_distance_meters
                    ):
                        continue
                    candidates.append((gap, c_loc, c_lat, c_lon))

            if not candidates:
                continue
            candidates.sort(key=lambda item: item[0])
            _, best_loc, best_lat, best_lon = candidates[0]
            updates.append((best_loc, best_lat, best_lon, str(r["media_key"])))

        if updates:
            with self.conn:
                self.conn.executemany(
                    """
                    UPDATE photos
                    SET location_name = ?,
                        geo_lat = COALESCE(geo_lat, ?),
                        geo_lon = COALESCE(geo_lon, ?),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE media_key = ?
                    """,
                    updates,
                )
        return len(updates)

    def enrich_photos_geo_intelligence(
        self,
        resolver: OfflineGeoResolver,
        *,
        home_base_radius_km: float = 50.0,
        day_trip_max_km: float = 120.0,
        min_home_base_days: int = 3,
        trip_bracket_max_hours: float = 12.0,
        manual_home_coords: tuple[float, float] | None = None,
    ) -> dict[str, Any]:
        """
        Resolve GPS coordinates via offline GeoNames index, fill missing location_name,
        infer distinct-day-weighted home bases, classify mobility_state, and propagate
        trip city context across GPS-less photos bracketed inside the same trip city.
        """
        raw_rows = self.conn.execute(
            """
            SELECT media_key, taken_at_ms, timezone_offset_ms, location_name,
                   geo_lat, geo_lon, geo_city, geo_admin1, geo_country_code,
                   geo_country_name, distance_from_home_km, mobility_state
            FROM photos
            ORDER BY COALESCE(taken_at_ms, 0) ASC, media_key ASC
            """
        ).fetchall()

        records: list[dict[str, Any]] = [dict(r) for r in raw_rows]
        if not records:
            return {
                "resolved_coords": 0,
                "filled_missing_location_names": 0,
                "home_bases": [],
                "home_base_city": "",
                "home_base_days": 0,
                "home_base_photos": 0,
                "day_trip_photos": 0,
                "trip_photos": 0,
                "bracket_propagated": 0,
            }

        # Step 1: Batch reverse-geocode all records with GPS coordinates
        gps_indices: list[int] = []
        gps_coords: list[tuple[float, float]] = []
        for idx, rec in enumerate(records):
            norm = normalize_wgs84_coords(rec.get("geo_lat"), rec.get("geo_lon"))
            if norm is not None:
                rec["geo_lat"], rec["geo_lon"] = norm
                gps_indices.append(idx)
                gps_coords.append(norm)

        resolved_coords = 0
        filled_missing_loc = 0
        if gps_coords:
            places = resolver.resolve_batch(gps_coords)
            for idx, place in zip(gps_indices, places, strict=True):
                if place is None:
                    continue
                rec = records[idx]
                rec["geo_city"] = place.city
                rec["geo_admin1"] = place.admin1
                rec["geo_country_code"] = place.country_code
                rec["geo_country_name"] = place.country_name
                resolved_coords += 1
                if not (rec.get("location_name") or "").strip():
                    rec["location_name"] = place.city
                    filled_missing_loc += 1

        # Step 2: Infer primary/secondary home bases and persist to scan_state
        home_bases = infer_home_bases(
            records,
            radius_km=home_base_radius_km,
            min_days=min_home_base_days,
            manual_home_coords=manual_home_coords,
            resolver=resolver,
        )
        self.set_scan_state(
            "home_bases_json",
            json.dumps([hb.to_dict() for hb in home_bases], ensure_ascii=False),
        )

        # Step 3: Classify mobility state and distance from nearest home base
        for rec in records:
            m_state, dist_km = classify_mobility_state(
                rec.get("geo_lat"),
                rec.get("geo_lon"),
                country_code=rec.get("geo_country_code"),
                timezone_offset_ms=rec.get("timezone_offset_ms"),
                home_bases=home_bases,
                home_radius_km=home_base_radius_km,
                day_trip_max_km=day_trip_max_km,
            )
            rec["mobility_state"] = m_state
            rec["distance_from_home_km"] = dist_km

        # Step 4: Bracketed trip city propagation for GPS-less photos (e.g. WhatsApp)
        anchors = [
            rec
            for rec in records
            if rec.get("taken_at_ms") is not None
            and (rec.get("geo_city") or "").strip()
            and rec.get("mobility_state") in {"domestic_trip", "international_trip"}
        ]
        anchors.sort(key=lambda r: (int(r["taken_at_ms"]), str(r["media_key"])))
        anchor_ts = [int(a["taken_at_ms"]) for a in anchors]
        max_bracket_ms = max(1, int(round(trip_bracket_max_hours * 3_600_000)))

        bracket_propagated = 0
        if anchors:
            for rec in records:
                if rec.get("taken_at_ms") is None or (rec.get("geo_city") or "").strip():
                    continue
                ts = int(rec["taken_at_ms"])
                pos = bisect_left(anchor_ts, ts)
                if pos <= 0 or pos >= len(anchors):
                    continue
                prev_a = anchors[pos - 1]
                next_a = anchors[pos]
                if (ts - int(prev_a["taken_at_ms"])) > max_bracket_ms:
                    continue
                if (int(next_a["taken_at_ms"]) - ts) > max_bracket_ms:
                    continue
                if (
                    prev_a.get("geo_city") == next_a.get("geo_city")
                    and prev_a.get("geo_country_code") == next_a.get("geo_country_code")
                ):
                    rec["geo_city"] = prev_a["geo_city"]
                    rec["geo_admin1"] = prev_a.get("geo_admin1")
                    rec["geo_country_code"] = prev_a.get("geo_country_code")
                    rec["geo_country_name"] = prev_a.get("geo_country_name")
                    rec["mobility_state"] = prev_a["mobility_state"]
                    rec["distance_from_home_km"] = prev_a.get("distance_from_home_km")
                    if not (rec.get("location_name") or "").strip():
                        rec["location_name"] = prev_a["geo_city"]
                    bracket_propagated += 1

        # Step 5: Persist enriched geo metadata
        update_rows = [
            (
                rec.get("location_name"),
                rec.get("geo_city"),
                rec.get("geo_admin1"),
                rec.get("geo_country_code"),
                rec.get("geo_country_name"),
                rec.get("distance_from_home_km"),
                rec.get("mobility_state"),
                str(rec["media_key"]),
            )
            for rec in records
        ]
        with self.conn:
            self.conn.executemany(
                """
                UPDATE photos
                SET location_name = ?,
                    geo_city = ?,
                    geo_admin1 = ?,
                    geo_country_code = ?,
                    geo_country_name = ?,
                    distance_from_home_km = ?,
                    mobility_state = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                update_rows,
            )

        home_photos = sum(1 for r in records if r.get("mobility_state") == "home_base")
        day_trip_photos = sum(1 for r in records if r.get("mobility_state") == "day_trip")
        trip_photos = sum(
            1 for r in records if r.get("mobility_state") in {"domestic_trip", "international_trip"}
        )
        primary = home_bases[0] if home_bases else None
        return {
            "resolved_coords": resolved_coords,
            "filled_missing_location_names": filled_missing_loc,
            "home_bases": [hb.to_dict() for hb in home_bases],
            "home_base_city": primary.city if primary else "",
            "home_base_days": primary.distinct_days if primary else 0,
            "home_base_photos": home_photos,
            "day_trip_photos": day_trip_photos,
            "trip_photos": trip_photos,
            "bracket_propagated": bracket_propagated,
        }

    def update_server_noise_hints(
        self,
        media_keys: set[str],
        dedup_keys: set[str],
        noise_type: str,
    ) -> int:
        """Tag photos discovered in Google Photos server-side search indexes (e.g. Screenshots)."""
        if not media_keys and not dedup_keys:
            return 0
        updated = 0
        chunk_size = 400
        with self.conn:
            if media_keys:
                mk_list = list(media_keys)
                for i in range(0, len(mk_list), chunk_size):
                    chunk = mk_list[i : i + chunk_size]
                    placeholders = ",".join("?" for _ in chunk)
                    cur = self.conn.execute(
                        f"""
                        UPDATE photos
                        SET server_noise_hint = COALESCE(server_noise_hint, ?),
                            updated_at = CURRENT_TIMESTAMP
                        WHERE media_key IN ({placeholders})
                        """,
                        [noise_type, *chunk],
                    )
                    updated += cur.rowcount
            if dedup_keys:
                dk_list = list(dedup_keys)
                for i in range(0, len(dk_list), chunk_size):
                    chunk = dk_list[i : i + chunk_size]
                    placeholders = ",".join("?" for _ in chunk)
                    cur = self.conn.execute(
                        f"""
                        UPDATE photos
                        SET server_noise_hint = COALESCE(server_noise_hint, ?),
                            updated_at = CURRENT_TIMESTAMP
                        WHERE dedup_key IN ({placeholders})
                        """,
                        [noise_type, *chunk],
                    )
                    updated += cur.rowcount
        return updated

    def save_vision_analyses_batch(self, records: list[dict[str, Any]]) -> int:
        if not records:
            return 0
        # Lookup photo location/city hints so FTS5 search indexes places too
        mk_list = [str(r["media_key"]) for r in records]
        geo_hints: dict[str, str] = {}
        for i in range(0, len(mk_list), 500):
            chunk = mk_list[i : i + 500]
            ph = ",".join("?" for _ in chunk)
            for grow in self.conn.execute(
                f"SELECT media_key, location_name, geo_city FROM photos WHERE media_key IN ({ph})",
                chunk,
            ).fetchall():
                geo_hints[str(grow["media_key"])] = " ".join(
                    s for s in (grow["location_name"], grow["geo_city"]) if s
                )

        analysis_rows = []
        for r in records:
            tags_str = json.dumps(r["tags"], ensure_ascii=False)
            raw_search = " ".join(
                str(part)
                for part in (
                    r["visual_summary"],
                    r["theme"],
                    r.get("activity_label") or "",
                    " ".join(str(t) for t in (r.get("tags") or ())),
                    r["suggested_album"],
                    geo_hints.get(str(r["media_key"]), ""),
                )
                if part
            )
            analysis_rows.append(
                (
                    r["media_key"],
                    r["visual_summary"],
                    r.get("primary_domain") or "other",
                    r.get("social_context") or "none",
                    r.get("activity_label") or "",
                    r["theme"],
                    tags_str,
                    r["suggested_album"],
                    r.get("matched_existing_album"),
                    1 if r.get("is_noise") else 0,
                    r.get("noise_type") or "none",
                    float(r["confidence"]),
                    r.get("model_used") or "",
                    fold_turkish_search_text(raw_search),
                )
            )
        # Keep 14 bindings per row under the legacy 999-variable limit.
        # One statement per chunk avoids flushing the FTS5 index for every row.
        with self.write_transaction():
            for start in range(0, len(analysis_rows), 64):
                chunk = analysis_rows[start:start + 64]
                values = ",".join(["(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)"] * len(chunk))
                self.conn.execute(
                    f"""
                    INSERT INTO vision_analyses (
                        media_key, visual_summary, primary_domain, social_context, activity_label,
                        theme, tags_json, suggested_album,
                        matched_existing_album, is_noise, noise_type, confidence, model_used,
                        search_text_folded, analyzed_at
                    )
                    VALUES {values}
                    ON CONFLICT(media_key) DO UPDATE SET
                        visual_summary = excluded.visual_summary,
                        primary_domain = excluded.primary_domain,
                        social_context = excluded.social_context,
                        activity_label = excluded.activity_label,
                        theme = excluded.theme,
                        tags_json = excluded.tags_json,
                        suggested_album = excluded.suggested_album,
                        matched_existing_album = excluded.matched_existing_album,
                        is_noise = excluded.is_noise,
                        noise_type = excluded.noise_type,
                        confidence = excluded.confidence,
                        embedding_blob = NULL,
                        embedding_model = NULL,
                        embedding_dim = NULL,
                        model_used = excluded.model_used,
                        search_text_folded = excluded.search_text_folded,
                        analyzed_at = CURRENT_TIMESTAMP
                    """,
                    [value for row in chunk for value in row],
                )
                placeholders = ",".join("?" for _ in chunk)
                self.conn.execute(
                    f"""UPDATE photos SET status = 'analyzed', error_message = NULL,
                        updated_at = CURRENT_TIMESTAMP WHERE media_key IN ({placeholders})""",
                    [row[0] for row in chunk],
                )
        return len(records)

    def propagate_burst_analyses(
        self,
        *,
        skip_in_albums: bool = True,
        skip_videos: bool = True,
    ) -> int:
        """Copy analysis from analyzed burst representatives to pending burst followers."""
        album_filter = "AND p.in_existing_album = 0" if skip_in_albums else ""
        video_filter = "AND p.is_video = 0" if skip_videos else ""
        cur = self.conn.execute(
            f"""
            SELECT p.media_key AS follower_key,
                   va.visual_summary,
                   va.primary_domain,
                   va.social_context,
                   va.activity_label,
                   va.theme,
                   va.tags_json,
                   va.suggested_album,
                   va.matched_existing_album,
                   va.is_noise,
                   va.noise_type,
                   va.confidence,
                   va.embedding_blob,
                   va.embedding_model,
                   va.embedding_dim,
                   va.search_text_folded,
                   va.model_used
            FROM photos p
            JOIN photos rep
              ON rep.burst_group_id = p.burst_group_id
             AND rep.is_burst_rep = 1
            JOIN vision_analyses va
              ON va.media_key = rep.media_key
            WHERE p.status = 'pending'
              AND p.is_burst_rep = 0
              AND p.burst_group_id IS NOT NULL
              {album_filter}
              {video_filter}
            """
        )
        rows = cur.fetchall()
        if not rows:
            return 0
        insert_rows = [
            (
                r["follower_key"],
                r["visual_summary"],
                r["primary_domain"],
                r["social_context"],
                r["activity_label"],
                r["theme"],
                r["tags_json"],
                r["suggested_album"],
                r["matched_existing_album"],
                r["is_noise"],
                r["noise_type"],
                r["confidence"],
                r["embedding_blob"],
                r["embedding_model"],
                r["embedding_dim"],
                r["search_text_folded"] or "",
                f"burst_inherit:{r['model_used']}",
            )
            for r in rows
        ]
        follower_keys = [(r["follower_key"],) for r in rows]
        with self.conn:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO vision_analyses (
                    media_key, visual_summary, primary_domain, social_context, activity_label,
                    theme, tags_json, suggested_album,
                    matched_existing_album, is_noise, noise_type, confidence,
                    embedding_blob, embedding_model, embedding_dim, search_text_folded, model_used,
                    analyzed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                insert_rows,
            )
            self.conn.executemany(
                """
                UPDATE photos
                SET status = 'analyzed',
                    error_message = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                follower_keys,
            )
        return len(rows)

    def set_scan_state(self, key: str, value: str) -> None:
        with self.write_transaction():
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
                SUM(CASE WHEN is_shared = 0 AND is_thematic_eligible = 1 THEN 1 ELSE 0 END) AS eligible_owned_albums,
                SUM(CASE WHEN is_shared = 0 AND is_thematic_eligible = 1 AND source = 'created_by_tool' THEN 1 ELSE 0 END) AS created_eligible_albums,
                SUM(CASE WHEN is_shared = 0 AND is_thematic_eligible = 1 AND source != 'created_by_tool' THEN 1 ELSE 0 END) AS existing_eligible_albums,
                SUM(CASE WHEN is_shared = 0 AND is_thematic_eligible = 0 THEN 1 ELSE 0 END) AS frozen_owned_albums,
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
        analyzed_count = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM vision_analyses"
        ).fetchone()["cnt"]
        noise_count = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM vision_analyses WHERE is_noise = 1"
        ).fetchone()["cnt"]
        enriched_albums = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM albums WHERE description_enriched IS NOT NULL AND description_enriched != ''"
        ).fetchone()["cnt"]
        people_stats = self.get_people_stats()

        return {
            "total_albums": album_row["total_albums"] or 0,
            "owned_albums": album_row["owned_albums"] or 0,
            "eligible_owned_albums": album_row["eligible_owned_albums"] or 0,
            "created_eligible_albums": album_row["created_eligible_albums"] or 0,
            "existing_eligible_albums": album_row["existing_eligible_albums"] or 0,
            "frozen_owned_albums": album_row["frozen_owned_albums"] or 0,
            "shared_albums": album_row["shared_albums"] or 0,
            "enriched_albums_count": enriched_albums or 0,
            "albumed_dedup_keys": album_photos_count or 0,
            "album_samples_cached": sample_count or 0,
            "total_photos": total_photos,
            "photos_by_status": by_status,
            "pending_burst_duplicates": burst_dups or 0,
            "cached_thumbnails": cached_thumbs or 0,
            "analyzed_count": analyzed_count or 0,
            "noise_count": noise_count or 0,
            "people_clusters_count": people_stats["total_clusters"],
            "people_linked_photos": people_stats["linked_photos"],
        }

    def upsert_people_clusters(
        self,
        clusters: list[RpcPersonCluster],
        *,
        pet_names: list[str] | None = None,
    ) -> int:
        """Persist discovered Google Photos face/pet clusters with stable anonymized alias codes."""
        if not clusters:
            return 0
        pet_name_set = {n.strip().casefold() for n in (pet_names or ()) if n and n.strip()}
        existing_rows = self.conn.execute(
            "SELECT cluster_id, alias_code FROM people_clusters"
        ).fetchall()
        existing_aliases = {str(r["cluster_id"]): str(r["alias_code"]) for r in existing_rows}

        max_person_idx = 0
        max_pet_idx = 0
        for code in existing_aliases.values():
            if code.startswith("PERSON_") and code[7:].isdigit():
                max_person_idx = max(max_person_idx, int(code[7:]))
            elif code.startswith("PET_") and code[4:].isdigit():
                max_pet_idx = max(max_pet_idx, int(code[4:]))

        rows: list[tuple[str, str, str, int, str | None]] = []
        for cl in clusters:
            cid = cl.cluster_id.strip()
            if not cid:
                continue
            dname = (cl.display_name or "").strip()
            is_pet = bool(cl.is_pet or (dname and dname.casefold() in pet_name_set))
            alias = existing_aliases.get(cid)
            if not alias:
                if is_pet:
                    max_pet_idx += 1
                    alias = f"PET_{max_pet_idx:02d}"
                else:
                    max_person_idx += 1
                    alias = f"PERSON_{max_person_idx:02d}"
                existing_aliases[cid] = alias
            rows.append((cid, alias, dname, 1 if is_pet else 0, cl.cover_thumb_url))

        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """
                INSERT INTO people_clusters (
                    cluster_id, alias_code, display_name, is_pet, cover_thumb_url, last_synced_at
                )
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(cluster_id) DO UPDATE SET
                    display_name = CASE
                        WHEN excluded.display_name != '' THEN excluded.display_name
                        ELSE people_clusters.display_name
                    END,
                    is_pet = MAX(people_clusters.is_pet, excluded.is_pet),
                    cover_thumb_url = COALESCE(excluded.cover_thumb_url, people_clusters.cover_thumb_url),
                    last_synced_at = CURRENT_TIMESTAMP
                """,
                rows,
            )
        return len(rows)

    def replace_person_cluster_photos(self, cluster_id: str, dedup_keys: set[str]) -> int:
        """Replace photo_people links for a cluster and update its photo_count."""
        clean_keys = [k for k in dedup_keys if k]
        with self.conn:
            self.conn.execute("DELETE FROM photo_people WHERE cluster_id = ?", (cluster_id,))
            if clean_keys:
                self.conn.executemany(
                    "INSERT OR IGNORE INTO photo_people (dedup_key, cluster_id) VALUES (?, ?)",
                    [(dk, cluster_id) for dk in clean_keys],
                )
            self.conn.execute(
                "UPDATE people_clusters SET photo_count = ?, last_synced_at = CURRENT_TIMESTAMP WHERE cluster_id = ?",
                (len(clean_keys), cluster_id),
            )
        return len(clean_keys)

    def recompute_people_aliases(self) -> None:
        """Ensure every people_clusters row has a non-empty stable alias_code."""
        rows = self.conn.execute(
            "SELECT cluster_id, alias_code, is_pet FROM people_clusters ORDER BY rowid ASC"
        ).fetchall()
        max_person = 0
        max_pet = 0
        missing: list[tuple[str, bool]] = []
        for r in rows:
            code = str(r["alias_code"] or "").strip()
            if code.startswith("PERSON_") and code[7:].isdigit():
                max_person = max(max_person, int(code[7:]))
            elif code.startswith("PET_") and code[4:].isdigit():
                max_pet = max(max_pet, int(code[4:]))
            elif not code:
                missing.append((str(r["cluster_id"]), bool(r["is_pet"])))

        updates: list[tuple[str, str]] = []
        for cid, is_pet in missing:
            if is_pet:
                max_pet += 1
                updates.append((f"PET_{max_pet:02d}", cid))
            else:
                max_person += 1
                updates.append((f"PERSON_{max_person:02d}", cid))
        if updates:
            with self.conn:
                self.conn.executemany(
                    "UPDATE people_clusters SET alias_code = ? WHERE cluster_id = ?",
                    updates,
                )

    def get_people_map_for_dedup_keys(
        self,
        dedup_keys: list[str],
        *,
        send_names: bool = False,
    ) -> dict[str, list[dict[str, Any]]]:
        """Return person/pet cluster entries per dedup_key, anonymized unless send_names=True."""
        if not dedup_keys:
            return {}
        unique_keys = list(dict.fromkeys(k for k in dedup_keys if k))
        result: dict[str, list[dict[str, Any]]] = {}
        for start in range(0, len(unique_keys), 400):
            chunk = unique_keys[start : start + 400]
            placeholders = ",".join("?" for _ in chunk)
            cur = self.conn.execute(
                f"""
                SELECT pp.dedup_key,
                       pc.cluster_id,
                       pc.alias_code,
                       pc.display_name,
                       pc.is_pet,
                       pc.photo_count
                FROM photo_people pp
                JOIN people_clusters pc ON pc.cluster_id = pp.cluster_id
                WHERE pp.dedup_key IN ({placeholders})
                ORDER BY pc.photo_count DESC, pc.alias_code ASC
                """,
                chunk,
            )
            for row in cur.fetchall():
                dname = str(row["display_name"] or "").strip()
                alias = str(row["alias_code"])
                label = dname if (send_names and dname) else alias
                result.setdefault(str(row["dedup_key"]), []).append(
                    {
                        "cluster_id": str(row["cluster_id"]),
                        "alias_code": alias,
                        "label": label,
                        "is_pet": bool(row["is_pet"]),
                        "photo_count": int(row["photo_count"] or 0),
                    }
                )
        return result

    def get_people_stats(self) -> dict[str, int]:
        row = self.conn.execute(
            """
            SELECT COUNT(*) AS total_clusters,
                   SUM(CASE WHEN display_name IS NOT NULL AND display_name != '' THEN 1 ELSE 0 END) AS named_clusters,
                   SUM(CASE WHEN is_pet = 1 THEN 1 ELSE 0 END) AS pet_clusters
            FROM people_clusters
            """
        ).fetchone()
        linked = self.conn.execute(
            "SELECT COUNT(DISTINCT dedup_key) AS cnt FROM photo_people"
        ).fetchone()["cnt"]
        return {
            "total_clusters": int((row["total_clusters"] if row else 0) or 0),
            "named_clusters": int((row["named_clusters"] if row else 0) or 0),
            "pet_clusters": int((row["pet_clusters"] if row else 0) or 0),
            "linked_photos": int(linked or 0),
        }

    def get_analyzed_photos_for_planning(
        self,
        *,
        skip_in_albums: bool = True,
        skip_videos: bool = True,
    ) -> list[sqlite3.Row]:
        """Return analyzed/planned photos joined with vision_analyses for Phase 3 clustering."""
        album_filter = "AND p.in_existing_album = 0" if skip_in_albums else ""
        video_filter = "AND p.is_video = 0" if skip_videos else ""
        cur = self.conn.execute(
            f"""
            SELECT p.media_key,
                   p.dedup_key,
                   p.location_name,
                   p.geo_city,
                   p.geo_country_code,
                   p.geo_country_name,
                   p.distance_from_home_km,
                   p.mobility_state,
                   p.taken_at_ms,
                   p.geo_lat,
                   p.geo_lon,
                   p.file_name,
                   p.status,
                   p.is_video,
                   p.is_favorite,
                   p.source_hint,
                   p.sharpness_score,
                   p.res_width,
                   p.res_height,
                   va.visual_summary,
                   va.primary_domain,
                   va.social_context,
                   va.activity_label,
                   va.theme,
                   va.tags_json,
                   va.suggested_album,
                   va.matched_existing_album,
                   va.is_noise,
                   va.noise_type,
                   va.confidence,
                   va.embedding_blob,
                   va.embedding_model,
                   va.embedding_dim
            FROM photos p
            JOIN vision_analyses va ON va.media_key = p.media_key
            WHERE p.status IN ('analyzed', 'planned')
              {album_filter}
              {video_filter}
            ORDER BY p.discovered_at ASC, p.media_key ASC
            """
        )
        return cur.fetchall()

    def get_target_albums_for_planning(
        self,
        *,
        include_shared: bool = False,
        only_eligible: bool = True,
        exclude_noise_albums: bool = True,
    ) -> list[sqlite3.Row]:
        """Return existing candidate target albums (owned & eligible only unless overridden)."""
        clauses: list[str] = []
        if not include_shared:
            clauses.append("is_shared = 0")
        if only_eligible:
            clauses.append("is_thematic_eligible = 1")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        cur = self.conn.execute(
            f"""
            SELECT album_media_key, title, item_count, is_shared,
                   description_enriched, centroid_blob, embedding_model, embedding_dim
            FROM albums
            {where_sql}
            ORDER BY item_count DESC, title ASC
            """
        )
        rows = cur.fetchall()
        if exclude_noise_albums:
            rows = [r for r in rows if not is_noise_album_title(r["title"])]
        return rows

    def get_all_albums_for_audit(self) -> list[sqlite3.Row]:
        """Return all synced albums with timestamps, embedding provenance, and centroid blobs for offline auditing."""
        cur = self.conn.execute(
            """
            SELECT album_media_key, title, item_count, is_shared, is_thematic_eligible,
                   source, start_ts_ms, end_ts_ms, modified_ts_ms, description_enriched,
                   centroid_blob, embedding_model, embedding_dim
            FROM albums
            ORDER BY item_count DESC, title ASC
            """
        )
        return cur.fetchall()

    def get_album_dedup_key_sets(self) -> dict[str, set[str]]:
        """Return {album_media_key: {dedup_key, ...}} from album_photos for set-overlap auditing."""
        cur = self.conn.execute(
            """
            SELECT album_media_key, dedup_key
            FROM album_photos
            WHERE dedup_key IS NOT NULL AND dedup_key != ''
            """
        )
        sets: dict[str, set[str]] = {}
        for row in cur.fetchall():
            sets.setdefault(str(row["album_media_key"]), set()).add(str(row["dedup_key"]))
        return sets

    def update_photo_embeddings_batch(
        self,
        items: list[tuple[bytes, str]],
        *,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
    ) -> int:
        """Persist serialized float32 embeddings and provenance into vision_analyses."""
        if not items:
            return 0
        rows = [
            (
                blob,
                embedding_model,
                embedding_dim if embedding_dim is not None else (len(blob) // 4),
                mkey,
            )
            for blob, mkey in items
        ]
        with self.write_transaction():
            self.conn.executemany(
                """
                UPDATE vision_analyses
                SET embedding_blob = ?,
                    embedding_model = COALESCE(?, embedding_model),
                    embedding_dim = ?
                WHERE media_key = ?
                """,
                rows,
            )
        return len(items)

    def update_album_centroid(
        self,
        album_media_key: str,
        centroid_blob: bytes,
        *,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
    ) -> None:
        """Persist serialized float32 multi-sample centroid and provenance into albums."""
        eff_dim = embedding_dim if embedding_dim is not None else (len(centroid_blob) // 4)
        with self.conn:
            self.conn.execute(
                """
                UPDATE albums
                SET centroid_blob = ?,
                    embedding_model = COALESCE(?, embedding_model),
                    embedding_dim = ?
                WHERE album_media_key = ?
                """,
                (centroid_blob, embedding_model, eff_dim, album_media_key),
            )

    def get_analyses_needing_taxonomy_backfill(
        self,
        *,
        limit: int | None = None,
        skip_videos: bool = True,
    ) -> list[sqlite3.Row]:
        """Return non-noise vision_analyses rows still missing structured taxonomy fields."""
        video_filter = "AND p.is_video = 0" if skip_videos else ""
        limit_sql = f"LIMIT {int(limit)}" if limit is not None else ""
        cur = self.conn.execute(
            f"""
            SELECT va.media_key,
                   va.visual_summary,
                   va.theme,
                   va.tags_json,
                   va.suggested_album,
                   p.location_name,
                   p.geo_city
            FROM vision_analyses va
            JOIN photos p ON p.media_key = va.media_key
            WHERE va.is_noise = 0
              AND va.primary_domain = 'other'
              AND (va.activity_label IS NULL OR va.activity_label = '')
              {video_filter}
            ORDER BY va.analyzed_at ASC, va.media_key ASC
            {limit_sql}
            """
        )
        return cur.fetchall()

    def update_taxonomy_backfill_batch(
        self,
        records: list[dict[str, str]],
        *,
        invalidate_embeddings: bool = True,
    ) -> int:
        """Update primary_domain, social_context, and activity_label from text backfill."""
        if not records:
            return 0
        media_keys = [r["media_key"] for r in records]
        placeholders = ",".join("?" for _ in media_keys)
        existing_meta: dict[str, sqlite3.Row] = {}
        for row in self.conn.execute(
            f"""
            SELECT va.media_key, va.visual_summary, va.theme, va.tags_json,
                   va.suggested_album, p.location_name, p.geo_city
            FROM vision_analyses va
            LEFT JOIN photos p ON p.media_key = va.media_key
            WHERE va.media_key IN ({placeholders})
            """,
            media_keys,
        ).fetchall():
            existing_meta[str(row["media_key"])] = row

        rows = []
        for r in records:
            mk = r["media_key"]
            ex = existing_meta.get(mk)
            raw_parts = [
                str(ex["visual_summary"] or "") if ex else "",
                str(ex["theme"] or "") if ex else "",
                str(r["activity_label"] or ""),
                str(ex["tags_json"] or "") if ex else "",
                str(ex["suggested_album"] or "") if ex else "",
                str(ex["location_name"] or "") if ex else "",
                str(ex["geo_city"] or "") if ex else "",
            ]
            folded = fold_turkish_search_text(" ".join(p for p in raw_parts if p))
            rows.append(
                (
                    r["primary_domain"],
                    r["social_context"],
                    r["activity_label"],
                    folded,
                    mk,
                )
            )
        sql = (
            """
            UPDATE vision_analyses
            SET primary_domain = ?,
                social_context = ?,
                activity_label = ?,
                search_text_folded = ?,
                embedding_blob = NULL,
                embedding_model = NULL,
                embedding_dim = NULL
            WHERE media_key = ?
            """
            if invalidate_embeddings
            else """
            UPDATE vision_analyses
            SET primary_domain = ?,
                social_context = ?,
                activity_label = ?,
                search_text_folded = ?
            WHERE media_key = ?
            """
        )
        with self.conn:
            self.conn.executemany(sql, rows)
        return len(rows)

    def get_cleanable_thumbnail_paths(self) -> list[tuple[str, str]]:
        """Return (media_key, thumb_path) for completed/skipped items whose thumbnails can be pruned."""
        cur = self.conn.execute(
            """
            SELECT media_key, thumb_path
            FROM photos
            WHERE status IN ('organized', 'skipped', 'skipped_video')
              AND thumb_path IS NOT NULL
              AND thumb_path != ''
            """
        )
        return [(str(r["media_key"]), str(r["thumb_path"])) for r in cur.fetchall()]

    def clear_thumb_paths_for_keys(self, media_keys: list[str]) -> int:
        """Clear thumb_path in SQLite after cached thumbnails are pruned by cleanup."""
        if not media_keys:
            return 0
        with self.conn:
            self.conn.executemany(
                "UPDATE photos SET thumb_path = NULL WHERE media_key = ?",
                [(k,) for k in media_keys],
            )
        return len(media_keys)

    def record_user_feedback_batch(
        self,
        entries: list[tuple[str, str, str | None, str]],
    ) -> int:
        """Persist human preview edits: (media_key, feedback_type, album_key, album_title)."""
        if not entries:
            return 0
        cleaned = [
            (str(mk), str(ft), ak, str(at or "").strip())
            for mk, ft, ak, at in entries
        ]
        with self.write_transaction():
            # SQLite timestamps have second resolution. Replace the previous decision
            # so a rapid A -> B -> A round trip cannot leave B as the winner.
            self.conn.executemany(
                "DELETE FROM user_feedback WHERE media_key=? AND feedback_type IN ('prefer_album','exclude')",
                [(mk,) for mk, ft, _, _ in cleaned if ft in ("prefer_album", "exclude")],
            )
            self.conn.executemany(
                """
                INSERT INTO user_feedback (
                    media_key, feedback_type, target_album_key, target_album_title
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(media_key, feedback_type, target_album_title) DO UPDATE SET
                    target_album_key = COALESCE(excluded.target_album_key, user_feedback.target_album_key),
                    created_at = CURRENT_TIMESTAMP
                """,
                cleaned,
            )
        return len(cleaned)

    def get_user_feedback_maps(
        self,
    ) -> tuple[dict[str, tuple[str | None, str]], dict[str, set[str]], set[str]]:
        """Return (preferred_by_media, rejected_titles_lower_by_media, excluded_media_keys)."""
        rows = self.conn.execute(
            """
            SELECT media_key, feedback_type, target_album_key, target_album_title
            FROM user_feedback
            ORDER BY created_at ASC, rowid ASC
            """
        ).fetchall()
        preferred: dict[str, tuple[str | None, str]] = {}
        rejected: dict[str, set[str]] = {}
        excluded: set[str] = set()
        for r in rows:
            mk = str(r["media_key"])
            ft = str(r["feedback_type"])
            at = str(r["target_album_title"] or "").strip()
            ak = str(r["target_album_key"]) if r["target_album_key"] else None
            if ft == "exclude":
                excluded.add(mk)
                preferred.pop(mk, None)
            elif ft == "prefer_album" and at:
                preferred[mk] = (ak, at)
                if mk in rejected:
                    rejected[mk].discard(at.lower())
                excluded.discard(mk)
            elif ft == "reject_album" and at:
                rejected.setdefault(mk, set()).add(at.lower())
        return preferred, rejected, excluded

    def organized_feedback_vectors(self, model: str, dim: int) -> dict[str, bytes]:
        """Load at most 512 compatible, explicitly corrected examples outside the queue."""
        rows = self.conn.execute(
            """
            SELECT f.media_key, v.embedding_blob
            FROM user_feedback f JOIN photos p USING(media_key)
            JOIN vision_analyses v USING(media_key)
            WHERE p.status='organized' AND p.is_owned=1 AND p.is_archived=0 AND v.is_noise=0
              AND f.feedback_type='prefer_album' AND v.embedding_model=?
              AND v.embedding_dim=? AND length(v.embedding_blob)=?
            ORDER BY f.created_at DESC, f.rowid DESC LIMIT 512
            """,
            (model, dim, 4 * dim),
        )
        return {row["media_key"]: row["embedding_blob"] for row in rows}

    def log_api_usage(
        self,
        *,
        phase: str,
        operation: str,
        model_name: str,
        provider: str = "gemini",
        request_count: int = 1,
        item_count: int = 0,
        fallback_count: int = 0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cached_tokens: int = 0,
        cost_usd: float = 0.0,
        latency_ms: int = 0,
        routed_local_count: int = 0,
        saved_api_calls: int = 0,
    ) -> None:
        """Record API call, token, cache, and cost telemetry for quota observability."""
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO api_usage_log (
                    phase, operation, model_name, provider,
                    request_count, item_count, fallback_count,
                    input_tokens, output_tokens, cached_tokens,
                    cost_usd, latency_ms, routed_local_count, saved_api_calls
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    phase,
                    operation,
                    model_name,
                    provider,
                    max(0, int(request_count)),
                    max(0, int(item_count)),
                    max(0, int(fallback_count)),
                    max(0, int(input_tokens)),
                    max(0, int(output_tokens)),
                    max(0, int(cached_tokens)),
                    max(0.0, float(cost_usd)),
                    max(0, int(latency_ms)),
                    max(0, int(routed_local_count)),
                    max(0, int(saved_api_calls)),
                ),
            )

    def get_llm_decision_cache(self, cache_key: str) -> dict[str, Any] | None:
        """Fetch a cached structured LLM decision by deterministic SHA-256 key."""
        row = self.conn.execute(
            "SELECT response_json, model_name FROM llm_decision_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if row is None:
            return None
        try:
            parsed = json.loads(row["response_json"])
        except Exception:
            return None
        return parsed if isinstance(parsed, dict) else {"value": parsed}

    def put_llm_decision_cache(
        self,
        cache_key: str,
        *,
        operation: str,
        model_name: str,
        response_obj: Any,
    ) -> None:
        """Persist a deterministic LLM decision cache entry."""
        payload = json.dumps(response_obj, ensure_ascii=False, sort_keys=True)
        with self.write_transaction():
            self.conn.execute(
                """
                INSERT INTO llm_decision_cache (cache_key, operation, model_name, response_json, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(cache_key) DO UPDATE SET
                    model_name = excluded.model_name,
                    response_json = excluded.response_json,
                    created_at = CURRENT_TIMESTAMP
                """,
                (cache_key, operation, model_name, payload),
            )

    def get_api_usage_summary(self, *, hours: int = 24) -> list[dict[str, Any]]:
        """Return aggregated API usage stats for the last `hours` hours."""
        rows = self.conn.execute(
            """
            SELECT
                phase,
                operation,
                model_name,
                SUM(request_count) AS requests,
                SUM(item_count) AS items,
                SUM(fallback_count) AS fallbacks
            FROM api_usage_log
            WHERE created_at >= datetime('now', ?)
            GROUP BY phase, operation, model_name
            ORDER BY requests DESC
            """,
            (f"-{max(1, int(hours))} hours",),
        ).fetchall()
        return [dict(r) for r in rows]

    def replace_plan_actions(
        self,
        plan_run_id: str,
        actions: list[PlanActionItem],
    ) -> int:
        """Persist pending Phase 3 plan actions without overwriting completed executions."""
        rows = [
            (
                plan_run_id,
                a.media_key,
                a.action_type,
                a.target_album_title,
                a.target_album_key,
                a.similarity_score,
            )
            for a in actions
        ]
        planned_keys = [(a.media_key,) for a in actions]
        with self.write_transaction():
            self.conn.execute("DELETE FROM plan_actions WHERE execution_status != 'completed'")
            if rows:
                self.conn.executemany(
                    """
                    INSERT INTO plan_actions (
                        plan_run_id, media_key, action_type, target_album_title,
                        target_album_key, similarity_score, execution_status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'pending')
                    ON CONFLICT(media_key) DO UPDATE SET
                        plan_run_id = excluded.plan_run_id,
                        action_type = excluded.action_type,
                        target_album_title = excluded.target_album_title,
                        target_album_key = excluded.target_album_key,
                        similarity_score = excluded.similarity_score,
                        execution_status = 'pending',
                        error_log = NULL
                    WHERE plan_actions.execution_status != 'completed'
                    """,
                    rows,
                )
                self.conn.executemany(
                    """
                    UPDATE photos
                    SET status = 'planned',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE media_key = ? AND status IN ('analyzed', 'skipped_video')
                    """,
                    planned_keys,
                )
        return len(rows)

    def get_skipped_videos_for_matching(self, limit: int = 5000) -> list[sqlite3.Row]:
        """Return unorganized skipped_video rows that have capture timestamps for temporal/spatial matching."""
        return self.conn.execute(
            """
            SELECT media_key, dedup_key, file_name, taken_at_ms, geo_lat, geo_lon, location_name
            FROM photos
            WHERE status = 'skipped_video'
              AND in_existing_album = 0
              AND taken_at_ms IS NOT NULL
            ORDER BY taken_at_ms ASC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        ).fetchall()

    def get_organized_album_anchors(self, limit: int = 15000) -> list[dict[str, Any]]:
        """Return timestamped, geotagged organized photos linked to eligible albums as matching anchors."""
        rows = self.conn.execute(
            """
            SELECT p.taken_at_ms, p.geo_lat, p.geo_lon,
                   pa.target_album_key, pa.target_album_title
            FROM plan_actions pa
            JOIN photos p ON p.media_key = pa.media_key
            JOIN albums a ON a.album_media_key = pa.target_album_key
            WHERE pa.execution_status = 'completed'
              AND pa.action_type IN ('add_to_existing', 'create_and_add')
              AND pa.target_album_title IS NOT NULL
              AND p.taken_at_ms IS NOT NULL
              AND a.is_shared = 0
              AND a.is_thematic_eligible = 1
            ORDER BY p.taken_at_ms DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        ).fetchall()
        return [
            {
                "taken_at_ms": int(r["taken_at_ms"]),
                "geo_lat": float(r["geo_lat"]) if r["geo_lat"] is not None else None,
                "geo_lon": float(r["geo_lon"]) if r["geo_lon"] is not None else None,
                "action_type": "add_to_existing",
                "target_album_key": str(r["target_album_key"]),
                "target_album_title": str(r["target_album_title"]),
            }
            for r in rows
        ]

    def sync_plan_actions_for_execution(
        self,
        plan_run_id: str,
        actions: list[PlanActionItem],
    ) -> int:
        """Upsert non-completed plan actions from an edited/loaded plan.json before Phase 4 execution."""
        if not actions:
            return 0
        rows = [
            (
                plan_run_id,
                a.media_key,
                a.action_type,
                a.target_album_title,
                a.target_album_key,
                a.similarity_score,
            )
            for a in actions
        ]
        with self.write_transaction():
            self.conn.executemany(
                """
                INSERT INTO plan_actions (
                    plan_run_id, media_key, action_type, target_album_title,
                    target_album_key, similarity_score, execution_status
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
                ON CONFLICT(media_key) DO UPDATE SET
                    plan_run_id = excluded.plan_run_id,
                    action_type = excluded.action_type,
                    target_album_title = excluded.target_album_title,
                    target_album_key = excluded.target_album_key,
                    similarity_score = excluded.similarity_score,
                    error_log = NULL
                WHERE plan_actions.execution_status != 'completed'
                """,
                rows,
            )
        return len(rows)

    def get_completed_plan_media_keys(self) -> set[str]:
        """Return media_keys already organized or completed in plan_actions."""
        cur = self.conn.execute(
            """
            SELECT media_key FROM photos WHERE status = 'organized'
            UNION
            SELECT media_key FROM plan_actions WHERE execution_status = 'completed'
            """
        )
        return {row[0] for row in cur.fetchall()}

    def get_previous_pending_assignments(self) -> dict[str, tuple[str, str | None]]:
        """Return {media_key: (action_type, target_album_key)} from previous non-completed plan_actions."""
        cur = self.conn.execute(
            """
            SELECT media_key, action_type, target_album_key
            FROM plan_actions
            WHERE execution_status != 'completed'
              AND action_type = 'add_to_existing'
              AND target_album_key IS NOT NULL
            """
        )
        return {
            str(row["media_key"]): (str(row["action_type"]), str(row["target_album_key"]))
            for row in cur.fetchall()
        }

    def get_pending_micro_clusters(self) -> list[dict[str, Any]]:
        """Load buffered sub-threshold micro-clusters awaiting incremental graduation (GO-009)."""
        cur = self.conn.execute(
            """
            SELECT cluster_sig, archetype, primary_domain, suggested_title,
                   member_keys_json, member_count, target_min_size,
                   centroid_blob, last_updated_run_id, updated_at
            FROM pending_micro_clusters
            ORDER BY member_count DESC, cluster_sig ASC
            """
        )
        results: list[dict[str, Any]] = []
        for row in cur.fetchall():
            try:
                keys = json.loads(row["member_keys_json"] or "[]")
            except Exception:
                keys = []
            results.append(
                {
                    "cluster_sig": str(row["cluster_sig"]),
                    "archetype": str(row["archetype"] or "ongoing_theme"),
                    "primary_domain": str(row["primary_domain"] or "other"),
                    "suggested_title": str(row["suggested_title"] or ""),
                    "member_keys": [str(k) for k in keys if k],
                    "member_count": int(row["member_count"] or 0),
                    "target_min_size": int(row["target_min_size"] or 18),
                    "centroid_blob": row["centroid_blob"],
                    "last_updated_run_id": row["last_updated_run_id"],
                }
            )
        return results

    def replace_pending_micro_clusters(
        self,
        plan_run_id: str,
        entries: list[dict[str, Any]],
    ) -> int:
        """Atomically replace the pending_micro_clusters accumulation buffer."""
        rows = [
            (
                str(e["cluster_sig"]),
                str(e.get("archetype") or "ongoing_theme"),
                str(e.get("primary_domain") or "other"),
                str(e.get("suggested_title") or ""),
                json.dumps(list(e.get("member_keys") or []), ensure_ascii=False),
                int(e.get("member_count") or len(e.get("member_keys") or [])),
                int(e.get("target_min_size") or 18),
                e.get("centroid_blob"),
                plan_run_id,
            )
            for e in entries
        ]
        with self.write_transaction():
            self.conn.execute("DELETE FROM pending_micro_clusters")
            if rows:
                self.conn.executemany(
                    """
                    INSERT INTO pending_micro_clusters (
                        cluster_sig, archetype, primary_domain, suggested_title,
                        member_keys_json, member_count, target_min_size,
                        centroid_blob, last_updated_run_id, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    """,
                    rows,
                )
        return len(rows)

    def get_album_by_key(self, album_media_key: str) -> sqlite3.Row | None:
        cur = self.conn.execute(
            """
            SELECT album_media_key, title, item_count, is_shared, is_thematic_eligible, source
            FROM albums
            WHERE album_media_key = ?
            """,
            (album_media_key,),
        )
        return cur.fetchone()

    def get_album_by_title(self, title: str, *, include_shared: bool = False) -> sqlite3.Row | None:
        shared_clause = "" if include_shared else "AND is_shared = 0"
        cur = self.conn.execute(
            f"""
            SELECT album_media_key, title, item_count, is_shared, is_thematic_eligible, source
            FROM albums
            WHERE LOWER(title) = LOWER(?)
            {shared_clause}
            ORDER BY CASE WHEN source = 'created_by_tool' THEN 0 ELSE 1 END, item_count DESC
            LIMIT 1
            """,
            (title.strip(),),
        )
        return cur.fetchone()

    def register_created_album(self, album_media_key: str, title: str) -> None:
        url = f"https://photos.google.com/album/{album_media_key}"
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO albums (
                    album_media_key, title, url, item_count, is_shared, is_thematic_eligible,
                    source, last_synced_at
                )
                VALUES (?, ?, ?, 0, 0, 1, 'created_by_tool', CURRENT_TIMESTAMP)
                ON CONFLICT(album_media_key) DO UPDATE SET
                    title = excluded.title,
                    is_thematic_eligible = 1,
                    last_synced_at = CURRENT_TIMESTAMP
                """,
                (album_media_key, title, url),
            )

    def mark_actions_completed(
        self,
        media_keys: list[str],
        *,
        target_album_key: str,
        target_album_title: str,
        dedup_map: dict[str, str] | None = None,
    ) -> int:
        if not media_keys:
            return 0
        key_rows = [(k,) for k in media_keys]
        pa_rows = [(target_album_key, target_album_title, k) for k in media_keys]
        ap_rows = [
            (target_album_key, dedup_map[k])
            for k in media_keys
            if dedup_map and k in dedup_map and dedup_map[k]
        ]
        with self.write_transaction():
            self.conn.executemany(
                """
                UPDATE plan_actions
                SET execution_status = 'completed',
                    target_album_key = ?,
                    target_album_title = ?,
                    executed_at = CURRENT_TIMESTAMP,
                    error_log = NULL
                WHERE media_key = ?
                """,
                pa_rows,
            )
            self.conn.executemany(
                """
                UPDATE photos
                SET status = 'organized',
                    in_existing_album = 1,
                    error_message = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                key_rows,
            )
            self.conn.execute(
                """
                UPDATE albums
                SET item_count = COALESCE(item_count, 0) + ?,
                    last_synced_at = CURRENT_TIMESTAMP
                WHERE album_media_key = ?
                """,
                (len(media_keys), target_album_key),
            )
            if ap_rows:
                self.conn.executemany(
                    """
                    INSERT OR IGNORE INTO album_photos (album_media_key, dedup_key)
                    VALUES (?, ?)
                    """,
                    ap_rows,
                )
        return len(media_keys)

    def mark_actions_failed(self, media_keys: list[str], error_message: str) -> int:
        if not media_keys:
            return 0
        pa_rows = [(error_message, k) for k in media_keys]
        with self.write_transaction():
            self.conn.executemany(
                """
                UPDATE plan_actions
                SET execution_status = 'failed',
                    error_log = ?
                WHERE media_key = ?
                """,
                pa_rows,
            )
            self.conn.executemany(
                """
                UPDATE photos
                SET error_message = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                pa_rows,
            )
        return len(media_keys)

    def mark_actions_skipped(self, media_keys: list[str]) -> int:
        if not media_keys:
            return 0
        rows = [(k,) for k in media_keys]
        with self.write_transaction():
            self.conn.executemany(
                """
                UPDATE plan_actions
                SET action_type = 'skip',
                    target_album_title = NULL,
                    target_album_key = NULL,
                    execution_status = 'completed',
                    executed_at = CURRENT_TIMESTAMP,
                    error_log = NULL
                WHERE media_key = ?
                """,
                rows,
            )
            self.conn.executemany(
                """
                UPDATE photos
                SET status = 'skipped',
                    updated_at = CURRENT_TIMESTAMP
                WHERE media_key = ?
                """,
                rows,
            )
        return len(media_keys)

    def get_photo_preview_metadata(self, media_keys: list[str]) -> dict[str, dict[str, Any]]:
        """Fetch thumbnail path, file metadata, and vision summary for plan preview cards."""
        if not media_keys:
            return {}
        unique_keys = list(dict.fromkeys(media_keys))
        meta: dict[str, dict[str, Any]] = {}
        chunk_size = 500
        for start in range(0, len(unique_keys), chunk_size):
            chunk = unique_keys[start : start + chunk_size]
            placeholders = ",".join("?" for _ in chunk)
            cur = self.conn.execute(
                f"""
                SELECT p.media_key,
                       p.thumb_path,
                       p.file_name,
                       p.location_name,
                       p.is_video,
                       p.url,
                       va.visual_summary,
                       va.theme,
                       va.confidence
                FROM photos p
                LEFT JOIN vision_analyses va ON va.media_key = p.media_key
                WHERE p.media_key IN ({placeholders})
                """,
                chunk,
            )
            for row in cur.fetchall():
                meta[str(row["media_key"])] = {
                    "thumb_path": row["thumb_path"],
                    "file_name": row["file_name"],
                    "location_name": row["location_name"],
                    "is_video": bool(row["is_video"]),
                    "url": row["url"],
                    "visual_summary": row["visual_summary"],
                    "theme": row["theme"],
                    "confidence": row["confidence"],
                }
        return meta

    def get_completed_run_history(self, limit: int = 10) -> list[dict[str, Any]]:
        """Summarize recorded plan runs grouped by plan_run_id."""
        cur = self.conn.execute(
            """
            SELECT plan_run_id,
                   COUNT(*) AS total_actions,
                   SUM(CASE WHEN execution_status = 'completed' THEN 1 ELSE 0 END) AS completed_actions,
                   SUM(CASE WHEN execution_status = 'pending' THEN 1 ELSE 0 END) AS pending_actions,
                   SUM(CASE WHEN execution_status = 'failed' THEN 1 ELSE 0 END) AS failed_actions,
                   MAX(executed_at) AS last_executed_at
            FROM plan_actions
            GROUP BY plan_run_id
            ORDER BY COALESCE(MAX(executed_at), '') DESC, plan_run_id DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        )
        return [
            {
                "plan_run_id": str(row["plan_run_id"]),
                "total_actions": int(row["total_actions"] or 0),
                "completed_actions": int(row["completed_actions"] or 0),
                "pending_actions": int(row["pending_actions"] or 0),
                "failed_actions": int(row["failed_actions"] or 0),
                "last_executed_at": row["last_executed_at"],
            }
            for row in cur.fetchall()
        ]

    def search_photos_fts(
        self,
        query: str,
        *,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Turkish-aware external-content FTS5 search with BM25 ranking and bounded typo fallback (WP-3.2).
        """
        folded = fold_turkish_search_text(query)
        tokens = [t for t in re.findall(r"[a-z0-9]+", folded) if len(t) >= 2]
        if not tokens:
            return []

        eff_limit = max(1, min(int(limit), 200))
        fts_expr = " AND ".join(f'"{tok}"*' for tok in tokens[:8])
        cur = self.conn.execute(
            """
            SELECT va.media_key,
                   va.visual_summary,
                   va.theme,
                   va.primary_domain,
                   va.activity_label,
                   va.suggested_album,
                   va.confidence,
                   va.is_noise,
                   p.thumb_path,
                   p.file_name,
                   p.location_name,
                   p.geo_city,
                   p.taken_at_ms,
                   p.url,
                   bm25(vision_fts) AS rank_score
            FROM vision_fts
            JOIN vision_analyses va ON va.rowid = vision_fts.rowid
            LEFT JOIN photos p ON p.media_key = va.media_key
            WHERE vision_fts MATCH ?
            ORDER BY rank_score ASC
            LIMIT ?
            """,
            (fts_expr, eff_limit),
        )
        rows = cur.fetchall()
        if rows:
            return [
                {
                    "media_key": str(r["media_key"]),
                    "visual_summary": str(r["visual_summary"] or ""),
                    "theme": str(r["theme"] or ""),
                    "primary_domain": str(r["primary_domain"] or "other"),
                    "activity_label": str(r["activity_label"] or ""),
                    "suggested_album": str(r["suggested_album"] or ""),
                    "confidence": float(r["confidence"] or 0.0),
                    "is_noise": bool(r["is_noise"]),
                    "thumb_path": r["thumb_path"],
                    "file_name": r["file_name"],
                    "location_name": r["location_name"],
                    "geo_city": r["geo_city"],
                    "taken_at_ms": r["taken_at_ms"],
                    "url": r["url"],
                    "match_mode": "fts5_bm25",
                    "score": round(-float(r["rank_score"] or 0.0), 4),
                }
                for r in rows
            ]

        # Bounded typo-tolerant fallback (for minor misspellings like "kapadoka" -> "kapadokya")
        long_tokens = [t for t in tokens if len(t) >= 4]
        if not long_tokens:
            return []
        cand_cur = self.conn.execute(
            """
            SELECT va.media_key, va.visual_summary, va.theme, va.primary_domain,
                   va.activity_label, va.suggested_album, va.confidence, va.is_noise,
                   va.search_text_folded, p.thumb_path, p.file_name,
                   p.location_name, p.geo_city, p.taken_at_ms, p.url
            FROM vision_analyses va
            LEFT JOIN photos p ON p.media_key = va.media_key
            LIMIT 1500
            """
        )
        scored: list[tuple[float, sqlite3.Row]] = []
        for r in cand_cur.fetchall():
            words = set(re.findall(r"[a-z0-9]{3,}", str(r["search_text_folded"] or "")))
            if not words:
                continue
            token_best: list[float] = []
            for qt in long_tokens:
                best = max((SequenceMatcher(None, qt, w).ratio() for w in words), default=0.0)
                token_best.append(best)
            avg_sim = sum(token_best) / len(token_best)
            if avg_sim >= 0.78:
                scored.append((avg_sim, r))

        scored.sort(key=lambda pair: -pair[0])
        return [
            {
                "media_key": str(r["media_key"]),
                "visual_summary": str(r["visual_summary"] or ""),
                "theme": str(r["theme"] or ""),
                "primary_domain": str(r["primary_domain"] or "other"),
                "activity_label": str(r["activity_label"] or ""),
                "suggested_album": str(r["suggested_album"] or ""),
                "confidence": float(r["confidence"] or 0.0),
                "is_noise": bool(r["is_noise"]),
                "thumb_path": r["thumb_path"],
                "file_name": r["file_name"],
                "location_name": r["location_name"],
                "geo_city": r["geo_city"],
                "taken_at_ms": r["taken_at_ms"],
                "url": r["url"],
                "match_mode": "fuzzy_typo",
                "score": round(float(sim), 4),
            }
            for sim, r in scored[:eff_limit]
        ]

    def maintain_fts_index(self, *, merge_pages: int = 200) -> dict[str, Any]:
        """Run non-blocking incremental FTS5 merge and integrity-check (GO-019)."""
        integrity_ok = True
        error_msg = ""
        try:
            with self.write_transaction():
                self.conn.execute(
                    "INSERT INTO vision_fts(vision_fts, rank) VALUES('merge', ?)",
                    (max(16, int(merge_pages)),),
                )
            self.conn.execute("INSERT INTO vision_fts(vision_fts) VALUES('integrity-check')")
        except sqlite3.DatabaseError as exc:
            integrity_ok = False
            error_msg = str(exc)
        return {"fts_integrity_ok": integrity_ok, "error": error_msg}

    def record_health_snapshot(
        self,
        *,
        health_score: int,
        total_photos: int,
        organized_ratio: float,
        metadata_ratio: float,
        details: dict[str, Any] | None = None,
    ) -> int:
        """Persist a point-in-time Library Health Score snapshot for trend analytics."""
        with self.write_transaction():
            cur = self.conn.execute(
                """
                INSERT INTO library_health_snapshots (
                    health_score, total_photos, organized_ratio, metadata_ratio, detail_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(max(0, min(100, health_score))),
                    int(total_photos),
                    round(float(organized_ratio), 4),
                    round(float(metadata_ratio), 4),
                    json.dumps(details or {}, ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid or 0)

    def get_health_snapshots(self, *, limit: int = 12) -> list[dict[str, Any]]:
        """Return recent Library Health Score trend snapshots (most recent first)."""
        cur = self.conn.execute(
            """
            SELECT id, health_score, total_photos, organized_ratio, metadata_ratio, detail_json, created_at
            FROM library_health_snapshots
            ORDER BY id DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        )
        out: list[dict[str, Any]] = []
        for row in cur.fetchall():
            try:
                det = json.loads(row["detail_json"] or "{}")
            except Exception:
                det = {}
            out.append(
                {
                    "id": int(row["id"]),
                    "health_score": int(row["health_score"]),
                    "total_photos": int(row["total_photos"]),
                    "organized_ratio": float(row["organized_ratio"]),
                    "metadata_ratio": float(row["metadata_ratio"]),
                    "details": det,
                    "created_at": str(row["created_at"] or ""),
                }
            )
        return out

    def get_analytics_summary(self) -> dict[str, Any]:
        """Compute 53x7 calendar activity heatmap, domain breakdown, and API savings analytics."""
        now_utc = datetime.now(UTC).date()
        start_day = now_utc - timedelta(days=370)  # 53 * 7 = 371 days
        start_ms = int(datetime(start_day.year, start_day.month, start_day.day, tzinfo=UTC).timestamp() * 1000)

        day_counts: dict[str, int] = {}
        for row in self.conn.execute(
            "SELECT taken_at_ms FROM photos WHERE taken_at_ms IS NOT NULL AND taken_at_ms >= ?",
            (start_ms,),
        ).fetchall():
            ts_ms = int(row["taken_at_ms"])
            d_str = datetime.fromtimestamp(ts_ms / 1000.0, tz=UTC).date().isoformat()
            day_counts[d_str] = day_counts.get(d_str, 0) + 1

        heatmap_days: list[dict[str, Any]] = []
        for offset in range(371):
            d = start_day + timedelta(days=offset)
            iso = d.isoformat()
            heatmap_days.append({"date": iso, "count": day_counts.get(iso, 0)})

        domain_rows = self.conn.execute(
            """
            SELECT primary_domain, COUNT(*) AS cnt
            FROM vision_analyses
            WHERE is_noise = 0
            GROUP BY primary_domain
            ORDER BY cnt DESC
            """
        ).fetchall()
        domains = {str(r["primary_domain"] or "other"): int(r["cnt"]) for r in domain_rows}

        prefilter_saved = int(
            self.conn.execute(
                """
                SELECT COUNT(*) FROM vision_analyses
                WHERE model_used LIKE '%prefilter%' OR model_used LIKE '%local%' OR model_used LIKE '%burst%'
                """
            ).fetchone()[0]
            or 0
        )
        api_row = self.conn.execute(
            """
            SELECT COALESCE(SUM(request_count), 0) AS reqs,
                   COALESCE(SUM(item_count), 0) AS items,
                   COALESCE(SUM(fallback_count), 0) AS fallbacks
            FROM api_usage_log
            """
        ).fetchone()
        pending_micro_cnt = int(
            self.conn.execute("SELECT COUNT(*) FROM pending_micro_clusters").fetchone()[0] or 0
        )

        return {
            "heatmap_days": heatmap_days,
            "domain_counts": domains,
            "saved_api_calls": prefilter_saved,
            "api_requests_total": int(api_row["reqs"] or 0) if api_row else 0,
            "api_items_total": int(api_row["items"] or 0) if api_row else 0,
            "api_fallbacks_total": int(api_row["fallbacks"] or 0) if api_row else 0,
            "pending_micro_clusters_count": pending_micro_cnt,
            "health_snapshots": self.get_health_snapshots(limit=10),
        }
