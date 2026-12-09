"""Offline maintenance, metadata backfill, cache cleanup, and health diagnostics."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from src.config import AppConfig
from src.database import Database

console = Console()


def run_backfill_metadata(config: AppConfig) -> dict[str, int]:
    """Backfill filename timestamps, missing taken_at_ms, and source_hint locally offline."""
    config.ensure_directories()
    db_path = config.resolve_path(config.paths.db_path)
    with Database(db_path) as db:
        stats = db.backfill_photo_metadata()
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
    tbl.add_row("Kalan taken_at_ms=NULL Kayıt", str(result["remaining_missing_taken_at"]))
    console.print(tbl)
    return result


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

    total_bytes = cs_bytes + thumb_bytes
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
    tbl.add_row("Toplam", str((deleted_cs + deleted_thumbs) if execute else (len(cs_files) + len(thumb_candidates))), f"{total_bytes / (1024 * 1024):.2f}")
    console.print(tbl)
    if not execute and (cs_files or thumb_candidates):
        console.print("[dim]Silme işlemini onaylamak için `--execute` ekleyin.[/dim]")

    return {
        "execute": execute,
        "contact_sheet_files": len(cs_files),
        "contact_sheet_bytes": cs_bytes,
        "deleted_contact_sheets": deleted_cs,
        "completed_thumb_files": len(thumb_candidates),
        "completed_thumb_bytes": thumb_bytes,
        "deleted_completed_thumbs": deleted_thumbs,
        "total_bytes": total_bytes,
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


def run_doctor(config: AppConfig, *, config_path: Path = Path("config.yaml")) -> dict[str, Any]:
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
    pending_count = 0
    unembedded_non_noise = 0
    missing_taken_at = 0
    legacy_taxonomy = 0
    total_videos = 0
    skipped_videos = 0
    total_photos = 0

    if db_path.exists():
        with Database(db_path) as db:
            chk_row = db.conn.execute("PRAGMA quick_check").fetchone()
            sqlite_integrity = str(chk_row[0]) if chk_row else "unknown"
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
    tbl.add_row("SQLite Bütünlüğü (quick_check)", f"[green]{sqlite_integrity}[/green]" if sqlite_integrity == "ok" else sqlite_integrity)
    tbl.add_row("Video Politikası (skip_videos)", f"{config.vision.skip_videos} (Toplam video: {total_videos}, Atlanan: {skipped_videos})")
    tbl.add_row("Aktif Embedding Sağlayıcısı", f"{config.vision.embedding_provider} ({config.clustering.algorithm})")
    tbl.add_row("Analiz Kuyruğu (pending)", str(pending_count))
    tbl.add_row("Embedding Bekleyen (non-noise)", str(unembedded_non_noise))
    tbl.add_row("Eksik taken_at_ms", str(missing_taken_at))
    tbl.add_row("Eski Taksonomi (backfill-taxonomy)", str(legacy_taxonomy))
    tbl.add_row("Disk Kullanımı", f"DB: {db_bytes / (1024 * 1024):.1f} MB · Thumbnails: {thumbs_bytes / (1024 * 1024):.1f} MB · Contact Sheets: {cs_bytes / (1024 * 1024):.1f} MB")
    console.print(tbl)

    return {
        "api_key_set": api_key_set,
        "env_exists": env_exists,
        "chrome_profile_exists": chrome_dir.exists(),
        "sqlite_integrity": sqlite_integrity,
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
