"""Offline tests for multilingual (tr/en) support and public GitHub packaging files."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import yaml
from PIL import Image

from src.cluster_planner import get_noise_album_title, run_plan
from src.config import AppConfig
from src.database import Database
from src.models import (
    ClusterNameProposal,
    ClusterNamingResponse,
    ContactSheetResponse,
    GridCellAnalysis,
    RpcBulkMediaInfo,
    RpcLibraryItem,
)
from src.vision_analyzer import run_analyze


def _make_test_config(tmp_path: Path) -> AppConfig:
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "album_samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "contact_sheets")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    cfg.ensure_directories()
    return cfg


def test_english_language_mode_noise_routing_and_system_instructions(tmp_path: Path) -> None:
    cfg = _make_test_config(tmp_path)
    cfg.vision.language = "en"
    cfg.vision.enrich_existing_albums = False
    cfg.vision.enable_blur_prefilter = False
    cfg.clustering.min_album_size = 2
    cfg.clustering.enable_abtt_csls = False
    cfg.clustering.merge_min_similarity = 0.80

    assert get_noise_album_title("screenshot", "en") == "Screenshots"
    assert get_noise_album_title("receipt_doc", "en") == "Documents and Receipts"
    assert get_noise_album_title("screenshot", "tr") == "Ekran Görüntüleri"

    t_scr = Path(cfg.paths.thumbnails_dir) / "scr.jpg"
    t_mem1 = Path(cfg.paths.thumbnails_dir) / "m1.jpg"
    t_mem2 = Path(cfg.paths.thumbnails_dir) / "m2.jpg"
    for p in (t_scr, t_mem1, t_mem2):
        Image.new("RGB", (64, 64), (40, 110, 170)).save(p, format="JPEG")

    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="MK_SCR", dedup_key="D0", thumbnail_url="https://lh3/0"),
                RpcLibraryItem(media_key="MK_1", dedup_key="D1", thumbnail_url="https://lh3/1"),
                RpcLibraryItem(media_key="MK_2", dedup_key="D2", thumbnail_url="https://lh3/2"),
            ]
        )
        db.update_photo_metadata_batch(
            [
                RpcBulkMediaInfo(media_key="MK_SCR", file_name="Screenshot_20261206.png"),
                RpcBulkMediaInfo(media_key="MK_1", file_name="IMG_1001.jpg"),
                RpcBulkMediaInfo(media_key="MK_2", file_name="IMG_1002.jpg"),
            ]
        )
        db.update_photo_thumb_and_hash("MK_SCR", str(t_scr), "0000111122223333")
        db.update_photo_thumb_and_hash("MK_1", str(t_mem1), "aaaa111122223333")
        db.update_photo_thumb_and_hash("MK_2", str(t_mem2), "bbbb111122223333")

    seen_vision_sys: list[str] = []

    class FakeVisionModels:
        def generate_content(self, *, model, contents, config):
            seen_vision_sys.append(str(config.system_instruction or ""))
            resp = ContactSheetResponse(
                grid_evaluations=[
                    GridCellAnalysis(
                        cell="A1",
                        visual_summary="Mountain trail hike with pine forest",
                        theme="Nature Hiking",
                        tags=["hiking", "forest"],
                        suggested_album="Nature Hikes and Camping",
                        confidence=0.93,
                    ),
                    GridCellAnalysis(
                        cell="A2",
                        visual_summary="Friends hiking on forest ridge",
                        theme="Nature Hiking",
                        tags=["hiking", "trail"],
                        suggested_album="Nature Hikes and Camping",
                        confidence=0.91,
                    ),
                ]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    stats = run_analyze(cfg, genai_client=SimpleNamespace(models=FakeVisionModels()))
    assert stats["prefiltered_screenshots"] == 1
    assert seen_vision_sys and "English umbrella album" in seen_vision_sys[0]

    seen_naming_sys: list[str] = []

    class FakePlannerModels:
        def embed_content(self, *, model, contents, config):
            return SimpleNamespace(
                embeddings=[SimpleNamespace(values=[1.0, 0.0, 0.0, 0.0]) for _ in contents]
            )

        def generate_content(self, *, model, contents, config):
            seen_naming_sys.append(str(config.system_instruction or ""))
            resp = ClusterNamingResponse(
                proposals=[ClusterNameProposal(cluster_id="U1", album_title="Nature Hikes and Camping")]
            )
            return SimpleNamespace(parsed=resp, text=resp.model_dump_json())

    doc = run_plan(cfg, genai_client=SimpleNamespace(models=FakePlannerModels()))
    by_key = {a.media_key: a for a in doc.actions}
    assert by_key["MK_SCR"].action_type == "noise_album"
    assert by_key["MK_SCR"].target_album_title == "Screenshots"
    assert by_key["MK_1"].action_type == "create_and_add"
    assert by_key["MK_1"].target_album_title == "Nature Hikes and Camping"
    assert seen_naming_sys and "English umbrella album" in seen_naming_sys[0]


def test_public_github_packaging_files_exist_and_are_valid() -> None:
    root = Path(__file__).resolve().parent.parent

    license_txt = (root / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_txt

    pyproject_txt = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'asyncio_default_fixture_loop_scope = "function"' in pyproject_txt

    ci_data = yaml.safe_load((root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert "jobs" in ci_data and "pytest" in ci_data["jobs"]
    assert "pytest -v" in str(ci_data["jobs"]["pytest"]["steps"])


def test_readme_references_test_count_and_no_stale_local_uris() -> None:
    root = Path(__file__).resolve().parent.parent
    readme_txt = (root / "README.md").read_text(encoding="utf-8")
    assert "file:///" not in readme_txt
    assert "293 birim ve entegrasyon testi" in readme_txt
    assert "MIT Lisansı" in readme_txt
    assert "actions/workflows/ci.yml/badge.svg" in readme_txt
    assert "[English](README.en.md)" in readme_txt

    readme_en_txt = (root / "README.en.md").read_text(encoding="utf-8")
    assert "file:///" not in readme_en_txt
    assert "293 unit and integration tests" in readme_en_txt
    assert "[MIT License](LICENSE)" in readme_en_txt
    assert "actions/workflows/ci.yml/badge.svg" in readme_en_txt
    assert "[Türkçe](README.md)" in readme_en_txt


def test_candidate_version_and_clean_windows_job():
    import pytest
    import yaml

    from src import __version__
    from tools.windows_candidate import version_info

    display, resource = version_info(52)
    assert display == f"{__version__}.52"
    assert "filevers=(1, 2, 0, 52)" in resource
    with pytest.raises(ValueError):
        version_info(65536)
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/desktop.yml"
    jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
    assert jobs["clean-windows"]["needs"] == "desktop"
    verify = jobs["clean-windows"]["steps"][-1]["run"]
    assert "-Recurse -File -Filter" in verify and "$packages.Count -ne 1" in verify
    assert "$zip.FullName + '.sha256'" in verify
    assert "tools.windows_candidate" in str(jobs["desktop"]["steps"])


def test_rc3_platforms_and_signing_permissions():
    import pytest
    import yaml

    from tools.windows_candidate import target_name

    assert target_name("darwin", "arm64") == "macOS-arm64"
    assert target_name("linux", "x86_64") == "Ubuntu-x64"
    assert target_name("win32", "AMD64") == "Windows-x64-TEST"
    with pytest.raises(KeyError):
        target_name("darwin", "x86_64")
    flow = Path(__file__).resolve().parents[1] / ".github/workflows/desktop.yml"
    jobs = yaml.safe_load(flow.read_text(encoding="utf-8"))["jobs"]
    build = jobs["desktop"]
    assert "permissions" not in build
    for term in ("onnxruntime", "tokenizers", "imageio-ffmpeg", "tools.windows_candidate"):
        step, = [s for s in build["steps"] if term in s.get("run", "")]
        assert "if" not in step
    assert set(jobs["provenance"]["needs"]) == {"clean-windows", "clean-unix"}
    assert "index_cached" in jobs["clean-unix"]["steps"][-1]["run"]
    assert jobs["provenance"]["permissions"]["attestations"] == "write"
    assert not any("run" in step for step in jobs["provenance"]["steps"])


def test_publisher_requires_explicit_identity(monkeypatch):
    import pytest

    from tools import publisher

    for system, var in (("darwin", "MAC_IDENTITY"), ("win32", "WIN_THUMBPRINT"), ("linux", "GPG_FINGERPRINT")):
        monkeypatch.delenv("ORGANIZER_" + var, raising=False)
        with pytest.raises(ValueError):
            publisher.identity(system)
    monkeypatch.setenv("ORGANIZER_MAC_IDENTITY", "Developer ID Application: Test (ABCDEFGHIJ)")
    monkeypatch.delenv("ORGANIZER_NOTARY_PROFILE", raising=False)
    with pytest.raises(ValueError, match="NOTARY"):
        publisher.identity("darwin")


def test_publisher_verification_gates(tmp_path, monkeypatch):
    import pytest

    from tools import publisher

    calls = []

    def run(*args):
        calls.append(args)
        return '{"status": "Invalid"}'

    monkeypatch.setattr(publisher, "run", run)
    publisher.sign_windows(tmp_path / "Organizer.exe", "A" * 40)
    assert "/tr" in calls[0] and "/td" in calls[0]
    assert calls[1][:3] == ("signtool", "verify", "/pa")
    monkeypatch.setenv("ORGANIZER_NOTARY_PROFILE", "profile")
    (tmp_path / "Organizer").write_bytes(bytes.fromhex("cffaedfe"))
    with pytest.raises(RuntimeError, match="notarization"):
        publisher.sign_mac(tmp_path, "Test")
    assert any(c[0] == "codesign" and "--timestamp" in c for c in calls)
    with pytest.raises(RuntimeError, match="key"):
        publisher.sign_linux(tmp_path / "app.tar.gz", "A" * 40)
    monkeypatch.setattr(publisher, "run", lambda *args: "[GNUPG:] VALIDSIG " + "A" * 40)
    assert publisher.sign_linux(tmp_path / "app.tar.gz", "A" * 40).suffix == ".asc"
