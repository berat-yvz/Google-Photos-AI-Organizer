import json
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src import vector_index as vi
from src.backends import ingest
from src.config import AppConfig
from src.database import Database
from src.fusion_plan import load_bundle
from tools import model_assets


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = AppConfig()
    folder = vi.model_dir(cfg)
    folder.mkdir(parents=True)
    for f in vi.MODEL_FILES:
        (folder / f).write_bytes(b"test")
    source = tmp_path / "source"
    source.mkdir()
    calls = []

    def encoder(paths):
        calls.append(len(paths))
        mat = np.ones((len(paths), 4))
        return mat, mat, np.ones((len(paths), len(vi.SCENES)))

    monkeypatch.setattr(
        ingest, "auto_update", lambda cfg, touched: vi.update(cfg, touched, factory=lambda _: encoder)
    )
    return cfg, source, calls


def scan(setup):
    cfg, source, _ = setup
    return ingest.import_library(cfg, "local", source, None, False)


def test_new_changed_cached_and_model_invalidation(setup):
    cfg, source, calls = setup
    Image.new("RGB", (24, 24)).save(source / "one.jpg")
    assert scan(setup)["index_encoded"] == 1
    snapshot = Path("data/fusion-inputs.npz")
    original = snapshot.stat().st_mtime_ns
    assert scan(setup)["index_cached"] == 1 and snapshot.stat().st_mtime_ns == original
    Image.new("RGB", (32, 32)).save(source / "two.jpg")
    assert scan(setup)["index_encoded"] == 1
    Image.new("RGB", (72, 72)).save(source / "one.jpg")
    assert scan(setup)["index_encoded"] == 1
    (vi.model_dir(cfg) / "dino.onnx").write_bytes(b"upgrade")
    assert scan(setup)["index_encoded"] == 2
    assert calls == [1, 1, 1, 2]
    meta, banks = load_bundle(snapshot)
    assert len(meta["queries"]) == 2 and len(banks[0]) == 2


def test_video_frames_incremental_and_incomplete(setup, monkeypatch):
    cfg, source, calls = setup
    (source / "test.mp4").touch()
    monkeypatch.setattr(ingest, "extract_video_keyframes_ffmpeg", lambda p: [Image.new("RGB", (12, 12))] * 4)
    assert scan(setup)["index_encoded"] == 4
    dest = Path("data/fusion-inputs.npz")
    meta, _ = load_bundle(dest)
    key = next(iter(meta["queries"]))
    assert len(meta["queries"][key]) == 4
    vi.frame_paths(Path("data"), key)[0].unlink()
    assert (
        vi.update(
            cfg, factory=lambda _: lambda p: (np.ones((1, 4)), np.ones((1, 4)), np.ones((1, len(vi.SCENES))))
        )["deferred"]
        == 1
    )
    assert not load_bundle(dest)[0]["queries"]
    assert scan(setup)["index_encoded"] == 4
    assert calls == [4, 4]


def test_restart_after_partial_failure(setup, monkeypatch):
    cfg, source, _ = setup
    for i in range(13):
        Image.new("RGB", (12, 12)).save(source / f"p{i}.jpg")

    def crash(paths):
        if len(paths) < 12:
            raise RuntimeError
        x = np.ones((12, 4))
        return x, x, np.ones((12, len(vi.SCENES)))

    monkeypatch.setattr(ingest, "auto_update", lambda c, t: vi.update(c, t, factory=lambda _: crash))
    with pytest.raises(RuntimeError):
        scan(setup)
    assert not Path("data/fusion-inputs.npz").exists()
    with closing(sqlite3.connect("data/fusion-cache.db")) as db:
        assert db.execute("select count(*) from vectors").fetchone()[0] == 12
    assert (
        vi.update(
            cfg, factory=lambda _: lambda p: (np.ones((1, 4)), np.ones((1, 4)), np.ones((1, len(vi.SCENES))))
        )["encoded"]
        == 1
    )


def test_excluded_and_archived_removed(setup):
    cfg, source, _ = setup
    for i in range(2):
        Image.new("RGB", (24, 24)).save(source / f"{i}.jpg")
    scan(setup)
    path = Path("data/fusion-inputs.npz")
    keys = list(load_bundle(path)[0]["queries"])
    Path("data/fusion-excluded.json").write_text(json.dumps(keys[:1]), encoding="utf-8")
    with Database(cfg.paths.db_path) as db:
        db.conn.execute("update photos set is_archived=1 where media_key=?", (keys[1],))
        db.conn.commit()
    assert vi.update(cfg)["queries"] == 0
    assert not load_bundle(path)[0]["queries"]


def test_bad_model_rejected(tmp_path):
    name = next(iter(model_assets.ARTIFACTS))
    (tmp_path / name).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        model_assets.stage_models(tmp_path, tmp_path / "output")
    assert not (tmp_path / "output" / name).exists()
