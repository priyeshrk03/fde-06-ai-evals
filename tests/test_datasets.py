import json

import pytest

from evals.cli import main
from evals.datasets import LABELS, DatasetError, load_jsonl, validate_rows


def test_shipped_datasets_are_valid(suite):
    assert len(suite.qa) >= 20 and len(suite.classification) >= 12
    assert {c.label for c in suite.classification} <= set(LABELS)
    assert any(c.category == "entity_mismatch" and c.regression for c in suite.qa)
    assert any(c.category == "entity_mismatch" and c.regression for c in suite.classification)
    assert main(["validate"]) == 0


KB = {"KB-01": {"id": "KB-01", "title": "t", "text": "Respond within 20 to 30 calendar days."}}
GOOD = {
    "id": "q1",
    "question": "q?",
    "expected_answer": "20 to 30 days",
    "key_facts": ["30 calendar days"],
    "expected_sources": ["KB-01"],
    "answerable": True,
    "tags": ["deadlines"],
}


def test_valid_row_has_no_errors():
    assert validate_rows(KB, [GOOD], [], []) == []


@pytest.mark.parametrize(
    "mutation,expected",
    [
        ({"key_facts": ["45 days"]}, "not found in its expected sources"),
        ({"expected_sources": ["KB-99"]}, "unknown sources"),
        ({"key_facts": []}, "needs key_facts"),
        ({"answerable": False}, "must not have key_facts"),
        ({"question": ""}, "missing question"),
    ],
)
def test_invalid_qa_rows_detected(mutation, expected):
    errors = validate_rows(KB, [{**GOOD, **mutation}], [], [])
    assert any(expected in e for e in errors), errors


def test_duplicate_ids_and_bad_labels_detected():
    errors = validate_rows(KB, [GOOD], [{"id": "q1", "text": "x", "label": "fraud"}], [])
    assert any("duplicate id" in e for e in errors)
    errors = validate_rows(KB, [], [{"id": "c1", "text": "x", "label": "chargeback-ish"}], [])
    assert any("not in" in e for e in errors)


def test_regression_rows_need_category_and_type():
    errors = validate_rows(KB, [], [], [{"id": "r1", "type": "qa", **{k: v for k, v in GOOD.items() if k != "id"}}])
    assert any("needs a category" in e for e in errors)
    errors = validate_rows(KB, [], [], [{"id": "r2", "category": "x", "type": "other"}])
    assert any("type must be" in e for e in errors)


def test_invalid_json_raises(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text(json.dumps(GOOD) + "\n{not json\n")
    with pytest.raises(DatasetError, match="bad.jsonl:2"):
        load_jsonl(p)
