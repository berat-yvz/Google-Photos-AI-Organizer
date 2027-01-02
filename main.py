"""Central CLI entrypoint for Google Photos AI Thematic Album Organizer."""

from __future__ import annotations

import asyncio
import sys
import webbrowser
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.album_auditor import run_audit_albums
from src.auth_and_scraper import run_init_login, run_scan, run_sync_albums, run_sync_people
from src.cli_ui import create_cli_console, emit_json_stdout
from src.cluster_planner import run_plan
from src.config import load_config
from src.database import Database
from src.executor import run_execute
from src.exit_codes import EX_DATAERR, EX_NOINPUT, map_exception_to_exit_code
from src.exporters import (
    backup_sqlite_database,
    export_bagit_archive,
    export_geojson,
    export_xmp_sidecars,
    verify_bagit_archive,
)
from src.geo_intelligence import OfflineGeoResolver
from src.maintenance import (
    compare_plan_files,
    run_backfill_metadata,
    run_cleanup,
    run_doctor,
    run_estimate,
    run_setup,
)
from src.mcp_server import ReadOnlyMcpServer
from src.preview_report import build_preview_from_plan_file, serve_plan_preview
from src.safety import SafetyViolationError
from src.taxonomy import TaxonomyValidationError, load_taxonomy_yaml
from src.vision_analyzer import (
    DailyQuotaExhaustedError,
    MissingApiKeyError,
    run_analyze,
    run_backfill_taxonomy,
)

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(
    name="gphotos-organizer",
    help="Google Fotoğraflar için tematik albüm düzenleyici (4 aşamalı RPC + Vision pipeline)",
    no_args_is_help=True,
)
console = create_cli_console(stderr=False)


