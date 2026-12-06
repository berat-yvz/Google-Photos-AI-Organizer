"""Central CLI entrypoint for Google Photos AI Thematic Album Organizer."""

from __future__ import annotations

import asyncio
import webbrowser
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.album_auditor import run_audit_albums
from src.auth_and_scraper import run_init_login, run_scan, run_sync_albums
from src.cluster_planner import run_plan
from src.config import load_config
from src.database import Database
from src.executor import run_execute
from src.preview_report import build_preview_from_plan_file
from src.safety import SafetyViolationError
from src.vision_analyzer import DailyQuotaExhaustedError, MissingApiKeyError, run_analyze

app = typer.Typer(
    name="gphotos-organizer",
    help="Google Fotoğraflar AI Tematik Albüm Organizatörü (4 Fazlı RPC + Vision Pipeline)",
    no_args_is_help=True,
)
console = Console()


@app.command("init-login")
def init_login(
    cdp: bool = typer.Option(
        False,
        "--cdp",
        help="Otomasyon bayraksız masaüstü Chrome'u CDP ile başlatarak bağlan (anti-bot yedeği).",
    ),
    cdp_url: Optional[str] = typer.Option(
        None,
        "--cdp-url",
        help="Açık bir Chrome remote-debugging adresine bağlan (ör. http://127.0.0.1:9222).",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Kalıcı Chrome profilinde Google Fotoğraflar oturumunu bir kez açar ve doğrular."""
    config = load_config(config_path)
    asyncio.run(run_init_login(config, cdp_mode=cdp, cdp_url=cdp_url))


@app.command("scan")
def scan(
    limit: int = typer.Option(200, "--limit", "-n", min=1, help="Kuyruğa alınacak hedef fotoğraf sayısı."),
    skip_in_albums: Optional[bool] = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Halihazırda herhangi bir albümde bulunan fotoğrafları atla (varsayılan: config.yaml -> true).",
    ),
    skip_album_sync: bool = typer.Option(
        False,
        "--skip-album-sync",
        help="Mevcut albüm senkronizasyonunu atla ve yerel DB indeksini kullan.",
    ),
    resume: bool = typer.Option(
        False,
        "--resume",
        help="Kaldığı kütüphane sayfasından (scan_state imleci) devam et.",
    ),
    reset_cursor: bool = typer.Option(
        False,
        "--reset-cursor",
        help="Kayıtlı tarama sayfa imlecini sıfırlayıp en baştan tara.",
    ),
    force_full_album_sync: bool = typer.Option(
        False,
        "--force-full-album-sync",
        help="Değişmeyen albümleri atlamadan tüm albüm içeriklerini yeniden çek.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 1: Mevcut albümleri ve kütüphaneyi batchexecute RPC ile tarar, thumbnail ve dHash üretir."""
    config = load_config(config_path)
    asyncio.run(
        run_scan(
            config,
            limit=limit,
            skip_in_albums=skip_in_albums,
            sync_albums=not skip_album_sync,
            resume=resume,
            reset_cursor=reset_cursor,
            force_full_album_sync=force_full_album_sync,
        )
    )


@app.command("sync-albums")
def sync_albums_cmd(
    force_full: bool = typer.Option(
        False,
        "--force-full",
        help="Delta önbelleğini yoksayıp tüm albüm içeriklerini yeniden çek.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Sadece Google Fotoğraflar albüm listesini, yeniden adlandırmaları ve tematik uygunluğu senkronize eder."""
    config = load_config(config_path)
    asyncio.run(run_sync_albums(config, force_full=force_full))


@app.command("audit-albums")
def audit_albums_cmd(
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Yerel veritabanındaki mevcut albümleri denetler, dondurma nedenlerini ve örtüşen grupları raporlar."""
    config = load_config(config_path)
    run_audit_albums(config)


@app.command("analyze")
def analyze(
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        "-n",
        min=1,
        help="Analiz edilecek maksimum temsilci fotoğraf sayısı (varsayılan: tüm bekleyenler).",
    ),
    batch_size: int = typer.Option(9, "--batch-size", min=1, max=16, help="Contact-sheet başına görsel sayısı."),
    mode: Optional[str] = typer.Option(None, "--mode", help="Analiz modu: contact_sheet veya multi_image."),
    skip_in_albums: Optional[bool] = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Albümde olan fotoğrafları analiz dışı bırak (varsayılan: config.yaml -> true).",
    ),
    enrich_albums: Optional[bool] = typer.Option(
        None,
        "--enrich-albums/--no-enrich-albums",
        help="Mevcut albümlerin örnek görsellerinden profil açıklaması üret.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 2: Gemini Vision ile 3x3 contact-sheet ve tekil doğrulamalı görsel analizi."""
    config = load_config(config_path)
    env_target = Path.cwd() / ".env"
    try:
        run_analyze(
            config,
            limit=limit,
            batch_size=batch_size,
            mode=mode,
            skip_in_albums=skip_in_albums,
            enrich_albums=enrich_albums,
        )
    except MissingApiKeyError as exc:
        console.print(
            Panel.fit(
                f"[bold red]{exc}[/bold red]\n\n"
                "1. Google AI Studio üzerinden ücretsiz veya faturalı bir anahtar alın:\n"
                "   [cyan]https://aistudio.google.com/apikey[/cyan]\n\n"
                "2. Anahtarı sohbete yapıştırmadan doğrudan PowerShell'de gizli girdiyle `.env` dosyasına kaydetmek için:\n"
                "[green]$sec = Read-Host 'GEMINI_API_KEY (gizli)' -AsSecureString; "
                "$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto("
                "[Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)); "
                f"Add-Content -Path '{env_target}' -Value \"GEMINI_API_KEY=$key\"[/green]",
                title="Gemini API Anahtarı Gerekli",
                border_style="yellow",
            )
        )
        raise typer.Exit(code=1) from None


@app.command("plan")
def plan(
    min_album_size: Optional[int] = typer.Option(
        None, "--min-album-size", min=1, help="Yeni çatı albümler için minimum fotoğraf sayısı."
    ),
    merge_min_similarity: Optional[float] = typer.Option(
        None,
        "--merge-min-similarity",
        min=0.0,
        max=1.0,
        help="Mikro kümelerin birleştirilebilmesi için minimum kosinüs benzerliği.",
    ),
    skip_in_albums: Optional[bool] = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Albümde olan fotoğrafları planlama dışı bırak (varsayılan: config.yaml -> true).",
    ),
    enable_abtt_csls: Optional[bool] = typer.Option(
        None,
        "--abtt/--no-abtt",
        help="Anizotropi giderme (ABTT) ve CSLS merkezlik cezasını aç/kapat (varsayılan: config.yaml).",
    ),
    enable_borderline_judge: Optional[bool] = typer.Option(
        None,
        "--judge/--no-judge",
        help="Sınırda kalan mevcut albüm eşleşmeleri için toplu LLM Hakemi aç/kapat.",
    ),
    enable_session_smoothing: Optional[bool] = typer.Option(
        None,
        "--session-smoothing/--no-session-smoothing",
        help="Zaman/GPS mikro-oturum tutarlılığı ile sahipsiz kareleri baskın albüme çek.",
    ),
    cluster_algorithm: Optional[str] = typer.Option(
        None,
        "--cluster-algo",
        help="Kümeleme algoritması: agglomerative veya hdbscan (varsayılan: config.yaml).",
    ),
    only_cached_embeddings: bool = typer.Option(
        False,
        "--only-cached-embeddings",
        help="Yeni embedding API çağrısı yapma; yalnızca önbellekte vektörü olan ve gürültü fotoğraflarını planla.",
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Çıktı plan.json dosya yolu."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 3: Vektör kümeleme, çatı albüm konsolidasyonu ve Dry-Run plan.json üretimi."""
    config = load_config(config_path)
    env_target = Path.cwd() / ".env"
    try:
        run_plan(
            config,
            min_album_size=min_album_size,
            merge_min_similarity=merge_min_similarity,
            skip_in_albums=skip_in_albums,
            enable_abtt_csls=enable_abtt_csls,
            enable_borderline_judge=enable_borderline_judge,
            enable_session_smoothing=enable_session_smoothing,
            cluster_algorithm=cluster_algorithm,
            only_cached_embeddings=only_cached_embeddings,
            output_path=output,
        )
    except DailyQuotaExhaustedError as exc:
        console.print(
            Panel.fit(
                f"[bold red]{exc}[/bold red]\n\n"
                "Gemini Free Tier günlük kotası yenilenene kadar yeni embedding isteği gönderilemiyor.\n"
                "Şimdiden önbellekte vektörü hazır olan + gürültü fotoğraflarını planlamak için:\n"
                "[green]python main.py plan --cluster-algo hdbscan --only-cached-embeddings[/green]",
                title="Günlük API Kotası Doldu (Fail-Fast)",
                border_style="red",
            )
        )
        raise typer.Exit(code=1) from None
    except MissingApiKeyError as exc:
        console.print(
            Panel.fit(
                f"[bold red]{exc}[/bold red]\n\n"
                "1. Google AI Studio üzerinden ücretsiz bir anahtar alın:\n"
                "   [cyan]https://aistudio.google.com/apikey[/cyan]\n\n"
                "2. Anahtarı doğrudan PowerShell'de gizli girdiyle `.env` dosyasına kaydetmek için:\n"
                "[green]$sec = Read-Host 'GEMINI_API_KEY (gizli)' -AsSecureString; "
                "$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto("
                "[Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)); "
                f"Add-Content -Path '{env_target}' -Value \"GEMINI_API_KEY=$key\"[/green]",
                title="Gemini API Anahtarı Gerekli",
                border_style="yellow",
            )
        )
        raise typer.Exit(code=1) from None


@app.command("preview")
def preview_cmd(
    plan_file: Optional[Path] = typer.Option(None, "--plan", help="Önizlenecek plan.json yolu."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Çıktı HTML dosya yolu."),
    open_browser: bool = typer.Option(
        False,
        "--open",
        help="Oluşturulan HTML önizlemeyi varsayılan tarayıcıda aç.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Mevcut plan.json dosyası için çevrimdışı etkileşimli görsel HTML önizleme üretir."""
    config = load_config(config_path)
    try:
        out_path = build_preview_from_plan_file(
            config,
            plan_path=plan_file,
            output_path=output,
        )
    except FileNotFoundError as exc:
        console.print(f"[bold red]Hata:[/bold red] {exc}")
        raise typer.Exit(code=1) from None
    console.print(f"[bold green]Görsel önizleme oluşturuldu:[/bold green] {out_path}")
    if open_browser:
        webbrowser.open(out_path.resolve().as_uri())


@app.command("execute")
def execute(
    plan_file: Optional[Path] = typer.Option(None, "--plan", help="Onaylanmış plan.json yolu."),
    execute_flag: bool = typer.Option(
        False,
        "--execute",
        help="Onaylı planı Google Fotoğraflar üzerinde uygular (olmadan dry-run önizleme gösterir).",
    ),
    limit_actions: Optional[int] = typer.Option(
        None, "--limit-actions", min=1, help="Tek seferde uygulanacak maksimum yazma aksiyonu."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 4: Onaylanmış plan.json dosyasını allowlist korumalı batchexecute RPC ile uygular."""
    config = load_config(config_path)
    try:
        asyncio.run(
            run_execute(
                config,
                plan_path=plan_file,
                execute=execute_flag,
                limit_actions=limit_actions,
            )
        )
    except (FileNotFoundError, SafetyViolationError) as exc:
        console.print(f"[bold red]Hata:[/bold red] {exc}")
        raise typer.Exit(code=1) from None


@app.command("status")
def status(
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """SQLite veritabanındaki mevcut albüm ve fotoğraf boru hattı durumunu gösterir."""
    config = load_config(config_path)
    config.ensure_directories()
    with Database(config.resolve_path(config.paths.db_path)) as db:
        db.recompute_album_eligibility(
            exclude_dated=config.albums.exclude_dated_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )
        stats = db.get_pipeline_stats()
        run_history = db.get_completed_run_history(limit=5)
        saved_cursor = (
            db.get_scan_state(f"library_scan_cursor:{config.scan.library_source}") or ""
        ).strip()

    album_table = Table(title="Albüm İndeksi Durumu")
    album_table.add_column("Metrik", style="cyan")
    album_table.add_column("Değer", style="bold green", justify="right")
    album_table.add_row("Toplam Albüm", str(stats["total_albums"]))
    album_table.add_row("Sahip Olunan Albüm (Toplam)", str(stats["owned_albums"]))
    album_table.add_row("Yaşayan Tematik Albüm (Yazılabilir Hedef)", str(stats["eligible_owned_albums"]))
    album_table.add_row("Dondurulan / Hariç Tutulan Albüm (Salt-Okunur)", str(stats["frozen_owned_albums"]))
    album_table.add_row("Paylaşılan Albüm (v1 Salt-Okunur)", str(stats["shared_albums"]))
    album_table.add_row("Zenginleştirilen Albüm Profili", str(stats["enriched_albums_count"]))
    album_table.add_row("Albüm İçi Benzersiz Öğe (dedup_key)", str(stats["albumed_dedup_keys"]))
    album_table.add_row("Önbellekli Albüm Örneği", str(stats["album_samples_cached"]))

    photo_table = Table(title="Fotoğraf Boru Hattı Durumu")
    photo_table.add_column("Durum", style="cyan")
    photo_table.add_column("Adet", style="bold magenta", justify="right")
    photo_table.add_row("Toplam Kayıtlı Fotoğraf", str(stats["total_photos"]))
    for st, cnt in sorted(stats["photos_by_status"].items()):
        photo_table.add_row(f"  • {st}", str(cnt))
    photo_table.add_row("Önbellekli Thumbnail", str(stats["cached_thumbnails"]))
    photo_table.add_row("Bekleyen Burst Kopyası (Ücretsiz Miras)", str(stats["pending_burst_duplicates"]))
    photo_table.add_row("Analiz Kaydı (vision_analyses)", str(stats["analyzed_count"]))
    photo_table.add_row("Tespit Edilen Gürültü (Noise)", str(stats["noise_count"]))
    photo_table.add_row(
        "Tarama Sayfa İmleci (scan --resume)",
        "Kayıtlı (devam edilebilir)" if saved_cursor else "Başlangıçta",
    )

    console.print(album_table)
    console.print(photo_table)

    if run_history:
        hist_table = Table(title="Son Plan Geçmişi")
        hist_table.add_column("Plan ID", style="cyan")
        hist_table.add_column("Toplam", justify="right")
        hist_table.add_column("Tamamlanan", style="green", justify="right")
        hist_table.add_column("Bekleyen", style="yellow", justify="right")
        hist_table.add_column("Hata", style="red", justify="right")
        hist_table.add_column("Son Çalıştırma", style="white")
        for row in run_history:
            hist_table.add_row(
                row["plan_run_id"],
                str(row["total_actions"]),
                str(row["completed_actions"]),
                str(row["pending_actions"]),
                str(row["failed_actions"]),
                str(row["last_executed_at"] or "-"),
            )
        console.print(hist_table)


if __name__ == "__main__":
    app()
