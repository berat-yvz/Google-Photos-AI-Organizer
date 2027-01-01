"""Offline maintenance, metadata backfill, cache cleanup, and health diagnostics."""

from __future__ import annotations

import contextlib
import math
import os
from pathlib import Path
from typing import Any

import typer
import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from src.atomic_io import atomic_write_text, inspect_pipeline_lock
from src.config import AppConfig
from src.database import Database
from src.embeddings import MRL_SUPPORTED_MODELS, resolve_effective_embedding_spec
from src.logging_utils import prune_old_logs

console = Console()


def run_backfill_metadata(config: AppConfig) -> dict[str, int]:
    """Backfill filename timestamps, missing taken_at_ms, and source_hint locally offline."""
    config.ensure_directories()
    db_path = config.resolve_path(config.paths.db_path)
    with Database(db_path) as db:
        stats = db.backfill_photo_metadata(skip_videos=config.vision.skip_videos)
        missing_row = db.conn.execute(
            "SELECT COUNT(*) AS c FROM photos WHERE taken_at_ms IS NULL"
        ).fetchone()
        remaining_missing = int(missing_row["c"]) if missing_row else 0

    result = {**stats, "remaining_missing_taken_at": remaining_missing}
    tbl = Table(title="Çevrimdışı Metadata Kurtarma Özeti")
    tbl.add_column("Metrik", style="cyan")
    tbl.add_column("Değer", style="bold green", justify="right")
    tbl.add_row("İncelenen Kayıt", str(result["inspected"]))
    tbl.add_row("Dosya Adından Tarih Çözülen (filename_parsed_ts_ms)", str(result["filename_ts_filled"]))
    tbl.add_row("Kurtarılan Eksik taken_at_ms", str(result["taken_at_recovered"]))
    tbl.add_row("Doldurulan source_hint", str(result["source_hint_filled"]))
    tbl.add_row("Video Olarak Normalize Edilen (skipped_video)", str(result["videos_normalized"]))
    tbl.add_row("Kalan taken_at_ms=NULL Kayıt", str(result["remaining_missing_taken_at"]))
    console.print(tbl)
    return result


def evict_thumbnail_cache_lru(
    thumbs_dir: Path,
    max_mb: int,
    *,
    execute: bool = False,
) -> tuple[int, int, int]:
    """
    Evict oldest-mtime thumbnail files when cache exceeds `max_mb` (LRU budget cap, WP-3.1).
    Returns (candidate_count, candidate_bytes, deleted_count).
    """
    if max_mb <= 0 or not thumbs_dir.exists():
        return 0, 0, 0

    max_bytes = int(max_mb) * 1024 * 1024
    entries: list[tuple[float, int, Path]] = []
    total_bytes = 0
    for p in thumbs_dir.rglob("*"):
        if not p.is_file():
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        entries.append((st.st_mtime, st.st_size, p))
        total_bytes += st.st_size

    if total_bytes <= max_bytes:
        return 0, 0, 0

    # Oldest mtime first (LRU eviction)
    entries.sort(key=lambda t: t[0])
    to_evict: list[tuple[int, Path]] = []
    reclaimed = 0
    for _, sz, p in entries:
        if total_bytes - reclaimed <= max_bytes:
            break
        to_evict.append((sz, p))
        reclaimed += sz

    deleted = 0
    if execute:
        for _, p in to_evict:
            with contextlib.suppress(OSError):
                p.unlink()
                deleted += 1
    return len(to_evict), reclaimed, deleted


