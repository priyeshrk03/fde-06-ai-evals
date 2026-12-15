"""Run a suite against a target and aggregate quality, reliability and regression metrics."""

from __future__ import annotations

import platform
import time
from collections import defaultdict
from datetime import UTC, datetime

from . import __version__
from .datasets import LABELS, Suite
from .graders import grade_classification, grade_qa
from .text import normalize


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = (len(s) - 1) * p / 100
    lo, hi = int(idx), min(int(idx) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def _mean(values) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _call(fn, arg):
    t0 = time.perf_counter()
    try:
        resp, err = fn(arg), None
    except Exception as exc:  # any failure of the system under test is recorded, never raised
        resp, err = None, f"{type(exc).__name__}: {exc}"
    return resp, err, (time.perf_counter() - t0) * 1000


def run_suite(suite: Suite, target, repeats: int = 1, judge=None, k: int = 3, meta: dict | None = None) -> dict:
    cases = []
    for case in suite.qa:
        attempts = []
        for _ in range(repeats):
            resp, err, ms = _call(target.answer, case.question)
            g = grade_qa(case, resp, suite.kb, err, judge, k)
            g.update(latency_ms=round(ms, 3), answer=resp.answer if resp else None, citations=resp.citations if resp else [])
            attempts.append(g)
        cases.append(
            {
                "id": case.id,
                "type": "qa",
                "category": case.category,
                "regression": case.regression,
                "answerable": case.answerable,
                "attempts": attempts,
            }
        )
    for case in suite.classification:
        if not getattr(target, "supports_classification", False):
            cases.append(
                {
                    "id": case.id,
                    "type": "classification",
                    "category": case.category,
                    "regression": case.regression,
                    "skipped": True,
                    "attempts": [],
                }
            )
            continue
        attempts = []
        for _ in range(repeats):
            resp, err, ms = _call(target.classify, case.text)
            g = grade_classification(case, resp, err)
            g.update(latency_ms=round(ms, 3), expected=case.label)
            attempts.append(g)
        cases.append(
            {
                "id": case.id,
                "type": "classification",
                "category": case.category,
                "regression": case.regression,
                "attempts": attempts,
            }
        )
    for c in cases:
        c["passed"] = bool(c["attempts"]) and all(a["verdict"] for a in c["attempts"])
        if len(c["attempts"]) > 1:
            outs = {normalize(a.get("answer") or "") if c["type"] == "qa" else a.get("predicted") for a in c["attempts"]}
            verdicts = {a["verdict"] for a in c["attempts"]}
            c["consistent"] = len(outs) == 1 and len(verdicts) == 1 and not any(a["error"] for a in c["attempts"])
    return {
        "meta": {
            "target": getattr(target, "name", type(target).__name__),
            "repeats": repeats,
            "judge": getattr(judge, "name", None),
            "dataset_hashes": suite.hashes,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "evals_version": __version__,
            "python": platform.python_version(),
            **(meta or {}),
        },
        "metrics": aggregate(cases),
        "cases": cases,
    }


def aggregate(cases: list[dict]) -> dict:
    qa_att = [a for c in cases if c["type"] == "qa" for a in c["attempts"]]
    ans_att = [a for c in cases if c["type"] == "qa" and c["answerable"] for a in c["attempts"]]
    unans_att = [a for c in cases if c["type"] == "qa" and not c["answerable"] for a in c["attempts"]]
    cls_att = [a for c in cases if c["type"] == "classification" for a in c["attempts"]]
    all_att = qa_att + cls_att

    qa = {
        "cases": sum(c["type"] == "qa" for c in cases),
        "calls": len(qa_att),
        "output_rate": _mean(float(a["has_output"]) for a in qa_att),
        "semantic_accuracy": _mean(float(a["verdict"]) for a in qa_att),
        "answerable_accuracy": _mean(float(a["verdict"]) for a in ans_att),
        "abstention_accuracy": _mean(float(a["verdict"]) for a in unans_att),
        "false_abstention_rate": _mean(float(a.get("abstained", False)) for a in ans_att if not a["error"]),
        "exact_match": _mean(a.get("exact_match") for a in ans_att),
        "token_f1": _mean(a.get("token_f1") for a in ans_att),
        "key_fact_recall": _mean(a.get("key_fact_recall") for a in ans_att),
        "number_accuracy": _mean(a.get("number_match") for a in ans_att),
        "citation_validity": _mean(a.get("citation_validity") for a in ans_att),
        "citation_recall": _mean(a.get("citation_recall") for a in ans_att),
        "faithfulness": _mean(a.get("faithfulness") for a in ans_att),
        "retrieval_recall_at_k": _mean(a.get("retrieval_recall_at_k") for a in ans_att),
        "retrieval_mrr": _mean(a.get("retrieval_mrr") for a in ans_att),
    }
    judged = [a for a in qa_att if "judge_verdict" in a]
    if judged:
        qa["judge_agreement_with_deterministic"] = _mean(float(a["judge_verdict"] == a["deterministic_verdict"]) for a in judged)

    per_label = {}
    for lab in LABELS:
        tp = sum(a["predicted"] == lab and a["expected"] == lab for a in cls_att)
        fp = sum(a["predicted"] == lab and a["expected"] != lab for a in cls_att)
        fn = sum(a["predicted"] != lab and a["expected"] == lab for a in cls_att)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        per_label[lab] = {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0, "support": tp + fn}
    supported = [v["f1"] for v in per_label.values() if v["support"]]
    classification = {
        "cases": sum(c["type"] == "classification" for c in cases),
        "skipped": sum(bool(c.get("skipped")) for c in cases),
        "accuracy": _mean(float(a["verdict"]) for a in cls_att),
        "macro_f1": sum(supported) / len(supported) if supported else None,
        "per_label": per_label,
    }

    latencies = [a["latency_ms"] for a in all_att if not a["error"]]
    multi = [c for c in cases if "consistent" in c]
    reliability = {
        "calls": len(all_att),
        "error_rate": _mean(float(bool(a["error"])) for a in all_att),
        "call_success_rate": _mean(float(not a["error"]) for a in all_att),
        "consistency_rate": _mean(float(c["consistent"]) for c in multi) if multi else None,
        "latency_ms_p50": percentile(latencies, 50),
        "latency_ms_p95": percentile(latencies, 95),
        "latency_ms_p99": percentile(latencies, 99),
    }

    reg_cases = [c for c in cases if c["regression"]]
    by_cat: dict = defaultdict(lambda: {"passed": 0, "total": 0})
    for c in reg_cases:
        by_cat[c["category"]]["total"] += 1
        by_cat[c["category"]]["passed"] += c["passed"]
    regression = {
        "cases": len(reg_cases),
        "pass_rate": _mean(float(c["passed"]) for c in reg_cases),
        "by_category": dict(sorted(by_cat.items())),
    }
    all_cat: dict = defaultdict(lambda: {"passed": 0, "total": 0})
    for c in cases:
        if not c.get("skipped"):
            all_cat[c["category"]]["total"] += 1
            all_cat[c["category"]]["passed"] += c["passed"]
    return {
        "qa": qa,
        "classification": classification,
        "reliability": reliability,
        "regression": regression,
        "by_category": dict(sorted(all_cat.items())),
    }
