"""Dataset loading and validation (JSONL)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .text import normalize

LABELS = (
    "fraud",
    "product_not_received",
    "duplicate_processing",
    "credit_not_processed",
    "subscription_cancelled",
    "misapplied_payment",
)


@dataclass
class QACase:
    id: str
    question: str
    expected_answer: str
    key_facts: list[str]
    expected_sources: list[str]
    answerable: bool
    category: str
    regression: bool = False


@dataclass
class ClassificationCase:
    id: str
    text: str
    label: str
    category: str
    regression: bool = False


@dataclass
class Suite:
    kb: dict[str, dict]
    qa: list[QACase]
    classification: list[ClassificationCase]
    hashes: dict[str, str] = field(default_factory=dict)


class DatasetError(ValueError):
    pass


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{Path(path).name}:{n}: invalid JSON ({exc})") from exc
    return rows


def _qa(row: dict, category: str, regression: bool) -> QACase:
    return QACase(
        id=row["id"],
        question=row["question"],
        expected_answer=row["expected_answer"],
        key_facts=list(row.get("key_facts", [])),
        expected_sources=list(row.get("expected_sources", [])),
        answerable=bool(row.get("answerable", True)),
        category=category,
        regression=regression,
    )


def validate_rows(kb: dict[str, dict], qa: list[dict], cls: list[dict], reg: list[dict]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()

    def check_qa(row: dict, where: str) -> None:
        for f in ("id", "question", "expected_answer"):
            if not row.get(f):
                errors.append(f"{where}: missing {f}")
        answerable = row.get("answerable", True)
        facts, sources = row.get("key_facts", []), row.get("expected_sources", [])
        if answerable:
            if not facts:
                errors.append(f"{where}: answerable case needs key_facts")
            if not sources:
                errors.append(f"{where}: answerable case needs expected_sources")
            unknown = [s for s in sources if s not in kb]
            if unknown:
                errors.append(f"{where}: unknown sources {unknown}")
            source_text = normalize(" ".join(kb[s]["text"] for s in sources if s in kb))
            for fact in facts:
                if normalize(fact) not in source_text:
                    errors.append(f"{where}: key fact {fact!r} not found in its expected sources (unverified)")
        elif facts or sources:
            errors.append(f"{where}: unanswerable case must not have key_facts or expected_sources")

    def check_cls(row: dict, where: str) -> None:
        if not row.get("text"):
            errors.append(f"{where}: missing text")
        if row.get("label") not in LABELS:
            errors.append(f"{where}: label {row.get('label')!r} not in {LABELS}")

    for kid, doc in kb.items():
        if not doc.get("text"):
            errors.append(f"kb {kid}: empty text")
    for name, rows in (("qa", qa), ("classification", cls), ("regression", reg)):
        for i, row in enumerate(rows, 1):
            rid = row.get("id")
            where = f"{name}.jsonl line {i} ({rid})"
            if not rid:
                errors.append(f"{where}: missing id")
            elif rid in seen:
                errors.append(f"{where}: duplicate id")
            seen.add(rid)
            if name == "qa":
                check_qa(row, where)
                if not row.get("tags"):
                    errors.append(f"{where}: missing tags")
            elif name == "classification":
                check_cls(row, where)
            else:
                if not row.get("category"):
                    errors.append(f"{where}: regression case needs a category")
                if row.get("type") == "qa":
                    check_qa(row, where)
                elif row.get("type") == "classification":
                    check_cls(row, where)
                else:
                    errors.append(f"{where}: type must be qa or classification")
    return errors


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def load_suite(data_dir: Path | str) -> Suite:
    d = Path(data_dir)
    files = {n: d / f"{n}.jsonl" for n in ("kb", "qa", "classification", "regression")}
    kb = {r["id"]: r for r in load_jsonl(files["kb"])}
    qa_rows, cls_rows, reg_rows = (load_jsonl(files[n]) for n in ("qa", "classification", "regression"))
    errors = validate_rows(kb, qa_rows, cls_rows, reg_rows)
    if errors:
        raise DatasetError("dataset validation failed:\n  " + "\n  ".join(errors))
    qa = [_qa(r, r["tags"][0], False) for r in qa_rows]
    cls = [ClassificationCase(r["id"], r["text"], r["label"], r.get("tags", ["general"])[0]) for r in cls_rows]
    for r in reg_rows:
        if r["type"] == "qa":
            qa.append(_qa(r, r["category"], True))
        else:
            cls.append(ClassificationCase(r["id"], r["text"], r["label"], r["category"], True))
    return Suite(kb, qa, cls, {n: _sha(p) for n, p in files.items()})
