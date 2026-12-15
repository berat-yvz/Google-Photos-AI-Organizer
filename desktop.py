"""Desktop launcher and frozen worker entry point."""

from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path


def launch() -> None:
    from main import app

    if len(sys.argv) > 1:
        app()
        return
    from src.atomic_io import atomic_write_text
    from src.config import AppConfig
    from src.preview_report import serve_plan_preview

    home = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GooglePhotosAIOrganizer"
    home.mkdir(parents=True, exist_ok=True)
    os.chdir(home)
    config_path = Path("config.yaml")
    if not config_path.exists():
        import yaml

        atomic_write_text(
            config_path, yaml.safe_dump(AppConfig().model_dump(mode="json"), allow_unicode=True)
        )
    from src.config import load_config

    serve_plan_preview(load_config(config_path), port=0, config_path=config_path)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    launch()
