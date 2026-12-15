"""Offline tests for WP-4.5: pure stdout --json, <sysexits.h> exit codes, --profile isolation & export/verify CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

import main as cli_main
from src.config import AppConfig, apply_profile_isolation
from src.database import Database
from src.exit_codes import (
    EX_CONFIG_APIKEY,
    EX_NOINPUT,
    EX_NOPERM_SAFETY,
    EX_TEMPFAIL_QUOTA,
    map_exception_to_exit_code,
)
from src.safety import SafetyViolationError
from src.vision_analyzer import DailyQuotaExhaustedError, MissingApiKeyError


def test_sysexits_mapping_and_profile_isolation() -> None:
    assert map_exception_to_exit_code(MissingApiKeyError("missing")) == EX_CONFIG_APIKEY == 78
    assert map_exception_to_exit_code(SafetyViolationError("blocked")) == EX_NOPERM_SAFETY == 77
    assert map_exception_to_exit_code(DailyQuotaExhaustedError("rpd")) == EX_TEMPFAIL_QUOTA == 75
    assert map_exception_to_exit_code(FileNotFoundError("no file")) == EX_NOINPUT == 66

    base = AppConfig()
    iso = apply_profile_isolation(base, "work_account")
    assert iso.paths.db_path == "data/profiles/work_account/organizer.db"
    assert iso.browser.profile_dir == "data/profiles/work_account/.browser_profile"
    assert iso.paths.plan_path == "data/profiles/work_account/plan.json"
    # Base config remains untouched
    assert base.paths.db_path == "data/organizer.db"

    # Path traversal profile names rejected!
    with pytest.raises(ValueError):
        apply_profile_isolation(base, "../escape")


def test_cli_json_piping_profile_isolation_and_export_verify_commands(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        yaml.safe_dump(
            {
                "paths": {
                    "db_path": str(tmp_path / "default_data" / "organizer.db"),
                    "thumbnails_dir": str(tmp_path / "default_data" / "thumbs"),
                    "album_samples_dir": str(tmp_path / "default_data" / "samples"),
                    "contact_sheets_dir": str(tmp_path / "default_data" / "sheets"),
                    "plan_path": str(tmp_path / "default_data" / "plan.json"),
                    "plan_preview_path": str(tmp_path / "default_data" / "plan.html"),
                    "logs_dir": str(tmp_path / "default_data" / "logs"),
                },
                "browser": {"profile_dir": str(tmp_path / "default_data" / "profile")},
            }
        ),
        encoding="utf-8",
    )

    runner = CliRunner()

    # 1. status --json --profile test_b creates isolated DB and NEVER touches default_data!
    res_status = runner.invoke(
        cli_main.app,
        ["status", "--json", "--profile", "test_b", "--config", str(cfg_file)],
    )
    assert res_status.exit_code == 0, res_status.output
    assert "\x1b[" not in res_status.output
    parsed_status = json.loads(res_status.output)
    assert parsed_status["profile"] == "test_b"
    assert parsed_status["stats"]["total_photos"] == 0
    assert (tmp_path / "data" / "profiles" / "test_b" / "organizer.db").exists()
    assert not (tmp_path / "default_data" / "organizer.db").exists()

    # 2. doctor --json --backup-db
    bak_path = tmp_path / "backup_test_b.db"
    res_doc = runner.invoke(
        cli_main.app,
        [
            "doctor",
            "--json",
            "--profile",
            "test_b",
            "--backup-db",
            str(bak_path),
            "--config",
            str(cfg_file),
        ],
    )
    assert res_doc.exit_code == 0, res_doc.output
    assert "\x1b[" not in res_doc.output
    parsed_doc = json.loads(res_doc.output)
    assert parsed_doc["sqlite_integrity"] == "ok"
    assert parsed_doc["backup"]["integrity"] == "ok"
    assert bak_path.exists()

    # 3. estimate --json
    res_est = runner.invoke(
        cli_main.app,
        ["estimate", "--json", "--profile", "test_b", "--config", str(cfg_file)],
    )
    assert res_est.exit_code == 0, res_est.output
    assert "\x1b[" not in res_est.output
    parsed_est = json.loads(res_est.output)
    assert "vision_api_calls" in parsed_est

    # 4. export --format bagit + verify-archive --json
    bag_dir = tmp_path / "bag_out"
    res_exp = runner.invoke(
        cli_main.app,
        [
            "export",
            "--format",
            "bagit",
            "--output",
            str(bag_dir),
            "--json",
            "--profile",
            "test_b",
            "--config",
            str(cfg_file),
        ],
    )
    assert res_exp.exit_code == 0, res_exp.output
    assert json.loads(res_exp.output)["format"] == "bagit"

    res_ver = runner.invoke(cli_main.app, ["verify-archive", str(bag_dir), "--json"])
    assert res_ver.exit_code == 0, res_ver.output
    assert json.loads(res_ver.output)["valid"] is True

    # 5. Missing plan.json on execute returns EX_NOINPUT (66)
    with Database(tmp_path / "data" / "profiles" / "test_b" / "organizer.db"):
        pass
    res_exec = runner.invoke(
        cli_main.app,
        ["execute", "--plan", str(tmp_path / "nonexistent_plan.json"), "--config", str(cfg_file)],
    )
    assert res_exec.exit_code == EX_NOINPUT
