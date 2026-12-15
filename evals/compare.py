"""Compare a run with a saved baseline and decide whether it regressed."""

from __future__ import annotations

# metric path -> direction that is better
GUARDED = {
    "qa.semantic_accuracy": "higher",
    "qa.answerable_accuracy": "higher",
    "qa.abstention_accuracy": "higher",
    "qa.key_fact_recall": "higher",
    "qa.token_f1": "higher",
    "qa.number_accuracy": "higher",
    "qa.citation_validity": "higher",
    "qa.faithfulness": "higher",
    "qa.retrieval_recall_at_k": "higher",
    "classification.accuracy": "higher",
    "classification.macro_f1": "higher",
    "regression.pass_rate": "higher",
    "reliability.error_rate": "lower",
    "reliability.consistency_rate": "higher",
}


def _get(metrics: dict, path: str):
    cur = metrics
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def compare(baseline: dict, current: dict, max_drop: float = 0.02, latency_tolerance: float | None = None) -> dict:
    deltas, metric_regressions, warnings = [], [], []
    for path, better in GUARDED.items():
        b, c = _get(baseline["metrics"], path), _get(current["metrics"], path)
        if b is None or c is None:
            if b is not None and c is None:
                warnings.append(f"{path} present in baseline but missing in current run")
            continue
        delta = c - b
        worse = -delta if better == "higher" else delta
        row = {"metric": path, "baseline": b, "current": c, "delta": delta, "regressed": worse > max_drop}
        deltas.append(row)
        if row["regressed"]:
            metric_regressions.append(row)
    if latency_tolerance is not None:
        b = _get(baseline["metrics"], "reliability.latency_ms_p95")
        c = _get(current["metrics"], "reliability.latency_ms_p95")
        if b and c is not None:
            row = {
                "metric": "reliability.latency_ms_p95",
                "baseline": b,
                "current": c,
                "delta": c - b,
                "regressed": c > b * (1 + latency_tolerance),
            }
            deltas.append(row)
            if row["regressed"]:
                metric_regressions.append(row)

    base_cases = {c["id"]: c for c in baseline["cases"] if c.get("regression")}
    cur_cases = {c["id"]: c for c in current["cases"]}
    case_regressions, fixed = [], []
    for cid, bc in sorted(base_cases.items()):
        cc = cur_cases.get(cid)
        if bc["passed"] and (cc is None or not cc["passed"]):
            reason = (
                "missing from current run"
                if cc is None
                else ("skipped" if cc.get("skipped") else next((a["reason"] for a in cc["attempts"] if not a["verdict"]), "failed"))
            )
            case_regressions.append({"id": cid, "category": bc["category"], "reason": reason})
        elif not bc["passed"] and cc is not None and cc["passed"]:
            fixed.append(cid)
    if baseline["meta"].get("dataset_hashes") != current["meta"].get("dataset_hashes"):
        warnings.append("dataset hashes differ between baseline and current run; comparison may not be like-for-like")
    return {
        "passed": not metric_regressions and not case_regressions,
        "max_drop": max_drop,
        "baseline_target": baseline["meta"].get("target"),
        "current_target": current["meta"].get("target"),
        "metric_regressions": metric_regressions,
        "case_regressions": case_regressions,
        "fixed_cases": fixed,
        "deltas": deltas,
        "warnings": warnings,
    }
