from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

import desktop
from main import app
from src.backends import ingest
from src.clustering import build_sparse_knn_graph, coarse_micro_cluster_rows
from src.config import AppConfig
from src.database import Database
from src.executor import run_execute
from src.job_runner import BackgroundJobManager
from src.local_vlm import LocalVlmVisionService
from src.models import GridCellAnalysis, PlanActionItem, PlanDocument
from src.safety import SafetyViolationError


def cli(*args: str) -> str:
    result = CliRunner().invoke(app, list(args), catch_exceptions=False)
    assert result.exit_code == 0, result.output
    return result.stdout


def test_import_quarantine_local_analysis_and_rule(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "archive"
    root.mkdir()
    for name in ("passport", "forest"):
        Image.effect_noise((320, 240), 80).save(root / (name + ".jpg"))
    args = ("scan", "--backend", "local", "--root", str(root))
    assert json.loads(cli(*args))["imported"] == 2
    assert json.loads(cli(*args))["skipped"] == 2
    calls = []

    def fake(self, sheet, hints, catalog):
        calls.append(hints)
        return {
            "A1": GridCellAnalysis(
                cell="A1",
                visual_summary="trees along a mountain trail",
                theme="Forest",
                suggested_album="Forest trails",
                confidence=0.99,
            )
        }

    monkeypatch.setattr(LocalVlmVisionService, "analyze_contact_sheet", fake)
    cli("analyze", "--provider", "ollama", "--mode", "multi_image")
    assert len(calls) == 1
    with Database(AppConfig().resolve_path(AppConfig().paths.db_path)) as db:
        assert (
            db.conn.execute("SELECT status FROM photos WHERE file_name='passport.jpg'").fetchone()[0]
            == "sensitive_excluded"
        )
        from src.models import RpcLibraryItem

        key = db.conn.execute("SELECT media_key FROM photos WHERE file_name='passport.jpg'").fetchone()[0]
        db.upsert_photos_batch([RpcLibraryItem(media_key=key, dedup_key=key, thumbnail_url="")])
        assert (
            db.conn.execute("SELECT status FROM photos WHERE media_key=?", (key,)).fetchone()[0]
            == "sensitive_excluded"
        )
        sample = str(root / "passport.jpg")
        with db.conn:
            db.conn.execute(
                "INSERT INTO album_photos(album_media_key,dedup_key,is_sample,sample_thumb_path) VALUES(?,?,1,?)",
                ("album", key, sample),
            )
        assert db.get_album_sample_paths("album") == []
    Path("rule.json").write_text(
        json.dumps(
            {"album_title": "Forest trails", "predicate": {"field": "theme", "op": "eq", "value": "Forest"}}
        ),
        encoding="utf-8",
    )
    result = json.loads(cli("smart-albums", "rule.json", "-o", "result.json"))
    assert json.loads(Path("result.json").read_text(encoding="utf-8")) == result
    assert result["count"] == 1 and result["media_keys"][0].startswith("local:")


def test_takeout_video_grid(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "archive"
    root.mkdir()
    (root / "walk.mp4").touch()
    (root / "walk.mp4.json").write_text('{"photoTakenTime":{"timestamp":"1600000000"}}', encoding="utf-8")
    monkeypatch.setattr(
        ingest, "extract_video_keyframes_ffmpeg", lambda path: [Image.new("RGB", (20, 20))] * 4
    )
    assert json.loads(cli("import-takeout", str(root), "--skip-videos"))["imported"] == 0
    assert json.loads(cli("import-takeout", str(root), "--no-skip-videos"))["imported"] == 1
    with Database(AppConfig().resolve_path(AppConfig().paths.db_path)) as db:
        row = db.conn.execute("SELECT * FROM photos").fetchone()
        assert row["taken_at_ms"] == 1600000000000 and row["is_video"]
        with Image.open(row["thumb_path"]) as grid:
            assert grid.width >= 768


@pytest.mark.asyncio
async def test_local_plan_cannot_execute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    doc = PlanDocument(
        plan_run_id="run",
        generated_at="now",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="takeout:42",
                dedup_key="k",
                action_type="create_and_add",
                target_album_title="Hiking",
            )
        ],
    )
    path = tmp_path / "plan.json"
    path.write_text(doc.model_dump_json(), encoding="utf-8")
    with pytest.raises(SafetyViolationError, match="Local imports"):
        await run_execute(AppConfig(), plan_path=path, execute=True)


def test_coherent_bucket_size_limit_and_zero_vectors():
    for size in (1, 7, 32, 33):
        same = np.tile([2., 0.], (size, 1)).astype(np.float32)
        sets, centers = coarse_micro_cluster_rows(same, [{}] * size)
        assert sets == [list(range(i, min(i + 32, size))) for i in range(0, size, 32)]
        np.testing.assert_allclose(centers, [[1., 0.]] * len(sets))
    assert coarse_micro_cluster_rows(np.zeros((2, 8)), [{}, {}])[0] == [[0], [1]]