def run_cleanup(
    config: AppConfig,
    *,
    delete_contact_sheets: bool = True,
    delete_completed_thumbs: bool = False,
    execute: bool = False,
) -> dict[str, Any]:
    """Prune temporary contact_sheets JPEGs and (optionally) completed/skipped thumbnails."""
    config.ensure_directories()
    cs_dir = config.resolve_path(config.paths.contact_sheets_dir)
    db_path = config.resolve_path(config.paths.db_path)

    cs_files: list[Path] = []
    cs_bytes = 0
    if delete_contact_sheets and cs_dir.exists():
        for p in cs_dir.rglob("*"):
            if p.is_file():
                cs_files.append(p)
                with contextlib.suppress(OSError):
                    cs_bytes += p.stat().st_size

    thumb_candidates: list[tuple[str, Path, int]] = []
    thumb_bytes = 0
    if delete_completed_thumbs:
        with Database(db_path) as db:
            rows = db.get_cleanable_thumbnail_paths()
        for mkey, raw_path in rows:
            p = Path(raw_path)
            if p.exists() and p.is_file():
                try:
                    sz = p.stat().st_size
                except OSError:
                    sz = 0
                thumb_candidates.append((mkey, p, sz))
                thumb_bytes += sz

    deleted_cs = 0
    deleted_thumbs = 0
    deleted_keys: list[str] = []
    if execute:
        for p in cs_files:
            try:
                p.unlink()
                deleted_cs += 1
            except OSError:
                pass
        for mkey, p, _ in thumb_candidates:
            try:
                p.unlink()
                deleted_thumbs += 1
                deleted_keys.append(mkey)
            except OSError:
                pass
        if deleted_keys:
            with Database(db_path) as db:
                db.clear_thumb_paths_for_keys(deleted_keys)

    logs_dir = config.resolve_path(config.paths.logs_dir)
    stale_log_files, stale_log_bytes, deleted_stale_logs = prune_old_logs(
        logs_dir,
        retention_days=30,
        execute=execute,
    )
    thumbs_dir = config.resolve_path(config.paths.thumbnails_dir)
    lru_thumb_files, lru_thumb_bytes, deleted_lru_thumbs = evict_thumbnail_cache_lru(
        thumbs_dir,
        config.paths.thumbnail_cache_max_mb,
        execute=execute,
    )

    fts_maintenance: dict[str, Any] = {"fts_integrity_ok": True, "error": ""}
    if db_path.exists():
        with Database(db_path) as db:
            fts_maintenance = db.maintain_fts_index(merge_pages=200)

    total_bytes = cs_bytes + thumb_bytes + stale_log_bytes + lru_thumb_bytes
    mode_label = "Uygulandı (--execute)" if execute else "Dry-Run Önizleme"
    tbl = Table(title=f"Önbellek Temizliği ({mode_label})")
    tbl.add_column("Kategori", style="cyan")
    tbl.add_column("Dosya", justify="right")
    tbl.add_column("Boyut (MB)", style="bold green", justify="right")
    tbl.add_row(
        "Geçici Contact Sheets (contact_sheets/)",
        str(deleted_cs if execute else len(cs_files)),
        f"{cs_bytes / (1024 * 1024):.2f}",
    )
    tbl.add_row(
        "Tamamlanan / Atlanan Thumbnail'ler",
        str(deleted_thumbs if execute else len(thumb_candidates)),
        f"{thumb_bytes / (1024 * 1024):.2f}",
    )
    tbl.add_row(
        "Eski Günlük Dosyaları (>30 gün, logs/)",
        str(deleted_stale_logs if execute else stale_log_files),
        f"{stale_log_bytes / (1024 * 1024):.2f}",
    )
    if lru_thumb_files:
        tbl.add_row(
            f"Thumbnail LRU Bütçe Aşımı (>{config.paths.thumbnail_cache_max_mb} MB)",
            str(deleted_lru_thumbs if execute else lru_thumb_files),
            f"{lru_thumb_bytes / (1024 * 1024):.2f}",
        )
    tbl.add_row(
        "Toplam",
        str(
            (deleted_cs + deleted_thumbs + deleted_stale_logs + deleted_lru_thumbs)
            if execute
            else (len(cs_files) + len(thumb_candidates) + stale_log_files + lru_thumb_files)
        ),
        f"{total_bytes / (1024 * 1024):.2f}",
    )
    console.print(tbl)
    if not execute and (cs_files or thumb_candidates or stale_log_files or lru_thumb_files):
        console.print("[dim]Silme işlemini onaylamak için `--execute` ekleyin.[/dim]")

    return {
        "execute": execute,
        "contact_sheet_files": len(cs_files),
        "contact_sheet_bytes": cs_bytes,
        "deleted_contact_sheets": deleted_cs,
        "completed_thumb_files": len(thumb_candidates),
        "completed_thumb_bytes": thumb_bytes,
        "deleted_completed_thumbs": deleted_thumbs,
        "stale_log_files": stale_log_files,
        "stale_log_bytes": stale_log_bytes,
        "deleted_stale_logs": deleted_stale_logs,
        "lru_thumb_files": lru_thumb_files,
        "lru_thumb_bytes": lru_thumb_bytes,
        "deleted_lru_thumbs": deleted_lru_thumbs,
        "fts_integrity_ok": bool(fts_maintenance.get("fts_integrity_ok", True)),
        "total_bytes": total_bytes,
    }


