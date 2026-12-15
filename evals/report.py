"""Markdown rendering of runs and comparisons."""

from __future__ import annotations


def _fmt(v) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def run_to_markdown(run: dict) -> str:
    m, meta = run["metrics"], run["meta"]
    lines = [
        f"# Eval report: {meta['target']}",
        "",
        f"- created_at (UTC): {meta['created_at']}  |  repeats: {meta['repeats']}  |  judge: {meta['judge'] or 'none (deterministic)'}",
        f"- provider: {meta.get('provider', 'n/a')}  |  dataset hashes: {meta['dataset_hashes']}",
        "",
        "Note: output_rate and call_success_rate show whether the system responded. They are NOT correctness.",
        "",
    ]
    for section in ("qa", "classification", "reliability"):
        lines += [f"## {section}", "", "| metric | value |", "|---|---|"]
        lines += [f"| {k} | {_fmt(v)} |" for k, v in m[section].items() if not isinstance(v, dict)]
        lines.append("")
    lines += [
        "## regression suite",
        "",
        f"pass_rate: {_fmt(m['regression']['pass_rate'])} over {m['regression']['cases']} cases",
        "",
        "| category | passed / total |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v['passed']} / {v['total']} |" for k, v in m["regression"]["by_category"].items()]
    lines += ["", "## all cases by category", "", "| category | passed / total |", "|---|---|"]
    lines += [f"| {k} | {v['passed']} / {v['total']} |" for k, v in m["by_category"].items()]
    failures = [c for c in run["cases"] if not c["passed"] and not c.get("skipped")]
    lines += ["", f"## failing cases ({len(failures)})", ""]
    for c in failures:
        reason = next((a["reason"] for a in c["attempts"] if not a["verdict"]), "")
        lines.append(f"- {c['id']} [{c['category']}{', regression' if c['regression'] else ''}]: {reason}")
    return "\n".join(lines) + "\n"


def compare_to_markdown(result: dict) -> str:
    status = "PASS" if result["passed"] else "FAIL"
    lines = [
        f"# Regression check: {status}",
        "",
        f"baseline: {result['baseline_target']}  ->  current: {result['current_target']}  (max allowed drop {result['max_drop']})",
        "",
        "| metric | baseline | current | delta | regressed |",
        "|---|---|---|---|---|",
    ]
    for d in result["deltas"]:
        lines.append(
            f"| {d['metric']} | {_fmt(d['baseline'])} | {_fmt(d['current'])} | {d['delta']:+.3f} | {'YES' if d['regressed'] else ''} |"
        )
    lines += ["", f"## regression-suite cases that passed in baseline and now fail ({len(result['case_regressions'])})", ""]
    lines += [f"- {c['id']} [{c['category']}]: {c['reason']}" for c in result["case_regressions"]] or ["- none"]
    if result["fixed_cases"]:
        lines += ["", f"Fixed since baseline: {', '.join(result['fixed_cases'])}"]
    if result["warnings"]:
        lines += ["", "Warnings:"] + [f"- {w}" for w in result["warnings"]]
    return "\n".join(lines) + "\n"
