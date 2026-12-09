"""SQLite WAL schema definition and idempotent column/data migrations."""

from __future__ import annotations

import sqlite3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS albums (
    album_media_key TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    item_count INTEGER DEFAULT 0,
    is_shared INTEGER NOT NULL DEFAULT 0,
    is_thematic_eligible INTEGER NOT NULL DEFAULT 1,
    auth_key TEXT,
    source TEXT NOT NULL DEFAULT 'existing',
    description_enriched TEXT,
    centroid_blob BLOB,
    embedding_model TEXT,
    embedding_dim INTEGER,
    start_ts_ms INTEGER,
    end_ts_ms INTEGER,
    modified_ts_ms INTEGER,
    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS album_photos (
    album_media_key TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    album_item_media_key TEXT,
    thumb_url TEXT,
    taken_at_ms INTEGER,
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
    taken_at_ms INTEGER,
    timezone_offset_ms INTEGER,
    uploaded_at_ms INTEGER,
    filename_parsed_ts_ms INTEGER,
    geo_lat REAL,
    geo_lon REAL,
    geo_city TEXT,
    geo_admin1 TEXT,
    geo_country_code TEXT,
    geo_country_name TEXT,
    distance_from_home_km REAL,
    mobility_state TEXT,
    res_width INTEGER,
    res_height INTEGER,
    is_video INTEGER NOT NULL DEFAULT 0,
    video_duration_ms INTEGER,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    is_live_photo INTEGER NOT NULL DEFAULT 0,
    source_hint TEXT,
    sharpness_score REAL,
    is_archived INTEGER NOT NULL DEFAULT 0,
    is_owned INTEGER NOT NULL DEFAULT 1,
    in_existing_album INTEGER NOT NULL DEFAULT 0,
    server_noise_hint TEXT,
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
    primary_domain TEXT NOT NULL DEFAULT 'other',
    social_context TEXT NOT NULL DEFAULT 'none',
    activity_label TEXT NOT NULL DEFAULT '',
    theme TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    suggested_album TEXT NOT NULL,
    matched_existing_album TEXT,
    is_noise INTEGER NOT NULL DEFAULT 0,
    noise_type TEXT NOT NULL DEFAULT 'none',
    confidence REAL NOT NULL,
    embedding_blob BLOB,
    embedding_model TEXT,
    embedding_dim INTEGER,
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

CREATE TABLE IF NOT EXISTS people_clusters (
    cluster_id TEXT PRIMARY KEY,
    alias_code TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    is_pet INTEGER NOT NULL DEFAULT 0,
    photo_count INTEGER NOT NULL DEFAULT 0,
    cover_thumb_url TEXT,
    last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS photo_people (
    dedup_key TEXT NOT NULL,
    cluster_id TEXT NOT NULL REFERENCES people_clusters(cluster_id) ON DELETE CASCADE,
    PRIMARY KEY (dedup_key, cluster_id)
);

CREATE INDEX IF NOT EXISTS idx_photo_people_dedup_key ON photo_people(dedup_key);
CREATE INDEX IF NOT EXISTS idx_photo_people_cluster_id ON photo_people(cluster_id);

CREATE TABLE IF NOT EXISTS user_feedback (
    media_key TEXT NOT NULL,
    feedback_type TEXT NOT NULL,
    target_album_key TEXT,
    target_album_title TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (media_key, feedback_type, target_album_title)
);

CREATE TABLE IF NOT EXISTS api_usage_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phase TEXT NOT NULL,
    operation TEXT NOT NULL,
    model_name TEXT NOT NULL,
    request_count INTEGER NOT NULL DEFAULT 1,
    item_count INTEGER NOT NULL DEFAULT 0,
    fallback_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def apply_schema_migrations(conn: sqlite3.Connection) -> None:
    """Apply idempotent column and coordinate/timestamp migrations for existing databases."""
    album_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(albums)").fetchall()
    }
    if "is_thematic_eligible" not in album_cols:
        conn.execute(
            "ALTER TABLE albums ADD COLUMN is_thematic_eligible INTEGER NOT NULL DEFAULT 1"
        )
    if "start_ts_ms" not in album_cols:
        conn.execute("ALTER TABLE albums ADD COLUMN start_ts_ms INTEGER")
    if "end_ts_ms" not in album_cols:
        conn.execute("ALTER TABLE albums ADD COLUMN end_ts_ms INTEGER")
    if "modified_ts_ms" not in album_cols:
        conn.execute("ALTER TABLE albums ADD COLUMN modified_ts_ms INTEGER")
    if "embedding_model" not in album_cols:
        conn.execute("ALTER TABLE albums ADD COLUMN embedding_model TEXT")
    if "embedding_dim" not in album_cols:
        conn.execute("ALTER TABLE albums ADD COLUMN embedding_dim INTEGER")

    album_photo_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(album_photos)").fetchall()
    }
    if "taken_at_ms" not in album_photo_cols:
        conn.execute("ALTER TABLE album_photos ADD COLUMN taken_at_ms INTEGER")

    photo_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(photos)").fetchall()
    }
    if "taken_at_ms" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN taken_at_ms INTEGER")
    if "timezone_offset_ms" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN timezone_offset_ms INTEGER")
    if "uploaded_at_ms" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN uploaded_at_ms INTEGER")
    if "filename_parsed_ts_ms" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN filename_parsed_ts_ms INTEGER")
    if "geo_lat" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_lat REAL")
    if "geo_lon" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_lon REAL")
    if "geo_city" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_city TEXT")
    if "geo_admin1" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_admin1 TEXT")
    if "geo_country_code" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_country_code TEXT")
    if "geo_country_name" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN geo_country_name TEXT")
    if "distance_from_home_km" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN distance_from_home_km REAL")
    if "mobility_state" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN mobility_state TEXT")
    if "is_favorite" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN is_favorite INTEGER NOT NULL DEFAULT 0")
    if "is_live_photo" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN is_live_photo INTEGER NOT NULL DEFAULT 0")
    if "source_hint" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN source_hint TEXT")
    if "sharpness_score" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN sharpness_score REAL")
    if "server_noise_hint" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN server_noise_hint TEXT")
    if "video_duration_ms" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN video_duration_ms INTEGER")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_photos_taken_at ON photos(taken_at_ms);"
    )
    # Idempotent migration: heal legacy Google Photos E7 microdegree coordinates to WGS84 decimal degrees
    conn.execute(
        """
        UPDATE photos
        SET geo_lat = geo_lat / 10000000.0,
            geo_lon = geo_lon / 10000000.0
        WHERE geo_lat IS NOT NULL
          AND geo_lon IS NOT NULL
          AND (ABS(geo_lat) > 90.0 OR ABS(geo_lon) > 180.0)
          AND ABS(geo_lat) <= 900000000.0
          AND ABS(geo_lon) <= 1800000000.0
        """
    )
    # Idempotent migration: heal real Unix-second timestamps (1973-2286) into milliseconds
    conn.execute(
        """
        UPDATE photos
        SET taken_at_ms = CASE
                WHEN taken_at_ms IS NOT NULL AND taken_at_ms >= 100000000 AND taken_at_ms < 10000000000
                THEN taken_at_ms * 1000
                ELSE taken_at_ms
            END,
            uploaded_at_ms = CASE
                WHEN uploaded_at_ms IS NOT NULL AND uploaded_at_ms >= 100000000 AND uploaded_at_ms < 10000000000
                THEN uploaded_at_ms * 1000
                ELSE uploaded_at_ms
            END
        WHERE (taken_at_ms IS NOT NULL AND taken_at_ms >= 100000000 AND taken_at_ms < 10000000000)
           OR (uploaded_at_ms IS NOT NULL AND uploaded_at_ms >= 100000000 AND uploaded_at_ms < 10000000000)
        """
    )

    vision_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(vision_analyses)").fetchall()
    }
    if "primary_domain" not in vision_cols:
        conn.execute(
            "ALTER TABLE vision_analyses ADD COLUMN primary_domain TEXT NOT NULL DEFAULT 'other'"
        )
    if "social_context" not in vision_cols:
        conn.execute(
            "ALTER TABLE vision_analyses ADD COLUMN social_context TEXT NOT NULL DEFAULT 'none'"
        )
    if "activity_label" not in vision_cols:
        conn.execute(
            "ALTER TABLE vision_analyses ADD COLUMN activity_label TEXT NOT NULL DEFAULT ''"
        )
    if "embedding_model" not in vision_cols:
        conn.execute("ALTER TABLE vision_analyses ADD COLUMN embedding_model TEXT")
    if "embedding_dim" not in vision_cols:
        conn.execute("ALTER TABLE vision_analyses ADD COLUMN embedding_dim INTEGER")