@app.command("init-login")
def init_login(
    cdp: bool | None = typer.Option(
        None,
        "--cdp/--no-cdp",
        help="Otomasyon bayrağı olmadan masaüstü Chrome ile aç (varsayılan: otomatik).",
    ),
    cdp_url: str | None = typer.Option(
        None,
        "--cdp-url",
        help="Açık bir Chrome remote-debugging adresine bağlan (ör. http://127.0.0.1:9222).",
    ),
    timeout: int = typer.Option(
        300,
        "--timeout",
        min=15,
        max=900,
        help="Giriş tamamlanması için maksimum bekleme süresi (saniye).",
    ),
    check_only: bool = typer.Option(
        False,
        "--check-only",
        help="Yeni giriş beklemeden yalnızca mevcut oturumun aktif olup olmadığını doğrula.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Kalıcı Chrome profilinde Google Fotoğraflar oturumunu açar ve otomatik doğrular."""
    config = load_config(config_path)
    asyncio.run(
        run_init_login(
            config,
            cdp_mode=cdp,
            cdp_url=cdp_url,
            timeout_sec=timeout,
            check_only=check_only,
        )
    )


def _print_missing_api_key_panel(exc: Exception, env_target: Path) -> None:
    console.print(
        Panel.fit(
            f"[bold red]{exc}[/bold red]\n\n"
            "1. Google AI Studio üzerinden ücretsiz veya faturalı bir anahtar alın:\n"
            "   [cyan]https://aistudio.google.com/apikey[/cyan]\n\n"
            "2. Anahtarı ekrana yazdırmadan PowerShell üzerinden `.env` dosyasına eklemek için:\n"
            "[green]$sec = Read-Host 'GEMINI_API_KEY (gizli)' -AsSecureString; "
            "$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto("
            "[Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)); "
            f"Add-Content -Path '{env_target}' -Value \"GEMINI_API_KEY=$key\"[/green]",
            title="Gemini API Anahtarı Gerekli",
            border_style="yellow",
        )
    )


def _set_vision(config, provider: str | None, shield: bool | None) -> None:
    if provider is not None:
        if provider not in {"gemini", "ollama", "openai_compat"}:
            raise typer.BadParameter("gemini | ollama | openai_compat")
        config.vision.provider = provider
    if shield is not None:
        config.vision.sensitive_shield = shield


def _import(config, backend: str, root: Path | None, limit: int | None, skip: bool | None) -> None:
    from src.backends.ingest import import_library
    if root is None or backend not in {"local", "takeout"}:
        raise typer.BadParameter("--backend local|takeout --root DIR")
    emit_json_stdout(import_library(config, backend, root, limit, skip))


@app.command("import-takeout")
def import_takeout(
    root: Path = typer.Argument(..., exists=True, file_okay=False),
    limit: int | None = typer.Option(None, "--limit", min=1),
    skip_videos: bool | None = typer.Option(None, "--skip-videos/--no-skip-videos"),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c"),
) -> None:
    """Takeout arşivini tara / Import extracted Takeout."""
    _import(load_config(config_path), "takeout", root, limit, skip_videos)


@app.command("smart-albums")
def smart_albums(
    rule: Path = typer.Argument(..., exists=True, dir_okay=False),
    output: Path | None = typer.Option(None, "--output", "-o", help="JSON → Panel / Gallery"),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c"),
) -> None:
    """Akıllı albüm kuralını sorgula / Preview a JSON rule without writes."""
    from src.smart_albums import SmartAlbumRule, evaluate_smart_album_rule
    config = load_config(config_path)
    parsed = SmartAlbumRule.model_validate_json(rule.read_text(encoding="utf-8"))
    with Database(config.resolve_path(config.paths.db_path)) as db:
        result = evaluate_smart_album_rule(db, parsed)
    if output:
        import json

        from src.atomic_io import atomic_write_text

        if output.exists() or output.suffix.lower() != ".json":
            raise typer.BadParameter("Choose a new .json file")
        atomic_write_text(output, json.dumps(result, ensure_ascii=False))
    emit_json_stdout(result)


@app.command("scan")
def scan(
    backend: str = typer.Option("google", "--backend", help="google | local | takeout"),
    root: Path | None = typer.Option(None, "--root", exists=True, file_okay=False),
    limit: int = typer.Option(200, "--limit", "-n", min=1, help="Kuyruğa alınacak hedef fotoğraf sayısı."),
    skip_in_albums: bool | None = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Halihazırda herhangi bir albümde bulunan fotoğrafları atla (varsayılan: config.yaml -> true).",
    ),
    skip_videos: bool | None = typer.Option(
        None,
        "--skip-videos/--no-skip-videos",
        help="Videoları albümleme ve görsel analiz kuyruğundan hariç tut (varsayılan: config.yaml -> true).",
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
    """Faz 1: Mevcut albümleri ve kütüphaneyi tarar, thumbnail ve dHash üretir."""
    config = load_config(config_path)
    if backend != "google" or root is not None:
        _import(config, backend, root, limit, skip_videos)
    else:
        asyncio.run(
            run_scan(
                config,
                limit=limit,
                skip_in_albums=skip_in_albums,
                skip_videos=skip_videos,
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
    """Yalnızca Google Fotoğraflar albüm listesini ve tematik uygunluk durumunu senkronize eder."""
    config = load_config(config_path)
    asyncio.run(run_sync_albums(config, force_full=force_full))


@app.command("sync-people")
def sync_people_cmd(
    max_clusters: int | None = typer.Option(
        None,
        "--max-clusters",
        min=1,
        max=200,
        help="Senkronize edilecek maksimum kişi/evcil hayvan kümesi sayısı.",
    ),
    max_pages: int | None = typer.Option(
        None,
        "--max-pages",
        min=1,
        max=30,
        help="Küme başına taranacak maksimum EzkLib sayfası.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Google Fotoğraflar Kişiler & Evcil Hayvanlar kümelerini salt-okunur indeksler (anonim alias ile)."""
    config = load_config(config_path)
    asyncio.run(run_sync_people(config, max_clusters=max_clusters, max_pages=max_pages))


@app.command("audit-albums")
def audit_albums_cmd(
    apply: bool = typer.Option(
        False,
        "--apply",
        help="Önerilen blocklist ve canonical_album_map birleştirmelerini (.bak yedeği alarak) config.yaml dosyasına uygular.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Yerel veritabanındaki mevcut albümleri denetler, dondurma nedenlerini ve örtüşen albümleri listeler."""
    config = load_config(config_path)
    run_audit_albums(config, apply_to_config=apply, config_path=config_path)


@app.command("geo-enrich")
def geo_enrich_cmd(
    no_download: bool = typer.Option(
        False,
        "--no-download",
        help="GeoNames cities15000 veritabanını indirmeden yalnızca yerleşik/önbellek şehirleriyle çalıştır.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Yerel DB'deki GPS koordinatlarını çevrimdışı çözer, Ev Üssünü (Home Base) bulur ve gezi konumlarını tamamlar."""
    config = load_config(config_path)
    config.ensure_directories()
    geo_cache_dir = config.resolve_path("data/.cache/geo")
    auto_dl = config.scan.auto_download_geonames and not no_download
    resolver = OfflineGeoResolver.from_cache_or_seed(geo_cache_dir, auto_download=auto_dl)
    manual_home = (
        (float(config.scan.home_base_coords[0]), float(config.scan.home_base_coords[1]))
        if config.scan.home_base_coords and len(config.scan.home_base_coords) >= 2
        else None
    )
    with Database(config.resolve_path(config.paths.db_path)) as db:
        temporal_prop = 0
        if config.scan.enable_temporal_geo_propagation:
            temporal_prop = db.propagate_temporal_locations(
                max_gap_minutes=config.scan.geo_propagation_max_gap_minutes,
                max_distance_meters=config.scan.geo_propagation_max_distance_meters,
            )
        stats = db.enrich_photos_geo_intelligence(
            resolver,
            home_base_radius_km=config.scan.home_base_radius_km,
            day_trip_max_km=config.scan.day_trip_max_km,
            trip_bracket_max_hours=config.scan.trip_geo_bracket_max_hours,
            manual_home_coords=manual_home,
        )

    table = Table(title="Çevrimdışı Geo-Zeka Özeti")
    table.add_column("Metrik", style="cyan")
    table.add_column("Değer", style="bold green", justify="right")
    table.add_row(
        "Ev Üssü (Home Base)",
        f"{stats['home_base_city']} ({stats['home_base_days']} farklı gün)"
        if stats["home_base_city"]
        else "Tespit edilemedi",
    )
    table.add_row("Komşu Karelerden Konum Tamamlanan", str(temporal_prop))
    table.add_row("Koordinattan Çözülen Kare", str(stats["resolved_coords"]))
    table.add_row("Eksik location_name Doldurulan", str(stats["filled_missing_location_names"]))
    table.add_row("Ev Üssü Çekimi (home_base)", str(stats["home_base_photos"]))
    table.add_row("Günübirlik Çekim (day_trip)", str(stats["day_trip_photos"]))
    table.add_row("Şehir Dışı / Yurt Dışı Gezi", str(stats["trip_photos"]))
    table.add_row("Gezi Arası Tamamlanan (Bracket)", str(stats["bracket_propagated"]))
    console.print(table)


@app.command("analyze")
def analyze(
    provider: str | None = typer.Option(None, "--provider", help="Vision: gemini | ollama | openai_compat"),
    shield: bool | None = typer.Option(None, "--sensitive-shield/--no-sensitive-shield"),
    limit: int | None = typer.Option(
        None,
        "--limit",
        "-n",
        min=1,
        help="Analiz edilecek maksimum temsilci fotoğraf sayısı (varsayılan: tüm bekleyenler).",
    ),
    batch_size: int = typer.Option(9, "--batch-size", min=1, max=16, help="Contact-sheet başına görsel sayısı."),
    mode: str | None = typer.Option(None, "--mode", help="Analiz modu: contact_sheet veya multi_image."),
    skip_in_albums: bool | None = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Albümde olan fotoğrafları analiz dışı bırak (varsayılan: config.yaml -> true).",
    ),
    skip_videos: bool | None = typer.Option(
        None,
        "--skip-videos/--no-skip-videos",
        help="Videoları görsel analiz dışı bırak (varsayılan: config.yaml -> true).",
    ),
    enrich_albums: bool | None = typer.Option(
        None,
        "--enrich-albums/--no-enrich-albums",
        help="Mevcut albümlerin örnek görsellerinden profil açıklaması üret.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 2: Ön filtreleme ve Gemini Vision (3x3 contact-sheet) ile görselleri analiz eder."""
    config = load_config(config_path)
    _set_vision(config, provider, shield)
    env_target = Path.cwd() / ".env"
    try:
        run_analyze(
            config,
            limit=limit,
            batch_size=batch_size,
            mode=mode,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
            enrich_albums=enrich_albums,
        )
    except MissingApiKeyError as exc:
        _print_missing_api_key_panel(exc, env_target)
        raise typer.Exit(code=1) from None


@app.command("plan")
def plan(
    fusion: bool = typer.Option(False, "--fusion", help="Yerel önerileri yenile / Refresh local suggestions"),
    provider: str | None = typer.Option(None, "--provider", help="gemini | ollama | openai_compat"),
    min_album_size: int | None = typer.Option(
        None, "--min-album-size", min=1, help="Yeni çatı albümler için minimum fotoğraf sayısı."
    ),
    merge_min_similarity: float | None = typer.Option(
        None,
        "--merge-min-similarity",
        min=0.0,
        max=1.0,
        help="Mikro kümelerin birleştirilebilmesi için minimum kosinüs benzerliği.",
    ),
    skip_in_albums: bool | None = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Albümde olan fotoğrafları planlama dışı bırak (varsayılan: config.yaml -> true).",
    ),
    skip_videos: bool | None = typer.Option(
        None,
        "--skip-videos/--no-skip-videos",
        help="Videoları planlama dışı bırak (varsayılan: config.yaml -> true).",
    ),
    embedding_provider: str | None = typer.Option(
        None,
        "--embedding-provider",
        help="Embedding sağlayıcısı: gemini, ollama veya local_tfidf (varsayılan: config.yaml).",
    ),
    enable_abtt_csls: bool | None = typer.Option(
        None,
        "--abtt/--no-abtt",
        help="ABTT ve CSLS benzerlik düzeltmesini aç/kapat (varsayılan: config.yaml).",
    ),
    enable_borderline_judge: bool | None = typer.Option(
        None,
        "--judge/--no-judge",
        help="Sınırda kalan mevcut albüm eşleşmeleri için LLM doğrulamasını aç/kapat.",
    ),
    enable_session_smoothing: bool | None = typer.Option(
        None,
        "--session-smoothing/--no-session-smoothing",
        help="Aynı çekim oturumundaki (zaman/GPS) kararsız kareleri baskın albüme ekle.",
    ),
    cluster_algorithm: str | None = typer.Option(
        None,
        "--cluster-algo",
        help="Kümeleme algoritması: agglomerative, hdbscan veya finch (varsayılan: config.yaml).",
    ),
    only_cached_embeddings: bool = typer.Option(
        False,
        "--only-cached-embeddings",
        help="Yeni embedding API çağrısı yapma; yalnızca önbellekte vektörü olan ve gürültü fotoğraflarını planla.",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Çıktı plan.json dosya yolu."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 3: Vektör kümeleme, albüm eşleştirme ve dry-run plan.json üretimi."""
    config = load_config(config_path)
    if fusion:
        from src.fusion_plan import refresh_plan

        if not config_path.is_file():
            raise typer.BadParameter("Missing fusion configuration / Öneri yapılandırması bulunamadı.")
        try:
            count = refresh_plan(config, output)
        except (ValueError, KeyError, OSError) as exc:
            raise typer.BadParameter("Check plan.json and fusion-inputs.npz / Yerel model girdilerini kontrol edin.") from exc
        console.print(("Local suggestions" if config.vision.language == "en" else "Yerel öneriler") + f" · {count}")
        return
    _set_vision(config, provider, None)
    env_target = Path.cwd() / ".env"
    try:
        run_plan(
            config,
            min_album_size=min_album_size,
            merge_min_similarity=merge_min_similarity,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
            embedding_provider=embedding_provider,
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
                "Önbellekte vektörü hazır olan ve gürültü olarak işaretlenen fotoğrafları şimdi planlamak için:\n"
                "[green]python main.py plan --cluster-algo hdbscan --only-cached-embeddings[/green]",
                title="Günlük API Kotası Doldu",
                border_style="red",
            )
        )
        raise typer.Exit(code=1) from None
    except MissingApiKeyError as exc:
        _print_missing_api_key_panel(exc, env_target)
        raise typer.Exit(code=1) from None
    except ValueError as exc:
        console.print(f"[bold red]Hata:[/bold red] {exc}")
        raise typer.Exit(code=1) from None


@app.command("preview")
def preview_cmd(
    plan_file: Path | None = typer.Option(None, "--plan", help="Önizlenecek plan.json yolu."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Çıktı HTML dosya yolu."),
    open_browser: bool = typer.Option(
        False,
        "--open",
        help="Oluşturulan HTML önizlemeyi varsayılan tarayıcıda aç.",
    ),
    serve: bool = typer.Option(
        False,
        "--serve",
        help="Düzenlemeleri doğrudan plan.json ve SQLite'a kaydeden yerel önizleme sunucusunu başlat.",
    ),
    port: int = typer.Option(
        8765,
        "--port",
        min=0,
        max=65535,
        help="--serve modu için yerel HTTP portu (varsayılan: 8765).",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Mevcut plan.json dosyası için interaktif HTML önizleme üretir veya yerel edit sunucusu açar."""
    config = load_config(config_path)
    try:
        if serve:
            serve_plan_preview(
                config,
                plan_path=plan_file,
                output_path=output,
                port=port,
                open_browser=open_browser,
                config_path=config_path,
            )
            return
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


@app.command("ui")
def ui_cmd(
    port: int = typer.Option(
        8765,
        "--port",
        min=0,
        max=65535,
        help="Yerel kontrol paneli HTTP portu (varsayılan: 8765).",
    ),
    no_open: bool = typer.Option(
        False,
        "--no-open",
        help="Tarayıcıyı otomatik açma.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Tarama, analiz, planlama ve uygulama işlemlerini yöneten web kontrol panelini başlatır."""
    config = load_config(config_path)
    serve_plan_preview(
        config,
        port=port,
        open_browser=not no_open,
        config_path=config_path,
    )


@app.command("execute")
def execute(
    plan_file: Path | None = typer.Option(None, "--plan", help="Onaylanmış plan.json yolu."),
    execute_flag: bool = typer.Option(
        False,
        "--execute",
        help="Onaylı planı Google Fotoğraflar'a uygular (verilmezse dry-run önizleme gösterir).",
    ),
    limit_actions: int | None = typer.Option(
        None, "--limit-actions", min=1, help="Tek seferde uygulanacak maksimum yazma aksiyonu."
    ),
    only_album: list[str] | None = typer.Option(
        None,
        "--only-album",
        help="Yalnızca belirtilen hedef albüm başlıklarını uygula (birden fazla kez verilebilir).",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 4: Onaylı plan.json dosyasını allowlist korumalı RPC ile Google Fotoğraflar'a uygular."""
    config = load_config(config_path)
    try:
        asyncio.run(
            run_execute(
                config,
                plan_path=plan_file,
                execute=execute_flag,
                limit_actions=limit_actions,
                only_albums=only_album,
            )
        )
    except (FileNotFoundError, SafetyViolationError) as exc:
        console.print(f"[bold red]Hata:[/bold red] {exc}")
        raise typer.Exit(code=map_exception_to_exit_code(exc)) from None


@app.command("status")
def status(
    as_json: bool = typer.Option(False, "--json", help="Çıktıyı saf UTF-8 JSON olarak stdout'a yazdır."),
    profile: str | None = typer.Option(None, "--profile", help="İzole profil adı (data/profiles/<ad>/)."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """SQLite veritabanındaki albüm indeksi ve pipeline durumunu gösterir."""
    config = load_config(config_path, profile=profile)
    config.ensure_directories()
    with Database(config.resolve_path(config.paths.db_path)) as db:
        db.recompute_album_eligibility(
            exclude_dated=config.albums.exclude_dated_existing_albums,
            exclude_catchall=config.albums.exclude_catchall_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )
        stats = db.get_pipeline_stats()
        run_history = db.get_completed_run_history(limit=5)
        api_usage = db.get_api_usage_summary(hours=24)
        saved_cursor = (
            db.get_scan_state(f"library_scan_cursor:{config.scan.library_source}") or ""
        ).strip()

    if as_json:
        emit_json_stdout(
            {
                "profile": profile or "default",
                "stats": stats,
                "run_history": run_history,
                "api_usage_24h": api_usage,
                "has_saved_cursor": bool(saved_cursor),
            }
        )
        return

    album_table = Table(title="Albüm İndeksi")
    album_table.add_column("Metrik", style="cyan")
    album_table.add_column("Değer", style="bold green", justify="right")
    album_table.add_row("Toplam Albüm", str(stats["total_albums"]))
    album_table.add_row("Kişisel Albüm (Toplam)", str(stats["owned_albums"]))
    album_table.add_row("Aktif Tematik Albüm (Hedef)", str(stats["eligible_owned_albums"]))
    album_table.add_row("Dondurulmuş / Salt-Okunur Albüm", str(stats["frozen_owned_albums"]))
    album_table.add_row("Paylaşılan Albüm (Salt-Okunur)", str(stats["shared_albums"]))
    album_table.add_row("Profili Zenginleştirilen Albüm", str(stats["enriched_albums_count"]))
    album_table.add_row("Albümlerdeki Benzersiz Öğe (dedup_key)", str(stats["albumed_dedup_keys"]))
    album_table.add_row("Önbellekteki Albüm Örneği", str(stats["album_samples_cached"]))

    photo_table = Table(title="Pipeline Durumu")
    photo_table.add_column("Durum", style="cyan")
    photo_table.add_column("Adet", style="bold magenta", justify="right")
    photo_table.add_row("Toplam Kayıtlı Fotoğraf", str(stats["total_photos"]))
    for st, cnt in sorted(stats["photos_by_status"].items()):
        photo_table.add_row(f"  • {st}", str(cnt))
    photo_table.add_row("Önbellekteki Thumbnail", str(stats["cached_thumbnails"]))
    photo_table.add_row("Bekleyen Burst Kopyası (Tekrar Analiz Yok)", str(stats["pending_burst_duplicates"]))
    photo_table.add_row("Analiz Kaydı (vision_analyses)", str(stats["analyzed_count"]))
    photo_table.add_row("Tespit Edilen Gürültü", str(stats["noise_count"]))
    if int(stats.get("people_clusters_count") or 0) > 0:
        photo_table.add_row("Kişi / Evcil Hayvan Kümesi", str(stats["people_clusters_count"]))
        photo_table.add_row("Kişi Etiketli Benzersiz Öğe", str(stats["people_linked_photos"]))
    photo_table.add_row(
        "Tarama İmleci (scan --resume)",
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

    if api_usage:
        api_tbl = Table(title="Son 24 Saatlik API Kullanımı")
        api_tbl.add_column("Faz / İşlem", style="cyan")
        api_tbl.add_column("Model", style="white")
        api_tbl.add_column("İstek", justify="right", style="bold green")
        api_tbl.add_column("Öğe", justify="right")
        api_tbl.add_column("Fallback", justify="right", style="yellow")
        for u in api_usage:
            api_tbl.add_row(
                f"{u['phase']}:{u['operation']}",
                str(u["model_name"]),
                str(u["requests"]),
                str(u["items"]),
                str(u["fallbacks"]),
            )
        console.print(api_tbl)


@app.command("setup")
def setup_cmd(
    api_key: str | None = typer.Option(None, "--api-key", help="Gemini API anahtarı (.env içine kaydedilir)."),
    language: str | None = typer.Option(None, "--language", help="Çıktı dili: tr veya en."),
    embedding_provider: str | None = typer.Option(
        None, "--embedding-provider", help="Embedding sağlayıcısı: gemini, ollama veya local_tfidf."
    ),
    skip_videos: bool | None = typer.Option(
        None, "--skip-videos/--no-skip-videos", help="Videoları atla (varsayılan: true)."
    ),
    non_interactive: bool = typer.Option(
        False, "--non-interactive", help="Soru sormadan verilen bayraklarla/varsayılanlarla yapılandır."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """İlk kurulum sihirbazı: .env API anahtarı, dil, video politikası ve embedding sağlayıcısını ayarlar."""
    try:
        run_setup(
            config_path=config_path,
            api_key=api_key,
            language=language,
            embedding_provider=embedding_provider,
            skip_videos=skip_videos,
            non_interactive=non_interactive,
        )
    except ValueError as exc:
        console.print(f"[bold red]Hata:[/bold red] {exc}")
        raise typer.Exit(code=1) from None


@app.command("compare-plans")
def compare_plans_cmd(
    plan_a: Path = typer.Argument(..., help="İlk plan.json dosyası."),
    plan_b: Path = typer.Argument(..., help="İkinci plan.json dosyası."),
) -> None:
    """İki farklı plan.json dosyasını albüm kapsamı, inceleme adedi ve benzerlik açısından karşılaştırır."""
    if not plan_a.exists() or not plan_b.exists():
        console.print("[bold red]Hata:[/bold red] Karşılaştırılacak plan dosyalarından biri bulunamadı.")
        raise typer.Exit(code=1)
    compare_plan_files(plan_a, plan_b)


@app.command("backfill-metadata")
def backfill_metadata_cmd(
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Dosya adından tarih (taken_at_ms) ve kaynak ipucunu (source_hint) çevrimdışı olarak DB'de tamamlar."""
    config = load_config(config_path)
    run_backfill_metadata(config)


@app.command("backfill-taxonomy")
def backfill_taxonomy_cmd(
    limit: int | None = typer.Option(
        None, "--limit", "-n", min=1, help="Taksonomisi güncellenecek maksimum kayıt sayısı."
    ),
    batch_size: int = typer.Option(40, "--batch-size", min=1, max=100, help="İstek başına kayıt sayısı."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Eski vision_analyses kayıtlarının primary_domain/social_context/activity_label alanlarını metin modeliyle doldurur (0 Vision kotası)."""
    config = load_config(config_path)
    env_target = Path.cwd() / ".env"
    try:
        run_backfill_taxonomy(config, limit=limit, batch_size=batch_size)
    except MissingApiKeyError as exc:
        _print_missing_api_key_panel(exc, env_target)
        raise typer.Exit(code=map_exception_to_exit_code(exc)) from None
    except DailyQuotaExhaustedError as exc:
        console.print(f"[bold red]Günlük kota doldu:[/bold red] {exc}")
        raise typer.Exit(code=map_exception_to_exit_code(exc)) from None


@app.command("cleanup")
def cleanup_cmd(
    execute_flag: bool = typer.Option(
        False, "--execute", help="Önizleme yerine dosyaları gerçekten diskten siler."
    ),
    include_thumbs: bool = typer.Option(
        False,
        "--include-thumbs",
        help="Organize edilmiş/atlanmış öğelerin yerel thumbnail dosyalarını da temizle (thumb_path sıfırlanır).",
    ),
    no_contact_sheets: bool = typer.Option(
        False,
        "--no-contact-sheets",
        help="Geçici contact_sheets/ görsellerini silme.",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Geçici contact-sheet görsellerini ve isteğe bağlı olarak tamamlanmış thumbnail önbelleğini temizler (varsayılan: dry-run)."""
    config = load_config(config_path)
    run_cleanup(
        config,
        delete_contact_sheets=not no_contact_sheets,
        delete_completed_thumbs=include_thumbs,
        execute=execute_flag,
    )


@app.command("doctor")
def doctor_cmd(
    eval_offline: bool = typer.Option(
        False,
        "--eval-offline",
        help="Çevrimdışı 4-profilli altın-set kümeleme kıyaslamasını (agglomerative/hdbscan/finch) çalıştır.",
    ),
    backup_db: Path | None = typer.Option(
        None,
        "--backup-db",
        help="SQLite veritabanını çevrimiçi VACUUM INTO ile belirtilen yola yedekler ve integrity_check doğrular.",
    ),
    as_json: bool = typer.Option(False, "--json", help="Çıktıyı saf UTF-8 JSON olarak stdout'a yazdır."),
    profile: str | None = typer.Option(None, "--profile", help="İzole profil adı (data/profiles/<ad>/)."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Yapılandırma, API anahtarı, Chrome profili, SQLite bütünlüğü ve bekleyen kuyrukların sağlığını kontrol eder."""
    import src.maintenance as maint_mod

    config = load_config(config_path, profile=profile)
    orig_console = maint_mod.console
    if as_json:
        maint_mod.console = Console(stderr=True, quiet=True)
    try:
        diag = run_doctor(config, config_path=config_path, eval_offline=eval_offline)
    finally:
        maint_mod.console = orig_console

    if backup_db is not None:
        db_file = config.resolve_path(config.paths.db_path)
        if not db_file.exists():
            if as_json:
                emit_json_stdout({"ok": False, "error": f"DB not found: {db_file}"})
            else:
                console.print(f"[bold red]Hata:[/bold red] Veritabanı bulunamadı: {db_file}")
            raise typer.Exit(code=EX_NOINPUT)
        diag["backup"] = backup_sqlite_database(db_file, backup_db)

    if as_json:
        emit_json_stdout(diag)


@app.command("estimate")
def estimate_cmd(
    skip_in_albums: bool | None = typer.Option(
        None, "--skip-in-albums/--no-skip-in-albums", help="Albümdeki öğeleri hesaba katma."
    ),
    skip_videos: bool | None = typer.Option(
        None, "--skip-videos/--no-skip-videos", help="Videoları hesaba katma."
    ),
    embedding_provider: str | None = typer.Option(
        None, "--embedding-provider", help="Tahmin için embedding sağlayıcısı: gemini, ollama veya local_tfidf."
    ),
    as_json: bool = typer.Option(False, "--json", help="Çıktıyı saf UTF-8 JSON olarak stdout'a yazdır."),
    profile: str | None = typer.Option(None, "--profile", help="İzole profil adı (data/profiles/<ad>/)."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """API isteği göndermeden analyze/plan/backfill-taxonomy için tahmini çağrı sayısını hesaplar."""
    import src.maintenance as maint_mod

    config = load_config(config_path, profile=profile)
    orig_console = maint_mod.console
    if as_json:
        maint_mod.console = Console(stderr=True, quiet=True)
    try:
        est = run_estimate(
            config,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
            embedding_provider=embedding_provider,
        )
    finally:
        maint_mod.console = orig_console
    if as_json:
        emit_json_stdout(est)


@app.command("export")
def export_cmd(
    fmt: str = typer.Option("geojson", "--format", "-f", help="Dışa aktarım biçimi: xmp, geojson veya bagit."),
    output: Path = typer.Option(..., "--output", "-o", help="Çıktı dosyası (geojson) veya klasörü (xmp/bagit)."),
    taxonomy: Path | None = typer.Option(None, "--taxonomy", help="İsteğe bağlı SKOS taxonomy.yaml dosyası."),
    as_json: bool = typer.Option(False, "--json", help="Çıktıyı saf UTF-8 JSON olarak stdout'a yazdır."),
    profile: str | None = typer.Option(None, "--profile", help="İzole profil adı."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Kütüphane metaverilerini açık standartlarda (ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt) dışa aktarır."""
    config = load_config(config_path, profile=profile)
    concepts = None
    if taxonomy is not None:
        try:
            concepts = load_taxonomy_yaml(taxonomy).concepts
        except (FileNotFoundError, TaxonomyValidationError) as exc:
            console.print(f"[bold red]Taksonomi hatası:[/bold red] {exc}")
            raise typer.Exit(code=EX_DATAERR) from None

    norm_fmt = fmt.strip().lower()
    with Database(config.resolve_path(config.paths.db_path)) as db:
        if norm_fmt == "xmp":
            res = export_xmp_sidecars(db, output, concepts=concepts, language=config.vision.language)
        elif norm_fmt == "geojson":
            res = export_geojson(db, output)
        elif norm_fmt == "bagit":
            res = export_bagit_archive(
                db,
                output,
                plan_path=config.resolve_path(config.paths.plan_path),
                taxonomy_path=taxonomy,
            )
        else:
            console.print(f"[bold red]Geçersiz format:[/bold red] '{fmt}'. xmp, geojson veya bagit kullanın.")
            raise typer.Exit(code=EX_DATAERR)

    if as_json:
        emit_json_stdout(res)
    else:
        console.print(f"[bold green]Dışa aktarım tamamlandı ({norm_fmt}):[/bold green] {res}")


@app.command("verify-archive")
def verify_archive_cmd(
    archive_dir: Path = typer.Argument(..., help="Doğrulanacak RFC 8493 BagIt arşiv dizini."),
    as_json: bool = typer.Option(False, "--json", help="Çıktıyı saf UTF-8 JSON olarak stdout'a yazdır."),
) -> None:
    """RFC 8493 BagIt arşivinin SHA-256 manifest bütünlüğünü doğrular (bit-rot kontrolü)."""
    res = verify_bagit_archive(archive_dir)
    if as_json:
        emit_json_stdout(res)
    elif res["valid"]:
        console.print(
            f"[bold green]Arşiv doğrulandı:[/bold green] {res['checked_files']} dosya SHA-256 ile eşleşti."
        )
    else:
        console.print(f"[bold red]Arşiv bütünlük hatası:[/bold red] {res['errors']}")
    if not res["valid"]:
        raise typer.Exit(code=EX_DATAERR)


@app.command("mcp")
def mcp_cmd(
    profile: str | None = typer.Option(None, "--profile", help="İzole profil adı."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Salt-okunur yerel stdio MCP (JSON-RPC 2.0) sunucusunu başlatır (tüm loglar stderr'e yönlendirilir)."""
    config = load_config(config_path, profile=profile)
    db_path = config.resolve_path(config.paths.db_path)
    if not db_path.exists():
        print(f"SQLite database not found: {db_path}", file=sys.stderr)
        raise typer.Exit(code=EX_NOINPUT)
    ReadOnlyMcpServer(db_path).serve_stdio()


@app.command("run")
def run_pipeline_cmd(
    backend: str = typer.Option("google", "--backend", help="google | local | takeout"),
    root: Path | None = typer.Option(None, "--root", exists=True, file_okay=False),
    provider: str | None = typer.Option(None, "--provider", help="Vision: gemini | ollama | openai_compat"),
    shield: bool | None = typer.Option(None, "--sensitive-shield/--no-sensitive-shield"),
    limit: int = typer.Option(200, "--limit", "-n", min=1, help="Tarama adımında kuyruğa alınacak fotoğraf sayısı."),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="Taramada kaldığı imleçten devam et."),
    skip_in_albums: bool | None = typer.Option(
        None, "--skip-in-albums/--no-skip-in-albums", help="Albümdeki öğeleri atla."
    ),
    skip_videos: bool | None = typer.Option(
        None, "--skip-videos/--no-skip-videos", help="Videoları atla (varsayılan: config.yaml -> true)."
    ),
    cluster_algorithm: str | None = typer.Option(
        None, "--cluster-algo", help="Kümeleme algoritması: agglomerative, hdbscan veya finch."
    ),
    embedding_provider: str | None = typer.Option(
        None, "--embedding-provider", help="Embedding sağlayıcısı: gemini, ollama veya local_tfidf."
    ),
    auto_cached_fallback: bool = typer.Option(
        True,
        "--auto-cached-fallback/--no-auto-cached-fallback",
        help="Embedding günlük kotası dolarsa otomatik olarak --only-cached-embeddings ile planı tamamla.",
    ),
    open_preview: bool = typer.Option(
        False, "--open", help="Tamamlandığında HTML önizlemeyi tarayıcıda aç."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Güvenli uçtan uca dry-run orkestratörü: scan -> analyze -> plan -> preview (execute çalıştırmaz)."""
    config = load_config(config_path)
    _set_vision(config, provider, shield)
    env_target = Path.cwd() / ".env"

    console.rule("[bold cyan]Adım 1/3 — Tarama (scan)[/bold cyan]")
    if backend != "google" or root is not None:
        _import(config, backend, root, limit, skip_videos)
    else:
        asyncio.run(
            run_scan(
                config,
                limit=limit,
                skip_in_albums=skip_in_albums,
                skip_videos=skip_videos,
                resume=resume,
            )
        )

    console.rule("[bold cyan]Adım 2/3 — Görsel Analiz (analyze)[/bold cyan]")
    try:
        run_analyze(
            config,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
        )
    except MissingApiKeyError as exc:
        _print_missing_api_key_panel(exc, env_target)
        raise typer.Exit(code=1) from None

    console.rule("[bold cyan]Adım 3/3 — Planlama ve Önizleme (plan + preview)[/bold cyan]")
    try:
        run_plan(
            config,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
            embedding_provider=embedding_provider,
            cluster_algorithm=cluster_algorithm,
        )
    except DailyQuotaExhaustedError as exc:
        if not auto_cached_fallback:
            console.print(f"[bold red]Günlük embedding kotası doldu:[/bold red] {exc}")
            raise typer.Exit(code=1) from None
        console.print(
            "[yellow]Embedding günlük kotası doldu — önbellekteki vektörlerle yedek plan oluşturuluyor...[/yellow]"
        )
        run_plan(
            config,
            skip_in_albums=skip_in_albums,
            skip_videos=skip_videos,
            embedding_provider=embedding_provider,
            cluster_algorithm=cluster_algorithm or "hdbscan",
            only_cached_embeddings=True,
        )
    except MissingApiKeyError as exc:
        _print_missing_api_key_panel(exc, env_target)
        raise typer.Exit(code=1) from None

    preview_path = config.resolve_path(config.paths.plan_preview_path)
    console.print(
        f"[bold green]Dry-Run akışı tamamlandı.[/bold green] Önizleme: {preview_path}\n"
        "[dim]Onaylıyorsanız uygulamak için `python main.py execute --execute` çalıştırın.[/dim]"
    )
    if open_preview and preview_path.exists():
        webbrowser.open(preview_path.resolve().as_uri())


if __name__ == "__main__":
    app()
