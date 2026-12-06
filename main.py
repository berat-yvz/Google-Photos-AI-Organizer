"""Central CLI entrypoint for Google Photos AI Thematic Album Organizer."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.auth_and_scraper import run_init_login, run_scan
from src.config import load_config
from src.database import Database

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
        )
    )


@app.command("analyze")
def analyze(
    batch_size: int = typer.Option(9, "--batch-size", help="Contact-sheet başına görsel sayısı."),
    mode: Optional[str] = typer.Option(None, "--mode", help="Analiz modu: contact_sheet veya multi_image."),
    skip_in_albums: Optional[bool] = typer.Option(
        None,
        "--skip-in-albums/--no-skip-in-albums",
        help="Albümde olan fotoğrafları analiz dışı bırak (varsayılan: config.yaml -> true).",
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 2 (Sıradaki Adım): Gemini Vision ile toplu görsel analizi."""
    _ = load_config(config_path)
    _ = (batch_size, mode, skip_in_albums)
    console.print(
        "[yellow]Faz 2 (`vision_analyzer.py`) sıradaki geliştirme adımında uygulanacaktır.[/yellow]"
    )


@app.command("plan")
def plan(
    min_album_size: Optional[int] = typer.Option(
        None, "--min-album-size", help="Yeni çatı albümler için minimum fotoğraf sayısı."
    ),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 3 (Planlandı): Vektör kümeleme, çatı albüm konsolidasyonu ve Dry-Run plan.json üretimi."""
    _ = load_config(config_path)
    _ = min_album_size
    console.print(
        "[yellow]Faz 3 (`cluster_planner.py`) sonraki adımda uygulanacaktır.[/yellow]"
    )


@app.command("execute")
def execute(
    plan_file: Optional[Path] = typer.Option(None, "--plan", help="Onaylanmış plan.json yolu."),
    execute_flag: bool = typer.Option(False, "--execute", help="Tarayıcıda RPC yazma işlemlerini uygula."),
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """Faz 4 (Planlandı): Onaylanmış plan.json dosyasını batchexecute RPC ile uygular."""
    _ = load_config(config_path)
    _ = (plan_file, execute_flag)
    console.print(
        "[yellow]Faz 4 (`executor.py`) sonraki adımda uygulanacaktır.[/yellow]"
    )


@app.command("status")
def status(
    config_path: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Yapılandırma dosyası."),
) -> None:
    """SQLite veritabanındaki mevcut albüm ve fotoğraf boru hattı durumunu gösterir."""
    config = load_config(config_path)
    config.ensure_directories()
    with Database(config.resolve_path(config.paths.db_path)) as db:
        stats = db.get_pipeline_stats()

    album_table = Table(title="Albüm İndeksi Durumu")
    album_table.add_column("Metrik", style="cyan")
    album_table.add_column("Değer", style="bold green", justify="right")
    album_table.add_row("Toplam Albüm", str(stats["total_albums"]))
    album_table.add_row("Sahip Olunan Albüm (Yazılabilir)", str(stats["owned_albums"]))
    album_table.add_row("Paylaşılan Albüm (v1 Salt-Okunur)", str(stats["shared_albums"]))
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

    console.print(album_table)
    console.print(photo_table)


if __name__ == "__main__":
    app()
