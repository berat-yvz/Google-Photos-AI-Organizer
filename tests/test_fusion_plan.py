import json
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

import main
from src.config import AppConfig
from src.database import Database
from src.fusion_plan import refresh_plan
from src.job_runner import build_allowlisted_cli_args
from src.models import PlanActionItem, PlanDocument, RpcLibraryItem
from src.preview_report import build_preview_from_plan_file, save_edited_plan_payload
from src.safety import SafetyViolationError


@pytest.fixture
def project(tmp_path):
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "library.db")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "test.html")
    refs = {a: [f"{a}{i}" for i in range(12)] for a in "ab"}
    keys = refs["a"] + refs["b"] + ["x", "y"]
    doc = PlanDocument(
        plan_run_id="review",
        generated_at="2027-01-01",
        total_photos=2,
        actions=[
            PlanActionItem(media_key=k, dedup_key="d" + k, action_type="unassigned_review")
            for k in ["x", "y"]
        ],
    )
    Path(cfg.paths.plan_path).write_text(doc.model_dump_json(), encoding="utf-8")
    with Database(cfg.paths.db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key=k, dedup_key="d" + k, thumbnail_url="https://example.org/a")
                for k in keys
            ]
        )
        for a, t in (("a", "Ocean"), ("b", "Forest")):
            db.register_created_album(a, t)
        db.conn.execute("UPDATE photos SET taken_at_ms=1000,phash='ffff',status='planned'")
        db.conn.execute("UPDATE photos SET phash='0000' WHERE media_key in ('x','y')")
        db.conn.commit()
        db.replace_plan_actions(
            "review",
            doc.actions
            + [
                PlanActionItem(
                    media_key=k,
                    dedup_key="d" + k,
                    action_type="add_to_existing",
                    target_album_key="a",
                    target_album_title="Ocean",
                )
                for k in refs["a"]
            ],
        )
        db.mark_actions_completed(
            refs["a"],
            target_album_key="a",
            target_album_title="Ocean",
            dedup_map={k: "d" + k for k in refs["a"]},
        )
    meta = dict(
        refs=refs,
        preferences={},
        queries={"x": ["x"], "y": ["y"]},
        dedup={"x": "dx", "y": "dy"},
        scenes={},
        conflicts={},
    )
    vectors = np.array([[0.0, 1.0] if k.startswith("b") else [1.0, 0.0] for k in keys])
    np.savez(tmp_path / "fusion-inputs.npz", keys=keys, dino=vectors, clip=vectors, meta=json.dumps(meta))
    return cfg


def current(cfg):
    return PlanDocument.model_validate_json(Path(cfg.paths.plan_path).read_bytes())


def test_refresh_cli_and_job_are_non_writable(project, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "load_config", lambda _: project)
    args = build_allowlisted_cli_args("plan", {"fusion": True, "output": "ignore", "confirmed": True})
    assert args == ["plan", "--fusion", "--config", "config.yaml"]
    config_path = tmp_path / "local.yaml"
    config_path.write_text("{}", encoding="utf-8")
    args[-1] = str(config_path)
    runner = CliRunner()
    output = tmp_path / "preview.json"
    r = runner.invoke(main.app, [*args, "--output", str(output)])
    assert r.exit_code == 0, r.output
    assert not current(project).actions[0].candidate_albums
    assert runner.invoke(main.app, args).exit_code == 0
    assert refresh_plan(project) == 2
    for item in current(project).actions:
        assert item.action_type == "unassigned_review" and not item.target_album_key
        assert len(item.candidate_albums) == 1
        c = item.candidate_albums[0]
        assert c["album_key"] == "a" and c["stability"] >= 18


def test_negative_choice_persists_and_is_scoped(project):
    assert refresh_plan(project) == 2
    doc = current(project)
    doc.actions[0].reason = "fusion_reject:b"
    with pytest.raises(SafetyViolationError):
        save_edited_plan_payload(
            doc.model_dump_json().encode(), config=project, plan_path=Path(project.paths.plan_path)
        )
    doc.actions[0].reason = "fusion_reject:a"
    outcome = save_edited_plan_payload(
        doc.model_dump_json().encode(), config=project, plan_path=Path(project.paths.plan_path)
    )
    assert outcome["decision_count"] == 1
    assert refresh_plan(project) == 1
    assert not current(project).actions[0].candidate_albums
    with Database(project.paths.db_path) as db:
        assert db.get_user_feedback_maps() == ({}, {"x": {"ocean"}}, set())


def test_move_trains_next_pass_without_overwriting_manual_assignment(project, monkeypatch):
    from src import fusion_plan

    assert refresh_plan(project) == 2
    doc = current(project)
    item = doc.actions[0]
    item.action_type = "add_to_existing"
    item.target_album_key = "b"
    item.target_album_title = "Forest"
    result = save_edited_plan_payload(
        doc.model_dump_json().encode(), config=project, plan_path=Path(project.paths.plan_path)
    )
    assert result["feedback_count"] == 2 and result["decision_count"] == 1
    calls = []
    original = fusion_plan.album_scores

    def inspect(query, bank, groups, corrections):
        calls.append(("x" in groups["b"], corrections.get("x")))
        return original(query, bank, groups, corrections)

    monkeypatch.setattr(fusion_plan, "album_scores", inspect)
    refresh_plan(project)
    assert calls[:2] == [(True, "a"), (True, "a")]
    assert current(project).actions[0].target_album_key == "b"


def test_privacy_and_stale_index(project):
    assert refresh_plan(project) == 2
    with Database(project.paths.db_path) as db:
        db.conn.execute("UPDATE photos SET is_archived=1 WHERE media_key='x'")
        db.conn.execute("UPDATE photos SET dedup_key='different' WHERE media_key='y'")
        db.conn.commit()
    assert refresh_plan(project) == 0
    assert not any(a.candidate_albums for a in current(project).actions)


def test_invalid_bundle_preserves_plan(project, tmp_path):
    original = current(project)
    np.savez(tmp_path / "fusion-inputs.npz", keys=["x"], clip=[[1]], dino=[[np.nan]], meta="{}")
    with pytest.raises(ValueError):
        refresh_plan(project)
    assert current(project) == original


def test_live_and_offline_controls(project):
    assert refresh_plan(project) == 2
    for live in (True, False):
        html = build_preview_from_plan_file(project, serve_mode=live).read_text(encoding="utf-8")
        assert 'id="fusion-filter"' in html and 'id="job-fusion"' in html
        assert "fusion-panel" in html and "fusion_reject:" in html
        assert ('"fusion_available":' + str(live).lower()) in html.replace(" ", "")


def test_fusion_never_falls_back_to_another_profile(project, monkeypatch, tmp_path):
    original = current(project)
    monkeypatch.setattr(main, "load_config", lambda _: project)
    result = CliRunner().invoke(main.app, ["plan", "--fusion", "-c", str(tmp_path / "missing.yaml")])
    assert result.exit_code != 0
    for key in ("GPAO_FUSION_PLAN", "GPAO_FUSION_DB"):
        monkeypatch.setenv(key, str(tmp_path / "other"))
        with pytest.raises(ValueError, match="Profile changed"):
            refresh_plan(project)
        monkeypatch.delenv(key)
    assert current(project) == original
