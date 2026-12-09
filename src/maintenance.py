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

from src.config import AppConfig
from src.database import Database
from src.embeddings import resolve_effective_embedding_spec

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
    if config.vision.embedding_provider == "gemini" and config.vision.embedding_output_dim is None:
        tbl.add_row("Vektör Optimizasyon İpucu", "[yellow]embedding_output_dim: 768 önerilir (4x daha hızlı & hafif önbellek)[/yellow]")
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
    eff_provider, eff_model, _ = resolve_effective_embedding_spec(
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
            for r in pending_rows:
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

            target_albums = db.get_target_albums_for_planning(
                include_shared=config.albums.allow_shared_album_writes,
                only_eligible=True,
            )
            albums_need_emb = sum(
                1
                for a in target_albums
                if eff_provider != "local_tfidf"
                and (not a["centroid_blob"] or (a["embedding_model"] and a["embedding_model"] != eff_model))
            )
            analyzed_rows = db.get_analyzed_photos_for_planning(
                skip_in_albums=eff_skip_albums,
                skip_videos=eff_skip_videos,
            )
            photos_need_emb = sum(
                1
                for r in analyzed_rows
                if eff_provider != "local_tfidf"
                and not r["is_noise"]
                and (not r["embedding_blob"] or (r["embedding_model"] and r["embedding_model"] != eff_model))
            )
            batch_lim = 100 if eff_provider == "gemini" else 32
            if eff_provider != "local_tfidf":
                embed_api_calls = math.ceil((albums_need_emb * 3 + photos_need_emb) / batch_lim)

            taxonomy_rows = len(db.get_analyses_needing_taxonomy_backfill())
            taxonomy_api_calls = math.ceil(taxonomy_rows / 40)

    tbl = Table(title="API Kota ve Maliyet Tahmini (Çevrimdışı Dry-Run)")
    tbl.add_column("Aşama / İşlem", style="cyan")
    tbl.add_column("Öğe Adedi", justify="right")
    tbl.add_column("Tahmini API Çağrısı", style="bold green", justify="right")
    tbl.add_row(
        f"Vision Analizi ({config.vision.mode}, {config.vision.model})",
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
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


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

    config_path.write_text(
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
    ]
    for label, va, vb, diff in rows:
        tbl.add_row(label, va, vb, diff)
    console.print(tbl)

    return {"plan_a": sum_a, "plan_b": sum_b}
