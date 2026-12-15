import copy
import json

from evals.cli import main
from evals.compare import compare
from evals.runner import run_suite
from evals.targets import DegradedAssistant, DisputeAssistant


def test_injected_regression_is_detected(suite):
    baseline = run_suite(suite, DisputeAssistant(suite.kb))
    current = run_suite(suite, DegradedAssistant(suite.kb))
    result = compare(baseline, current)
    assert result["passed"] is False
    ids = {c["id"] for c in result["case_regressions"]}
    assert "rg-004" in ids  # multi-account customer now triaged as a duplicate charge
    assert all(c["category"] for c in result["case_regressions"])
    assert any(r["metric"] == "qa.semantic_accuracy" for r in result["metric_regressions"])


def test_identical_runs_pass(suite):
    a = run_suite(suite, DisputeAssistant(suite.kb))
    b = run_suite(suite, DisputeAssistant(suite.kb))
    result = compare(a, b)
    assert result["passed"] is True and not result["case_regressions"]


def _fake(metrics, cases=()):
    return {"meta": {"target": "t", "dataset_hashes": {}}, "metrics": metrics, "cases": list(cases)}


def test_metric_threshold_and_direction():
    base = _fake({"qa": {"semantic_accuracy": 0.90}, "reliability": {"error_rate": 0.01}})
    small = _fake({"qa": {"semantic_accuracy": 0.89}, "reliability": {"error_rate": 0.02}})
    big = _fake({"qa": {"semantic_accuracy": 0.80}, "reliability": {"error_rate": 0.10}})
    assert compare(base, small, max_drop=0.02)["passed"] is True
    res = compare(base, big, max_drop=0.02)
    assert {r["metric"] for r in res["metric_regressions"]} == {"qa.semantic_accuracy", "reliability.error_rate"}


def test_single_regression_case_flip_fails_even_if_metrics_flat():
    case = {"id": "rg-x", "category": "entity_mismatch", "regression": True, "passed": True, "attempts": []}
    flipped = {**case, "passed": False, "attempts": [{"verdict": False, "reason": "wrong account"}]}
    res = compare(_fake({}, [case]), _fake({}, [flipped]))
    assert res["passed"] is False and res["case_regressions"][0]["reason"] == "wrong account"


def test_latency_tolerance_opt_in():
    base = _fake({"reliability": {"latency_ms_p95": 100.0}})
    slow = _fake({"reliability": {"latency_ms_p95": 200.0}})
    assert compare(base, slow)["passed"] is True
    assert compare(base, slow, latency_tolerance=0.5)["passed"] is False


def test_cli_run_and_compare_exit_codes(tmp_path):
    base_dir, deg_dir = tmp_path / "base", tmp_path / "deg"
    assert main(["run", "--out", str(base_dir), "--repeats", "2"]) == 0
    assert (base_dir / "run.json").exists() and (base_dir / "run.md").exists()
    assert main(["run", "--out", str(tmp_path / "same"), "--repeats", "2", "--baseline", str(base_dir / "run.json")]) == 0
    assert main(["run", "--target", "builtin-degraded", "--out", str(deg_dir)]) == 0
    code = main(["compare", "--baseline", str(base_dir / "run.json"), "--current", str(deg_dir / "run.json"), "--out", str(tmp_path)])
    assert code == 1
    report = json.loads((tmp_path / "compare.json").read_text())
    assert report["passed"] is False
    assert "Regression check: FAIL" in (tmp_path / "compare.md").read_text()


def test_committed_baseline_matches_current_code(suite):
    from pathlib import Path

    baseline = json.loads((Path(__file__).resolve().parent.parent / "baselines" / "builtin-mock.json").read_text())
    current = run_suite(suite, DisputeAssistant(suite.kb), repeats=baseline["meta"]["repeats"])
    assert compare(copy.deepcopy(baseline), current)["passed"] is True
