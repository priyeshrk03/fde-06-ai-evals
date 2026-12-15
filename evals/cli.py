"""Command line: evals validate | evals run | evals compare"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compare import compare
from .datasets import DatasetError, load_jsonl, load_suite, validate_rows
from .llm import ProviderError, get_provider
from .report import compare_to_markdown, run_to_markdown
from .runner import run_suite
from .targets import build_target

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"


def _write(out_dir: Path, name: str, payload: dict, markdown: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out_dir / f"{name}.md").write_text(markdown, encoding="utf-8")


def cmd_validate(args) -> int:
    d = Path(args.data)
    kb = {r["id"]: r for r in load_jsonl(d / "kb.jsonl")}
    rows = [load_jsonl(d / f"{n}.jsonl") for n in ("qa", "classification", "regression")]
    errors = validate_rows(kb, *rows)
    for e in errors:
        print(f"ERROR {e}")
    print(f"kb={len(kb)} qa={len(rows[0])} classification={len(rows[1])} regression={len(rows[2])} errors={len(errors)}")
    return 1 if errors else 0


def cmd_run(args) -> int:
    suite = load_suite(args.data)
    provider = get_provider(args.provider)
    judge = None
    if args.judge != "none":
        try:
            judge = get_provider(args.judge)
        except ProviderError as exc:
            print(f"warning: {exc}; using deterministic grading only", file=sys.stderr)
    headers = dict(h.split(":", 1) for h in args.header) if args.header else None
    headers = {k.strip(): v.strip() for k, v in headers.items()} if headers else None
    target = build_target(args.target, suite.kb, provider, args.url, headers, args.seed)
    run = run_suite(suite, target, args.repeats, judge, meta={"provider": args.provider})
    out = Path(args.out)
    _write(out, "run", run, run_to_markdown(run))
    m = run["metrics"]
    print(
        f"target={run['meta']['target']} qa.semantic_accuracy={_f(m['qa']['semantic_accuracy'])} "
        f"qa.output_rate={_f(m['qa']['output_rate'])} classification.accuracy={_f(m['classification']['accuracy'])} "
        f"regression.pass_rate={_f(m['regression']['pass_rate'])} reliability.error_rate={_f(m['reliability']['error_rate'])} "
        f"consistency={_f(m['reliability']['consistency_rate'])}"
    )
    print(f"wrote {out / 'run.json'} and {out / 'run.md'}")
    if args.baseline:
        return _compare(json.loads(Path(args.baseline).read_text()), run, args, out)
    return 0


def _f(v) -> str:
    return "n/a" if v is None else f"{v:.3f}"


def _compare(baseline: dict, current: dict, args, out: Path | None) -> int:
    result = compare(baseline, current, args.max_drop, args.latency_tolerance)
    md = compare_to_markdown(result)
    if out:
        _write(out, "compare", result, md)
    print(md)
    return 0 if result["passed"] else 1


def cmd_compare(args) -> int:
    baseline = json.loads(Path(args.baseline).read_text())
    current = json.loads(Path(args.current).read_text())
    return _compare(baseline, current, args, Path(args.out) if args.out else None)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="evals", description="Evaluate AI quality, reliability and regressions.")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="validate datasets")
    v.add_argument("--data", default=str(DEFAULT_DATA))
    v.set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", help="run the suite against a target")
    r.add_argument("--data", default=str(DEFAULT_DATA))
    r.add_argument("--target", default="builtin", choices=["builtin", "builtin-degraded", "confident-wrong", "flaky", "http"])
    r.add_argument("--provider", default="mock", choices=["mock", "anthropic", "gemini", "openai"])
    r.add_argument("--judge", default="none", choices=["none", "anthropic", "gemini", "openai"])
    r.add_argument("--repeats", type=int, default=1)
    r.add_argument("--seed", type=int, default=7)
    r.add_argument("--url", help="http target endpoint, e.g. http://localhost:8000/query")
    r.add_argument("--header", action="append", help="http header 'Name: value' (repeatable)")
    r.add_argument("--out", default="runs/latest")
    r.add_argument("--baseline", help="compare against this baseline run.json and exit 1 on regression")
    r.add_argument("--max-drop", type=float, default=0.02)
    r.add_argument("--latency-tolerance", type=float, default=None, help="e.g. 0.5 fails if p95 latency grows >50%%")
    r.set_defaults(fn=cmd_run)

    c = sub.add_parser("compare", help="compare a run with a baseline")
    c.add_argument("--baseline", required=True)
    c.add_argument("--current", required=True)
    c.add_argument("--max-drop", type=float, default=0.02)
    c.add_argument("--latency-tolerance", type=float, default=None)
    c.add_argument("--out", default=None)
    c.set_defaults(fn=cmd_compare)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (DatasetError, ProviderError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