def compute_library_health_score(db: Database) -> dict[str, Any]:
    """
    Compute deterministic 0-100 composite Library Health Score + top 3 maintenance recipes (WP-3.2).
    """
    row = db.conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN is_video = 0 THEN 1 ELSE 0 END) AS non_video,
               SUM(CASE WHEN is_video = 0 AND (status = 'organized' OR in_existing_album = 1) THEN 1 ELSE 0 END) AS organized,
               SUM(CASE WHEN is_video = 0 AND status IN ('analyzed', 'planned', 'organized') THEN 1 ELSE 0 END) AS analyzed_plus,
               SUM(CASE WHEN taken_at_ms IS NOT NULL THEN 1 ELSE 0 END) AS has_ts,
               SUM(CASE WHEN geo_city IS NOT NULL AND geo_city != '' THEN 1 ELSE 0 END) AS has_geo
        FROM photos
        """
    ).fetchone()
    total = int(row["total"] or 0) if row else 0
    non_video = int(row["non_video"] or 0) if row else 0
    organized = int(row["organized"] or 0) if row else 0
    analyzed_plus = int(row["analyzed_plus"] or 0) if row else 0
    has_ts = int(row["has_ts"] or 0) if row else 0
    has_geo = int(row["has_geo"] or 0) if row else 0

    va_row = db.conn.execute(
        """
        SELECT COUNT(*) AS va_total,
               SUM(CASE WHEN is_noise = 0 AND embedding_blob IS NOT NULL THEN 1 ELSE 0 END) AS embedded,
               SUM(CASE WHEN is_noise = 0 THEN 1 ELSE 0 END) AS non_noise,
               SUM(CASE WHEN primary_domain != 'other' OR activity_label != '' THEN 1 ELSE 0 END) AS rich_tax
        FROM vision_analyses
        """
    ).fetchone()
    va_total = int(va_row["va_total"] or 0) if va_row else 0
    embedded = int(va_row["embedded"] or 0) if va_row else 0
    non_noise = int(va_row["non_noise"] or 0) if va_row else 0
    rich_tax = int(va_row["rich_tax"] or 0) if va_row else 0

    chk = db.conn.execute("PRAGMA quick_check").fetchone()
    db_ok = bool(chk and str(chk[0]) == "ok")
    fts_res = db.maintain_fts_index(merge_pages=64)
    fts_ok = bool(fts_res.get("fts_integrity_ok", False))

    if total == 0:
        return {
            "score": 100 if (db_ok and fts_ok) else 50,
            "total_photos": 0,
            "organized_ratio": 1.0,
            "analyzed_ratio": 1.0,
            "metadata_ratio": 1.0,
            "embedding_ratio": 1.0,
            "fts_integrity_ok": fts_ok,
            "recommendations": ["Kütüphane henüz taranmadı; `python main.py scan` ile başlayın."],
        }

    denom_nv = max(1, non_video)
    organized_ratio = organized / denom_nv
    analyzed_ratio = analyzed_plus / denom_nv
    ts_ratio = has_ts / max(1, total)
    geo_ratio = has_geo / max(1, total)
    metadata_ratio = 0.70 * ts_ratio + 0.30 * geo_ratio
    embedding_ratio = (embedded / non_noise) if non_noise > 0 else 1.0
    taxonomy_ratio = (rich_tax / va_total) if va_total > 0 else 1.0

    score = int(
        round(
            30.0 * organized_ratio
            + 25.0 * analyzed_ratio
            + 20.0 * metadata_ratio
            + 15.0 * (0.60 * embedding_ratio + 0.40 * taxonomy_ratio)
            + (6.0 if db_ok else 0.0)
            + (4.0 if fts_ok else 0.0)
        )
    )
    score = max(0, min(100, score))

    # Rank highest-impact concrete maintenance recipes and pick top 3
    recs: list[tuple[float, str]] = []
    if not db_ok or not fts_ok:
        recs.append((100.0, "SQLite/FTS5 bütünlük uyarısı tespit edildi: `python main.py cleanup --execute` çalıştırın."))
    pending_un = non_video - analyzed_plus
    if pending_un > 0:
        recs.append((25.0 * (1.0 - analyzed_ratio), f"{pending_un} fotoğraf analiz bekliyor: `python main.py analyze` çalıştırın."))
    unembedded = max(0, non_noise - embedded)
    if unembedded > 0:
        recs.append((15.0 * (1.0 - embedding_ratio), f"{unembedded} analiz edilmiş fotoğraf vektör bekliyor: `python main.py plan` çalıştırın."))
    missing_ts = max(0, total - has_ts)
    if missing_ts > 0:
        recs.append((14.0 * (1.0 - ts_ratio), f"{missing_ts} fotoğrafta `taken_at_ms` eksik: `python main.py backfill-metadata` çalıştırın."))
    legacy_tax = max(0, va_total - rich_tax)
    if legacy_tax > 0:
        recs.append((10.0 * (1.0 - taxonomy_ratio), f"{legacy_tax} kayıt eski taksonomide: `python main.py backfill-taxonomy` çalıştırın."))
    unorganized = max(0, non_video - organized)
    if unorganized > 0:
        recs.append((30.0 * (1.0 - organized_ratio), f"{unorganized} fotoğraf henüz bir albüme eklenmemiş: planı onaylayıp `execute` çalıştırın."))

    recs.sort(key=lambda item: -item[0])
    top3 = [msg for _, msg in recs[:3]]
    if not top3:
        top3 = ["Kütüphane sağlığı mükemmel; acil bakım gerekmiyor."]

    return {
        "score": score,
        "total_photos": total,
        "organized_ratio": round(organized_ratio, 4),
        "analyzed_ratio": round(analyzed_ratio, 4),
        "metadata_ratio": round(metadata_ratio, 4),
        "embedding_ratio": round(embedding_ratio, 4),
        "fts_integrity_ok": fts_ok,
        "recommendations": top3,
    }


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for root, _, files in os.walk(path):
        for fn in files:
            with contextlib.suppress(OSError):
                total += (Path(root) / fn).stat().st_size
    return total


def run_doctor(
    config: AppConfig,
    *,
    config_path: Path = Path("config.yaml"),
    eval_offline: bool = False,
) -> dict[str, Any]:
    """Run offline configuration, environment, SQLite integrity, and backlog health checks."""
    load_dotenv(override=False)
    config.ensure_directories()

    api_key_set = bool((os.environ.get("GEMINI_API_KEY") or "").strip())
    env_exists = (Path.cwd() / ".env").exists()
    db_path = config.resolve_path(config.paths.db_path)
    chrome_dir = config.resolve_path(config.browser.profile_dir)
    thumbs_dir = config.resolve_path(config.paths.thumbnails_dir)
    cs_dir = config.resolve_path(config.paths.contact_sheets_dir)

    sqlite_integrity = "missing"
    schema_version = 0
    pending_count = 0
    unembedded_non_noise = 0
    missing_taken_at = 0
    legacy_taxonomy = 0
    total_videos = 0
    skipped_videos = 0
    total_photos = 0
    unfinished_plan_pending = 0
    unfinished_plan_failed = 0
    health_summary: dict[str, Any] = {
        "score": 100,
        "fts_integrity_ok": True,
        "recommendations": [],
    }
    lock_info = inspect_pipeline_lock(db_path.parent / ".pipeline.lock")
    wal_exists = Path(f"{db_path}-wal").exists()

    if db_path.exists():
        with Database(db_path) as db:
            schema_version = db.schema_version
            chk_row = db.conn.execute("PRAGMA quick_check").fetchone()
            sqlite_integrity = str(chk_row[0]) if chk_row else "unknown"
            health_summary = compute_library_health_score(db)
            db.record_health_snapshot(
                health_score=int(health_summary["score"]),
                total_photos=int(health_summary.get("total_photos") or 0),
                organized_ratio=float(health_summary.get("organized_ratio") or 0.0),
                metadata_ratio=float(health_summary.get("metadata_ratio") or 0.0),
                details={"recommendations": health_summary.get("recommendations") or []},
            )
            pa_row = db.conn.execute(
                """
                SELECT
                    SUM(CASE WHEN execution_status = 'pending' THEN 1 ELSE 0 END) AS p_cnt,
                    SUM(CASE WHEN execution_status = 'failed' THEN 1 ELSE 0 END) AS f_cnt
                FROM plan_actions
                """
            ).fetchone()
            if pa_row is not None:
                unfinished_plan_pending = int(pa_row["p_cnt"] or 0)
                unfinished_plan_failed = int(pa_row["f_cnt"] or 0)
            row = db.conn.execute(
                """
                SELECT
                    COUNT(*) AS total_photos,
                    SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending_count,
                    SUM(CASE WHEN taken_at_ms IS NULL THEN 1 ELSE 0 END) AS missing_taken_at,
                    SUM(CASE WHEN is_video = 1 THEN 1 ELSE 0 END) AS total_videos,
                    SUM(CASE WHEN status = 'skipped_video' THEN 1 ELSE 0 END) AS skipped_videos
                FROM photos
                """
            ).fetchone()
            total_photos = int(row["total_photos"] or 0)
            pending_count = int(row["pending_count"] or 0)
            missing_taken_at = int(row["missing_taken_at"] or 0)
            total_videos = int(row["total_videos"] or 0)
            skipped_videos = int(row["skipped_videos"] or 0)

            unemb_row = db.conn.execute(
                """
                SELECT COUNT(*) AS c
                FROM photos p
                JOIN vision_analyses v ON v.media_key = p.media_key
                WHERE p.status = 'analyzed'
                  AND v.is_noise = 0
                  AND v.embedding_blob IS NULL
                  AND (? = 0 OR p.is_video = 0)
                """,
                (1 if config.vision.skip_videos else 0,),
            ).fetchone()
            unembedded_non_noise = int(unemb_row["c"] or 0)

            tax_row = db.conn.execute(
                """
                SELECT COUNT(*) AS c
                FROM vision_analyses
                WHERE is_noise = 0
                  AND (primary_domain IS NULL OR primary_domain = 'other')
                  AND (activity_label IS NULL OR activity_label = '')
                """
            ).fetchone()
            legacy_taxonomy = int(tax_row["c"] or 0)

    db_bytes = db_path.stat().st_size if db_path.exists() else 0
    thumbs_bytes = _dir_size_bytes(thumbs_dir)
    cs_bytes = _dir_size_bytes(cs_dir)

    tbl = Table(title="Sistem Sağlığı ve Bakım Raporu (Doctor)")
    tbl.add_column("Bileşen / Kontrol", style="cyan")
    tbl.add_column("Durum / Değer", style="bold white")
    tbl.add_row("Yapılandırma Dosyası", f"{config_path} ({'mevcut' if Path(config_path).exists() else 'varsayılan'})")
    tbl.add_row("GEMINI_API_KEY / .env", f"{'Tanımlı' if api_key_set else 'Eksik'} ('.env': {'var' if env_exists else 'yok'})")
    tbl.add_row("Chrome Oturum Profili", f"{'Hazır' if chrome_dir.exists() else 'Henüz oluşturulmadı'} ({chrome_dir})")
    tbl.add_row(
        "SQLite Bütünlüğü (quick_check)",
        f"[green]{sqlite_integrity}[/green] (v{schema_version}, WAL: {'aktif' if wal_exists else 'kapalı'})"
        if sqlite_integrity == "ok"
        else sqlite_integrity,
    )
    tbl.add_row(
        "Süreçler Arası Kilit (.pipeline.lock)",
        f"[yellow]Kilitli (faz={lock_info['holder_phase']}, PID={lock_info['holder_pid']})[/yellow]"
        if lock_info["locked"]
        else "[green]Serbest[/green]",
    )
    if unfinished_plan_pending or unfinished_plan_failed:
        tbl.add_row(
            "Yarım Kalmış Plan Checkpoint'i",
            f"pending={unfinished_plan_pending}, failed={unfinished_plan_failed}",
        )
    tbl.add_row("Video Politikası (skip_videos)", f"{config.vision.skip_videos} (Toplam video: {total_videos}, Atlanan: {skipped_videos})")
    tbl.add_row("Aktif Embedding Sağlayıcısı", f"{config.vision.embedding_provider} ({config.clustering.algorithm})")
    if config.vision.embedding_provider == "gemini" and config.vision.embedding_output_dim is None:
        tbl.add_row("Vektör Optimizasyon İpucu", "[yellow]embedding_output_dim: 768 önerilir (4x daha hızlı & hafif önbellek)[/yellow]")
    tbl.add_row("Analiz Kuyruğu (pending)", str(pending_count))
    tbl.add_row("Embedding Bekleyen (non-noise)", str(unembedded_non_noise))
    tbl.add_row("Eksik taken_at_ms", str(missing_taken_at))
    tbl.add_row("Eski Taksonomi (backfill-taxonomy)", str(legacy_taxonomy))
    tbl.add_row(
        "Kütüphane Sağlık Skoru",
        f"[bold green]{health_summary['score']}/100[/bold green] (FTS5: {'ok' if health_summary.get('fts_integrity_ok') else 'uyarı'})",
    )
    tbl.add_row("Disk Kullanımı", f"DB: {db_bytes / (1024 * 1024):.1f} MB · Thumbnails: {thumbs_bytes / (1024 * 1024):.1f} MB · Contact Sheets: {cs_bytes / (1024 * 1024):.1f} MB")
    console.print(tbl)

    result: dict[str, Any] = {
        "api_key_set": api_key_set,
        "env_exists": env_exists,
        "chrome_profile_exists": chrome_dir.exists(),
        "sqlite_integrity": sqlite_integrity,
        "schema_version": schema_version,
        "health_score": int(health_summary["score"]),
        "fts_integrity_ok": bool(health_summary.get("fts_integrity_ok", True)),
        "health_recommendations": list(health_summary.get("recommendations") or []),
        "pipeline_locked": bool(lock_info["locked"]),
        "pipeline_lock_pid": lock_info["holder_pid"],
        "wal_exists": wal_exists,
        "unfinished_plan_pending": unfinished_plan_pending,
        "unfinished_plan_failed": unfinished_plan_failed,
        "total_photos": total_photos,
        "pending_count": pending_count,
        "unembedded_non_noise": unembedded_non_noise,
        "missing_taken_at": missing_taken_at,
        "legacy_taxonomy_count": legacy_taxonomy,
        "total_videos": total_videos,
        "skipped_videos": skipped_videos,
        "db_bytes": db_bytes,
        "thumbs_bytes": thumbs_bytes,
        "contact_sheets_bytes": cs_bytes,
    }
    if eval_offline:
        from src.offline_eval import run_offline_golden_eval

        eval_results = run_offline_golden_eval()
        eval_tbl = Table(title="Çevrimdışı Altın-Set Kıyaslama Özeti (--eval-offline)")
        eval_tbl.add_column("Profil", style="cyan")
        eval_tbl.add_column("Algoritma", style="white")
        eval_tbl.add_column("ARI", justify="right", style="bold green")
        eval_tbl.add_column("AMI", justify="right")
        eval_tbl.add_column("B-Cubed F1", justify="right")
        eval_tbl.add_column("Coverage", justify="right")
        for prof_name, algos in eval_results.items():
            for algo_name, metrics in algos.items():
                eval_tbl.add_row(
                    prof_name,
                    algo_name,
                    f"{metrics['ari']:.3f}",
                    f"{metrics['ami']:.3f}",
                    f"{metrics['bcubed_f1']:.3f}",
                    f"{metrics['coverage']:.3f}",
                )
        console.print(eval_tbl)
        result["offline_eval"] = eval_results
    return result


def run_estimate(
    config: AppConfig,
    *,
    skip_in_albums: bool | None = None,
    skip_videos: bool | None = None,
    embedding_provider: str | None = None,
) -> dict[str, Any]:
    """Estimate pending Vision, Embedding, and Text API requests without sending any API call."""
    config.ensure_directories()
    eff_skip_albums = config.vision.skip_in_albums if skip_in_albums is None else skip_in_albums
    eff_skip_videos = config.vision.skip_videos if skip_videos is None else skip_videos
    if config.vision.provider != "gemini" and embedding_provider is None and config.vision.embedding_provider == "gemini":
        embedding_provider = "local_tfidf"
    eff_provider, eff_model, eff_expected_dim = resolve_effective_embedding_spec(
        config, embedding_provider=embedding_provider
    )

    db_path = config.resolve_path(config.paths.db_path)
    pending_reps = 0
    pending_burst_dups = 0
    prefilter_free = 0
    vision_needed = 0
    vision_api_calls = 0
    albums_need_emb = 0
    photos_need_emb = 0
    embed_api_calls = 0
    taxonomy_rows = 0
    taxonomy_api_calls = 0

    if db_path.exists():
        with Database(db_path) as db:
            pending_rows = db.get_pending_photos_for_analysis(
                skip_in_albums=eff_skip_albums,
                skip_videos=eff_skip_videos,
            )
            pending_reps = len(pending_rows)
            from src.sensitive_shield import inspect_pre_cloud_sensitivity

            for r in pending_rows:
                if config.vision.sensitive_shield and inspect_pre_cloud_sensitivity(
                    file_name=r["file_name"], description=r["description"]
                ).is_sensitive:
                    prefilter_free += 1
                    continue
                hint = str(r["server_noise_hint"] or "").strip()
                fname = str(r["file_name"] or "").lower()
                if hint or "screenshot" in fname or "ekran" in fname:
                    prefilter_free += 1
                else:
                    vision_needed += 1

            stats = db.get_pipeline_stats()
            pending_burst_dups = int(stats.get("pending_burst_duplicates") or 0)
            per_sheet = max(1, config.vision.grid_rows * config.vision.grid_cols)
            vision_api_calls = (
                vision_needed
                if config.vision.mode == "multi_image"
                else math.ceil(vision_needed / per_sheet)
            )

            def _needs_remote_embed(blob: Any, stored_model: Any, stored_dim: Any) -> bool:
                if eff_provider == "local_tfidf":
                    return False
                if not blob:
                    return True
                if stored_model is None:
                    # Legacy untagged blob: treat as incompatible when switching away from gemini or dim mismatch
                    if eff_provider != "gemini":
                        return True
                    if eff_expected_dim is not None and stored_dim is not None and int(stored_dim) != eff_expected_dim:
                        return not (eff_model in MRL_SUPPORTED_MODELS and int(stored_dim) > eff_expected_dim)
                    return False
                if str(stored_model) != eff_model:
                    return True
                if eff_expected_dim is not None:
                    actual_dim = int(stored_dim) if stored_dim is not None else (len(blob) // 4)
                    if actual_dim != eff_expected_dim:
                        return not (eff_model in MRL_SUPPORTED_MODELS and actual_dim > eff_expected_dim)
                return False

            target_albums = db.get_target_albums_for_planning(
                include_shared=config.albums.allow_shared_album_writes,
                only_eligible=True,
            )
            albums_need_emb = sum(
                1
                for a in target_albums
                if _needs_remote_embed(a["centroid_blob"], a["embedding_model"], a["embedding_dim"])
            )
            analyzed_rows = db.get_analyzed_photos_for_planning(
                skip_in_albums=eff_skip_albums,
                skip_videos=eff_skip_videos,
            )
            photos_need_emb = sum(
                1
                for r in analyzed_rows
                if not r["is_noise"]
                and _needs_remote_embed(r["embedding_blob"], r["embedding_model"], r["embedding_dim"])
            )
            batch_lim = 100 if eff_provider == "gemini" else 32
            if eff_provider != "local_tfidf":
                embed_api_calls = math.ceil((albums_need_emb * 3 + photos_need_emb) / batch_lim)

            taxonomy_rows = len(db.get_analyses_needing_taxonomy_backfill())
            taxonomy_api_calls = math.ceil(taxonomy_rows / 40)

    vision_model = config.vision.model if config.vision.provider == "gemini" else config.vision.local_vlm_model
    tbl = Table(title="API Kota ve Maliyet Tahmini (Çevrimdışı Dry-Run)")
    tbl.add_column("Aşama / İşlem", style="cyan")
    tbl.add_column("Öğe Adedi", justify="right")
    tbl.add_column("Tahmini API Çağrısı", style="bold green", justify="right")
    tbl.add_row(
        f"Vision Analizi ({config.vision.provider}, {config.vision.mode}, {vision_model})",
        f"{vision_needed} (+{prefilter_free} ön-filtre, +{pending_burst_dups} burst ücretsiz)",
        str(vision_api_calls),
    )
    tbl.add_row(
        f"Embedding ({eff_provider}: {eff_model})",
        f"{photos_need_emb} fotoğraf + {albums_need_emb} albüm",
        str(embed_api_calls),
    )
    tbl.add_row(
        f"Backfill Taxonomy ({config.vision.text_model})",
        str(taxonomy_rows),
        str(taxonomy_api_calls),
    )
    console.print(tbl)

    return {
        "pending_reps": pending_reps,
        "pending_burst_dups": pending_burst_dups,
        "prefilter_free": prefilter_free,
        "vision_needed": vision_needed,
        "vision_provider": config.vision.provider,
        "cloud_vision_calls": vision_api_calls if config.vision.provider == "gemini" else 0,
        "vision_api_calls": vision_api_calls,
        "albums_need_emb": albums_need_emb,
        "photos_need_emb": photos_need_emb,
        "embed_api_calls": embed_api_calls,
        "taxonomy_rows": taxonomy_rows,
        "taxonomy_api_calls": taxonomy_api_calls,
        "embedding_provider": eff_provider,
    }


def _upsert_env_var(env_path: Path, key: str, value: str) -> None:
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    prefix = f"{key}="
    replaced = False
    new_lines: list[str] = []
    for line in lines:
        if line.strip().startswith(prefix):
            new_lines.append(f"{key}={value}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"{key}={value}")
    atomic_write_text(env_path, "\n".join(new_lines) + "\n", encoding="utf-8")


def run_setup(
    *,
    config_path: Path = Path("config.yaml"),
    env_path: Path = Path(".env"),
    api_key: str | None = None,
    language: str | None = None,
    embedding_provider: str | None = None,
    skip_videos: bool | None = None,
    non_interactive: bool = False,
) -> dict[str, Any]:
    """Interactive or flag-driven first-time setup wizard for .env and config.yaml."""
    load_dotenv(dotenv_path=env_path, override=False)
    raw_cfg: dict[str, Any] = {}
    if config_path.exists():
        raw_cfg = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}

    vision_sec = raw_cfg.setdefault("vision", {})
    scan_sec = raw_cfg.setdefault("scan", {})

    cur_lang = str(vision_sec.get("language") or "tr")
    cur_emb = str(vision_sec.get("embedding_provider") or "gemini")
    cur_skip_vid = bool(vision_sec.get("skip_videos", True))

    if not non_interactive:
        console.print("[bold cyan]Google Photos AI Organizer — Kurulum Sihirbazı[/bold cyan]")
        if language is None:
            language = typer.prompt("Albüm ve arayüz dili (tr / en)", default=cur_lang)
        if embedding_provider is None:
            embedding_provider = typer.prompt(
                "Embedding sağlayıcısı (gemini / ollama / local_tfidf)",
                default=cur_emb,
            )
        if skip_videos is None:
            skip_videos = typer.confirm(
                "Videoları albümlemeden hariç tut (kota tasarrufu için önerilen)?",
                default=cur_skip_vid,
            )
        if api_key is None and not (os.environ.get("GEMINI_API_KEY") or "").strip():
            entered = typer.prompt(
                "GEMINI_API_KEY (boş bırakırsanız mevcut .env korunur)",
                default="",
                hide_input=True,
            )
            if entered.strip():
                api_key = entered.strip()

    eff_lang = (language or cur_lang).strip().lower()
    if eff_lang not in {"tr", "en"}:
        eff_lang = "tr"
    eff_emb = (embedding_provider or cur_emb).strip().lower()
    if eff_emb not in {"gemini", "ollama", "local_tfidf"}:
        raise ValueError(f"Geçersiz embedding sağlayıcısı: '{eff_emb}'")
    eff_skip_vid = cur_skip_vid if skip_videos is None else bool(skip_videos)

    vision_sec["language"] = eff_lang
    vision_sec["embedding_provider"] = eff_emb
    vision_sec["skip_videos"] = eff_skip_vid
    scan_sec["skip_videos"] = eff_skip_vid

    atomic_write_text(
        config_path,
        yaml.safe_dump(raw_cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    key_saved = False
    if api_key and api_key.strip():
        _upsert_env_var(env_path, "GEMINI_API_KEY", api_key.strip())
        key_saved = True

    has_key = key_saved or bool((os.environ.get("GEMINI_API_KEY") or "").strip())
    tbl = Table(title="Kurulum Tamamlandı")
    tbl.add_column("Ayar", style="cyan")
    tbl.add_column("Değer", style="bold green")
    tbl.add_row("Yapılandırma", str(config_path))
    tbl.add_row("Dil (language)", eff_lang)
    tbl.add_row("Embedding Sağlayıcısı", eff_emb)
    tbl.add_row("Videoları Atla (skip_videos)", str(eff_skip_vid))
    tbl.add_row("GEMINI_API_KEY", "Hazır" if has_key else "Eksik (.env içine eklenmedi)")
    console.print(tbl)
    console.print("[dim]Sonraki adım: `python main.py init-login` ardından `python main.py run`[/dim]")

    return {
        "config_path": str(config_path),
        "language": eff_lang,
        "embedding_provider": eff_emb,
        "skip_videos": eff_skip_vid,
        "api_key_ready": has_key,
    }


def compare_plan_files(plan_a_path: Path, plan_b_path: Path) -> dict[str, Any]:
    """Compare two PlanDocument JSON files across action counts, album count, and similarity."""
    from src.models import PlanDocument

    doc_a = PlanDocument.model_validate_json(plan_a_path.read_text(encoding="utf-8"))
    doc_b = PlanDocument.model_validate_json(plan_b_path.read_text(encoding="utf-8"))

    def _summarize(doc: PlanDocument) -> dict[str, Any]:
        counts: dict[str, int] = {}
        albums: set[str] = set()
        sims: list[float] = []
        for act in doc.actions:
            counts[act.action_type] = counts.get(act.action_type, 0) + 1
            if act.action_type in {"add_to_existing", "create_and_add", "noise_album"} and act.target_album_title:
                albums.add(act.target_album_title.strip().lower())
            if act.similarity_score is not None:
                sims.append(float(act.similarity_score))
        writable = (
            counts.get("add_to_existing", 0)
            + counts.get("create_and_add", 0)
            + counts.get("noise_album", 0)
        )
        return {
            "plan_run_id": doc.plan_run_id,
            "total": doc.total_photos,
            "writable": writable,
            "add_to_existing": counts.get("add_to_existing", 0),
            "create_and_add": counts.get("create_and_add", 0),
            "noise_album": counts.get("noise_album", 0),
            "unassigned_review": counts.get("unassigned_review", 0),
            "skip": counts.get("skip", 0),
            "distinct_albums": len(albums),
            "avg_similarity": (sum(sims) / len(sims)) if sims else 0.0,
            "review_clusters": len(doc.unassigned_review),
        }

    sum_a = _summarize(doc_a)
    sum_b = _summarize(doc_b)

    # Stability ARI and reassignment (churn) rate over overlapping media_keys
    from sklearn.metrics import adjusted_rand_score

    def _assign_map(doc: PlanDocument) -> dict[str, str]:
        out: dict[str, str] = {}
        for act in doc.actions:
            tgt = (act.target_album_title or "").strip().casefold()
            out[act.media_key] = f"{act.action_type}:{tgt}"
        return out

    map_a = _assign_map(doc_a)
    map_b = _assign_map(doc_b)
    common_keys = sorted(set(map_a) & set(map_b))
    if common_keys:
        la = [map_a[k] for k in common_keys]
        lb = [map_b[k] for k in common_keys]
        stability_ari = float(adjusted_rand_score(la, lb))
        changed = sum(1 for a_val, b_val in zip(la, lb, strict=True) if a_val != b_val)
        reassignment_rate = changed / len(common_keys)
    else:
        stability_ari = 0.0
        reassignment_rate = 0.0

    tbl = Table(title="Plan Karşılaştırması")
    tbl.add_column("Metrik", style="cyan")
    tbl.add_column(plan_a_path.name, justify="right", style="white")
    tbl.add_column(plan_b_path.name, justify="right", style="bold green")
    tbl.add_column("Fark (B - A)", justify="right", style="magenta")

    rows = [
        ("Plan ID", sum_a["plan_run_id"], sum_b["plan_run_id"], "-"),
        ("Toplam Fotoğraf", str(sum_a["total"]), str(sum_b["total"]), f"{sum_b['total'] - sum_a['total']:+d}"),
        ("Yazılacak (Toplam)", str(sum_a["writable"]), str(sum_b["writable"]), f"{sum_b['writable'] - sum_a['writable']:+d}"),
        ("Mevcut Albüme (add_to_existing)", str(sum_a["add_to_existing"]), str(sum_b["add_to_existing"]), f"{sum_b['add_to_existing'] - sum_a['add_to_existing']:+d}"),
        ("Yeni Albüm (create_and_add)", str(sum_a["create_and_add"]), str(sum_b["create_and_add"]), f"{sum_b['create_and_add'] - sum_a['create_and_add']:+d}"),
        ("İnceleme (unassigned_review)", str(sum_a["unassigned_review"]), str(sum_b["unassigned_review"]), f"{sum_b['unassigned_review'] - sum_a['unassigned_review']:+d}"),
        ("Farklı Hedef Albüm Sayısı", str(sum_a["distinct_albums"]), str(sum_b["distinct_albums"]), f"{sum_b['distinct_albums'] - sum_a['distinct_albums']:+d}"),
        ("Ortalama Benzerlik", f"{sum_a['avg_similarity']:.3f}", f"{sum_b['avg_similarity']:.3f}", f"{sum_b['avg_similarity'] - sum_a['avg_similarity']:+.3f}"),
        ("Ortak Kararlılık (stability_ari)", "-", f"{stability_ari:.3f}", f"ortak={len(common_keys)}"),
        ("Yeniden Atama Oranı (churn)", "-", f"{reassignment_rate:.1%}", "-"),
    ]
    for label, va, vb, diff in rows:
        tbl.add_row(label, va, vb, diff)
    console.print(tbl)

    return {
        "plan_a": sum_a,
        "plan_b": sum_b,
        "common_photos": len(common_keys),
        "stability_ari": round(stability_ari, 4),
        "reassignment_rate": round(reassignment_rate, 4),
    }
