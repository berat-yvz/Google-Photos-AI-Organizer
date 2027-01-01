"""SQLite WAL schema definition and idempotent column/data migrations."""

from __future__ import annotations

import sqlite3
import unicodedata

CURRENT_SCHEMA_VERSION = 4

_TR_SEARCH_FOLD_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
    }
)


def fold_turkish_search_text(text: str) -> str:
    """Fold Turkish characters (including İ/I/ı -> i) and strip diacritics for FTS5 indexing/querying."""
    if not text:
        return ""
    if text.isascii():
        return text.lower()
    mapped = text.translate(_TR_SEARCH_FOLD_MAP).lower()
    decomposed = unicodedata.normalize("NFKD", mapped)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))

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
    search_text_folded TEXT NOT NULL DEFAULT '',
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
    provider TEXT NOT NULL DEFAULT 'gemini',
    request_count INTEGER NOT NULL DEFAULT 1,
    item_count INTEGER NOT NULL DEFAULT 0,
    fallback_count INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    routed_local_count INTEGER NOT NULL DEFAULT 0,
    saved_api_calls INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS llm_decision_cache (
    cache_key TEXT PRIMARY KEY,
    operation TEXT NOT NULL,
    model_name TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pending_micro_clusters (
    cluster_sig TEXT PRIMARY KEY,
    archetype TEXT NOT NULL DEFAULT 'ongoing_theme',
    primary_domain TEXT NOT NULL DEFAULT 'other',
    suggested_title TEXT NOT NULL DEFAULT '',
    member_keys_json TEXT NOT NULL DEFAULT '[]',
    member_count INTEGER NOT NULL DEFAULT 0,
    target_min_size INTEGER NOT NULL DEFAULT 18,
    centroid_blob BLOB,
    last_updated_run_id TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS library_health_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    health_score INTEGER NOT NULL,
    total_photos INTEGER NOT NULL DEFAULT 0,
    organized_ratio REAL NOT NULL DEFAULT 0.0,
    metadata_ratio REAL NOT NULL DEFAULT 0.0,
    detail_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def apply_schema_migrations(conn: sqlite3.Connection) -> bool:
    """Apply version-gated idempotent schema, index, and data migrations.

    Returns True if migrations ran, or False if skipped via PRAGMA user_version fast-path.
    """
    ver_row = conn.execute("PRAGMA user_version").fetchone()
    current_ver = int(ver_row[0]) if ver_row else 0
    if current_ver >= CURRENT_SCHEMA_VERSION:
        return False

    conn.executescript(SCHEMA_SQL)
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
    if "location_name" not in photo_cols:
        conn.execute("ALTER TABLE photos ADD COLUMN location_name TEXT")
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
    if "search_text_folded" not in vision_cols:
        conn.execute(
            "ALTER TABLE vision_analyses ADD COLUMN search_text_folded TEXT NOT NULL DEFAULT ''"
        )

    # Drop FTS5 sync triggers BEFORE backfilling search_text_folded on legacy rows.
    # Otherwise, UPDATE fires vision_analyses_au -> FTS5 'delete' for a rowid not yet
    # indexed in external-content vision_fts, raising "database disk image is malformed".
    conn.execute("DROP TRIGGER IF EXISTS vision_analyses_ai;")
    conn.execute("DROP TRIGGER IF EXISTS vision_analyses_ad;")
    conn.execute("DROP TRIGGER IF EXISTS vision_analyses_au;")

    # Backfill search_text_folded for any legacy rows missing it before FTS5 rebuild
    unfolded_rows = conn.execute(
        """
        SELECT va.rowid, va.visual_summary, va.theme, va.activity_label,
               va.tags_json, va.suggested_album, p.location_name, p.geo_city
        FROM vision_analyses va
        LEFT JOIN photos p ON p.media_key = va.media_key
        WHERE va.search_text_folded = ''
        """
    ).fetchall()
    if unfolded_rows:
        folded_updates = []
        for r in unfolded_rows:
            raw_joined = " ".join(
                str(r[idx] or "") for idx in range(1, 8) if r[idx]
            )
            folded_updates.append((fold_turkish_search_text(raw_joined), int(r[0])))
        conn.executemany(
            "UPDATE vision_analyses SET search_text_folded = ? WHERE rowid = ?",
            folded_updates,
        )

    # Ensure external-content FTS5 virtual table exists, rebuild from vision_analyses, then recreate sync triggers
    conn.executescript(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS vision_fts USING fts5(
            search_text_folded,
            content='vision_analyses',
            content_rowid='rowid',
            tokenize='unicode61 remove_diacritics 2'
        );
        INSERT INTO vision_fts(vision_fts) VALUES('rebuild');
        CREATE TRIGGER IF NOT EXISTS vision_analyses_ai AFTER INSERT ON vision_analyses BEGIN
            INSERT INTO vision_fts(rowid, search_text_folded) VALUES (new.rowid, new.search_text_folded);
        END;
        CREATE TRIGGER IF NOT EXISTS vision_analyses_ad AFTER DELETE ON vision_analyses BEGIN
            INSERT INTO vision_fts(vision_fts, rowid, search_text_folded) VALUES ('delete', old.rowid, old.search_text_folded);
        END;
        CREATE TRIGGER IF NOT EXISTS vision_analyses_au AFTER UPDATE OF search_text_folded ON vision_analyses BEGIN
            INSERT INTO vision_fts(vision_fts, rowid, search_text_folded) VALUES ('delete', old.rowid, old.search_text_folded);
            INSERT INTO vision_fts(rowid, search_text_folded) VALUES (new.rowid, new.search_text_folded);
        END;
        """
    )

    # Ensure 200K+ composite/covering indexes exist on legacy databases upgraded from v0
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_photos_pipeline_queue "
        "ON photos(status, is_video, in_existing_album, taken_at_ms);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_vision_plan_lookup "
        "ON vision_analyses(is_noise, embedding_model, media_key);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_api_usage_created "
        "ON api_usage_log(created_at, phase, model_name);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_plan_actions_run_status "
        "ON plan_actions(plan_run_id, execution_status);"
    )

    api_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(api_usage_log)").fetchall()
    }
    for col_name, col_ddl in (
        ("provider", "TEXT NOT NULL DEFAULT 'gemini'"),
        ("input_tokens", "INTEGER NOT NULL DEFAULT 0"),
        ("output_tokens", "INTEGER NOT NULL DEFAULT 0"),
        ("cached_tokens", "INTEGER NOT NULL DEFAULT 0"),
        ("cost_usd", "REAL NOT NULL DEFAULT 0.0"),
        ("latency_ms", "INTEGER NOT NULL DEFAULT 0"),
        ("routed_local_count", "INTEGER NOT NULL DEFAULT 0"),
        ("saved_api_calls", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if col_name not in api_cols:
            conn.execute(f"ALTER TABLE api_usage_log ADD COLUMN {col_name} {col_ddl}")

    conn.execute(f"PRAGMA user_version = {CURRENT_SCHEMA_VERSION};")
    return True
