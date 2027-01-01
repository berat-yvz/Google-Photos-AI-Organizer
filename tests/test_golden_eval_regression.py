"""Offline 4-profile golden-set regression gate, stability checks, and compare-plans stability ARI."""

from __future__ import annotations

import json
import time
from pathlib import Path

from src.config import AppConfig
from src.maintenance import compare_plan_files, run_doctor
from src.models import PlanActionItem, PlanDocument
from src.offline_eval import (
    compute_bcubed_f1,
    evaluate_clustering_stability,
    run_offline_golden_eval,
    score_clustering_predictions,
)

_BASELINE_PATH = Path(__file__).resolve().parent / "fixtures" / "baseline_metrics.json"


def test_offline_golden_set_regression_gate_against_baseline() -> None:
    pairs = score_clustering_predictions([0, 0, 1, 1], [0, 0, 0, 1])
    assert pairs["false_merge_pairs"] == 2
    assert pairs["false_split_pairs"] == 1
    baseline = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    max_drop = float(baseline["max_allowed_drop"])
    seed = int(baseline["seed"])

    t0 = time.perf_counter()
    actual = run_offline_golden_eval(seed=seed)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0, f"Offline golden-set eval exceeded 3.0s CI budget: {elapsed:.2f}s"

    regressions: list[str] = []
    for prof_name, algos in baseline["profiles"].items():
        assert prof_name in actual
        for algo_name, expected_metrics in algos.items():
            assert algo_name in actual[prof_name]
            for metric_name, base_val in expected_metrics.items():
                cur_val = actual[prof_name][algo_name][metric_name]
                if cur_val + 1e-9 < float(base_val) - max_drop:
                    regressions.append(
                        f"{prof_name}.{algo_name}.{metric_name}: {cur_val:.4f} < {base_val:.4f} - {max_drop:.2f}"
                    )
    assert regressions == [], "Quality regression detected:\n" + "\n".join(regressions)


def test_clustering_order_invariance_and_incremental_stability() -> None:
    baseline = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    floors = baseline["stability_floors"]

    for algo in ("agglomerative", "hdbscan", "finch"):
        stab = evaluate_clustering_stability(
            profile_name="balanced_4_archetypes",
            algorithm=algo,
            seed=42,
        )
        assert stab["order_invariance_ari"] >= float(floors["order_invariance_ari"]), (
            f"{algo} order invariance dropped: {stab}"
        )
        assert stab["incremental_stability_ari"] >= float(floors["incremental_stability_ari"]), (
            f"{algo} incremental stability dropped: {stab}"
        )


def test_bcubed_asymmetric_cells_match_itemwise_definition() -> None:
    import math

    # Compare against the item-wise definition on asymmetric splits and merges.
    truth = [0, 0, 0, 1, 1, 2, 2, 2, 3]
    pred = [4, 5, 5, 5, 5, 5, 6, 7, 7]
    p = r = 0.0
    for a, b in zip(truth, pred, strict=True):
        overlap = list(zip(truth, pred, strict=True)).count((a, b))
        p += overlap / pred.count(b)
        r += overlap / truth.count(a)
    assert math.isclose(compute_bcubed_f1(truth, pred), 2 * p * r / ((p + r) * len(pred)))
    assert compute_bcubed_f1([], []) == 0


def test_synthetic_archive_resume_and_repeatability() -> None:
    from benchmarks.scale import run

    small = run(128, dim=64)
    assert small["disk"] > 0 and small["peak"] > 0
    assert small["times"]["resume"] > 0 and small["partition"] == run(128, dim=64)["partition"]


def test_bcubed_f1_and_compare_plans_stability_and_doctor_eval_offline(tmp_path: Path) -> None:
    assert compute_bcubed_f1([0, 0, 1, 1], [10, 10, 20, 20]) == 1.0
    assert compute_bcubed_f1([0, 0, 1, 1], [0, 0, 0, 0]) < 0.8

    # compare_plan_files stability_ari and reassignment_rate
    doc_a = PlanDocument(
        plan_run_id="plan_a",
        generated_at="2026-12-13T20:00:00Z",
        total_photos=4,
        actions=[
            PlanActionItem(media_key="M1", dedup_key="D1", action_type="add_to_existing", target_album_title="Doğa"),
            PlanActionItem(media_key="M2", dedup_key="D2", action_type="add_to_existing", target_album_title="Doğa"),
            PlanActionItem(media_key="M3", dedup_key="D3", action_type="create_and_add", target_album_title="Viyana"),
            PlanActionItem(media_key="M4", dedup_key="D4", action_type="create_and_add", target_album_title="Viyana"),
        ],
    )
    doc_b = doc_a.model_copy(
        update={
            "plan_run_id": "plan_b",
            "actions": [
                doc_a.actions[0],
                doc_a.actions[1],
                doc_a.actions[2],
                doc_a.actions[3].model_copy(
                    update={"action_type": "unassigned_review", "target_album_title": None}
                ),
            ],
        }
    )
    pa = tmp_path / "plan_a.json"
    pb = tmp_path / "plan_b.json"
    pa.write_text(doc_a.model_dump_json(indent=2), encoding="utf-8")
    pb.write_text(doc_b.model_dump_json(indent=2), encoding="utf-8")

    cmp_res = compare_plan_files(pa, pb)
    assert cmp_res["common_photos"] == 4
    assert 0.0 <= cmp_res["stability_ari"] <= 1.0
    assert abs(cmp_res["reassignment_rate"] - 0.25) < 1e-6

    # doctor --eval-offline returns full 4-profile benchmark report
    cfg = AppConfig()
    cfg.paths.db_path = str(tmp_path / "organizer.db")
    cfg.paths.thumbnails_dir = str(tmp_path / "thumbs")
    cfg.paths.album_samples_dir = str(tmp_path / "samples")
    cfg.paths.contact_sheets_dir = str(tmp_path / "cs")
    cfg.paths.plan_path = str(tmp_path / "plan.json")
    cfg.paths.plan_preview_path = str(tmp_path / "plan_preview.html")
    cfg.paths.logs_dir = str(tmp_path / "logs")
    cfg.browser.profile_dir = str(tmp_path / "profile")
    diag = run_doctor(cfg, config_path=tmp_path / "config.yaml", eval_offline=True)
    assert "offline_eval" in diag
    assert set(diag["offline_eval"].keys()) == {
        "balanced_4_archetypes",
        "long_tail_imbalanced_noise",
        "anisotropic_768d_trips",
        "missing_gps_multi_people",
    }