def test_best_anchor_and_sparse_chunk_equivalence():
    angles = np.deg2rad([0, 40, 24])
    mat = np.column_stack([np.cos(angles), np.sin(angles)]).astype(np.float32)
    groups, _ = coarse_micro_cluster_rows(mat, [{}, {}, {}])
    assert groups == [[0], [1, 2]]
    np.testing.assert_allclose(
        build_sparse_knn_graph(mat, chunk_size=1).toarray(), build_sparse_knn_graph(mat).toarray(), atol=1e-6
    )


def test_desktop_fresh_profile_and_worker(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["Organizer"])
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    calls = []
    monkeypatch.setattr("src.preview_report.serve_plan_preview", lambda cfg, **kw: calls.append(kw))
    desktop.launch()
    assert calls[0]["port"] == 0
    assert Path("config.yaml").exists()
    manager = BackgroundJobManager(workdir=tmp_path)
    assert manager._build_cmd(["status"]) == [sys.executable, "status"]


def test_album_wall_offline_bundle():
    from src.preview_report import _load_template_bundle

    html, css, js = _load_template_bundle()
    assert "folio-switch" in html and ".cover-wall" in css
    assert "renderCovers(container, visibleGroups)" in js
    assert "coverMode = false" in js and "Album proofs" in js and "Albüm seçkisi" in js


def test_local_run_through_portable_plan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "source"
    root.mkdir()
    for i in range(8):
        Image.effect_noise((320, 240), 80).save(root / f"woods{i}.jpg")

    def fake(self, sheet, hints, catalog):
        return {
            k: GridCellAnalysis(
                cell=k,
                visual_summary="forest trees along a mountain trail",
                theme="Forest",
                suggested_album="Forest trails",
                confidence=0.99,
            )
            for k, _ in hints
        }

    monkeypatch.setattr(LocalVlmVisionService, "analyze_contact_sheet", fake)
    monkeypatch.setattr(
        "src.cluster_planner.GeminiPlannerService", lambda *args, **kwargs: pytest.fail("cloud")
    )
    cli("run", "--backend", "local", "--root", str(root), "--provider", "ollama")
    config = AppConfig()
    plan = PlanDocument.model_validate_json(Path(config.paths.plan_path).read_text(encoding="utf-8"))
    assert len(plan.actions) == 8
    cli("plan", "--provider", "ollama")
    assert "data:image/jpeg;base64," in Path(config.paths.plan_preview_path).read_text(encoding="utf-8")


def test_scale_100k_separated_themes():
    from sklearn.metrics import adjusted_rand_score

    from src.clustering import cluster_large_scale_vectors

    rng = np.random.default_rng(7)
    truth = np.arange(100_000) % 128
    centers = rng.standard_normal((128, 32), dtype=np.float32)
    vectors = centers[truth] + 0.025 * rng.standard_normal((truth.size, 32), dtype=np.float32)
    labels = cluster_large_scale_vectors(vectors, [{}] * len(truth), sparse_threshold=1000)
    score = adjusted_rand_score(truth, labels)
    print(f"n={len(truth)}, groups={len(np.unique(labels))}, ARI={score:.6f}")
    assert score > 0.99


def test_sparse_bridge_does_not_merge_incompatible_themes():
    from src.clustering import cluster_large_scale_vectors

    # Consecutive nodes meet the cutoff, the two endpoints are orthogonal.
    angles = np.deg2rad([0, 40, 90])
    mat = np.column_stack([np.cos(angles), np.sin(angles)]).astype(np.float32)
    labels = cluster_large_scale_vectors(mat, [{}, {}, {}], sparse_threshold=1, distance_threshold=0.40)
    assert labels[0] == labels[1] != labels[2]


def test_streamed_report_failure_preserves_old_file(tmp_path):
    from src.atomic_io import atomic_write_chunks

    out = tmp_path / "preview.html"
    out.write_bytes(b"original")

    def broken():
        yield b"partial"
        raise OSError("interrupted")

    with pytest.raises(OSError, match="interrupted"):
        atomic_write_chunks(out, broken())
    assert out.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [out]


def test_video_without_cached_frame_offline(tmp_path, monkeypatch):
    from src.models import RpcLibraryItem
    from src.preview_report import generate_plan_preview_html

    monkeypatch.chdir(tmp_path)
    path = tmp_path / "proof.html"
    doc = PlanDocument(
        plan_run_id="sample",
        generated_at="now",
        total_photos=1,
        actions=[
            PlanActionItem(
                media_key="vid",
                dedup_key="v",
                action_type="unassigned_review",
                reason="</script>__ITEMS_JSON__",
            )
        ],
    )
    with Database(tmp_path / "sample.db") as db:
        db.upsert_photos_batch(
            [RpcLibraryItem(media_key="vid", dedup_key="v", thumbnail_url="", video_duration=1500)]
        )
        generate_plan_preview_html(doc, db, path)
    text = path.read_text(encoding="utf-8")
    item = json.loads(text.split("const ITEMS = ", 1)[1].split(";\n", 1)[0])[0]
    assert item["is_video"] and not item["img_src"]
    assert item["reason"] == "</script>__ITEMS_JSON__"
    assert "</script>__ITEMS_JSON__" not in text
    assert 'id="lb-unavailable"' in text and 'image.removeAttribute("src")' in text
    assert "Video · No local preview" in text and "Video · Yerel önizleme yok" in text
