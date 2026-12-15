import pytest

from evals.datasets import ClassificationCase, QACase
from evals.graders import (
    citation_metrics,
    exact_match,
    faithfulness,
    grade_classification,
    grade_qa,
    is_abstention,
    key_fact_recall,
    number_match,
    retrieval_metrics,
    token_f1,
)
from evals.targets import TargetResponse

KB = {
    "KB-05": {"title": "Goodwill", "text": "Support agents may issue goodwill credits up to 50 USD per customer per quarter."},
    "KB-01": {"title": "Deadlines", "text": "Most card networks give merchants between 20 and 30 calendar days to respond."},
}
CASE = QACase(
    "t1",
    "Max goodwill credit per quarter?",
    "Up to 50 USD per customer per quarter.",
    ["50 usd", "per quarter"],
    ["KB-05"],
    True,
    "refunds",
)


def test_exact_match_normalises_case_punctuation_articles_and_citations():
    assert exact_match("The answer: Up to 50 USD! [KB-05]", "answer up to 50 usd") == 1.0
    assert exact_match("up to 60 usd", "up to 50 usd") == 0.0


def test_token_f1_known_value():
    assert token_f1("the cat sat", "cat sat down") == pytest.approx(0.8)
    assert token_f1("", "x") == 0.0
    assert token_f1("dog", "cat") == 0.0


def test_key_fact_recall_and_numbers():
    assert key_fact_recall("Credits up to 50 USD per quarter", ["50 usd", "per quarter"]) == 1.0
    assert key_fact_recall("Credits up to 50 USD", ["50 usd", "per quarter"]) == 0.5
    assert key_fact_recall("anything", []) is None
    assert number_match("up to 500 USD", ["50 usd"]) == 0.0  # 500 is not 50
    assert number_match("between 20 and 30 days", ["20", "30 calendar days"]) == 1.0
    assert number_match("no numbers", ["per quarter"]) is None


def test_abstention_detection():
    assert is_abstention("I don't know. The knowledge base does not cover this.")
    assert is_abstention("I do not know")
    assert not is_abstention("Up to 50 USD")


def test_wrong_number_is_incorrect_even_with_high_token_overlap():
    resp = TargetResponse("Support agents may issue goodwill credits up to 500 USD per customer per quarter. [KB-05]", citations=["KB-05"])
    g = grade_qa(CASE, resp, KB)
    assert g["token_f1"] > 0.5
    assert g["verdict"] is False and "missing key facts" in g["reason"]


def test_correct_answer_passes_with_citations_and_faithfulness():
    resp = TargetResponse(KB["KB-05"]["text"] + " [KB-05]", citations=["KB-05"], retrieved_ids=["KB-05", "KB-01"])
    g = grade_qa(CASE, resp, KB)
    assert g["verdict"] is True
    assert g["citation_validity"] == 1.0 and g["citation_recall"] == 1.0 and g["faithfulness"] == 1.0
    assert g["retrieval_recall_at_k"] == 1.0 and g["retrieval_mrr"] == 1.0


def test_citation_checks():
    assert citation_metrics(TargetResponse("x", citations=["KB-99"]), KB, ["KB-05"]) == {
        "citation_present": 1.0,
        "citation_validity": 0.0,
        "citation_recall": 0.0,
    }
    assert citation_metrics(TargetResponse("x"), KB, ["KB-05"])["citation_present"] == 0.0
    # cited a real passage that was not retrieved -> invalid
    assert citation_metrics(TargetResponse("x", citations=["KB-01"], retrieved_ids=["KB-05"]), KB, ["KB-05"])["citation_validity"] == 0.0


def test_faithfulness_drops_for_unsupported_sentence():
    answer = "Support agents may issue goodwill credits up to 50 USD. Managers can approve unlimited cash refunds instantly."
    assert faithfulness(answer, ["KB-05"], KB) == 0.5
    assert faithfulness(answer, [], KB) == 0.0


def test_retrieval_metrics():
    assert retrieval_metrics(["KB-01", "KB-05"], ["KB-05"]) == {"retrieval_recall_at_k": 1.0, "retrieval_mrr": 0.5}
    assert retrieval_metrics(["KB-01"], ["KB-05"])["retrieval_mrr"] == 0.0


def test_errors_and_empty_output_are_never_correct():
    assert grade_qa(CASE, None, KB, error="TimeoutError")["verdict"] is False
    assert grade_qa(CASE, TargetResponse(""), KB)["verdict"] is False


def test_abstention_cases():
    unans = QACase("u", "stock ticker?", "I don't know.", [], [], False, "abstention")
    assert grade_qa(unans, TargetResponse("I don't know."), KB)["verdict"] is True
    assert grade_qa(unans, TargetResponse("It is ACME."), KB)["verdict"] is False
    assert grade_qa(CASE, TargetResponse("I don't know."), KB)["verdict"] is False


class FakeJudge:
    name = "fake"

    def __init__(self, reply):
        self.reply = reply

    def complete(self, system, user):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_llm_judge_used_when_available_and_falls_back_when_broken():
    paraphrase = TargetResponse("Fifty dollars a quarter is the cap. [KB-05]", citations=["KB-05"])
    assert grade_qa(CASE, paraphrase, KB)["verdict"] is False
    judged = grade_qa(CASE, paraphrase, KB, judge=FakeJudge("CORRECT"))
    assert judged["verdict"] is True and judged["graded_by"] == "llm_judge" and judged["deterministic_verdict"] is False
    broken = grade_qa(CASE, paraphrase, KB, judge=FakeJudge(RuntimeError("boom")))
    assert broken["verdict"] is False and broken["graded_by"].startswith("deterministic (judge failed")
    garbage = grade_qa(CASE, paraphrase, KB, judge=FakeJudge("maybe?"))
    assert garbage["graded_by"].startswith("deterministic (judge failed")
    assert grade_qa(CASE, None, KB, error="x", judge=FakeJudge("CORRECT"))["verdict"] is False


def test_classification_grader():
    case = ClassificationCase("c", "text", "misapplied_payment", "entity_mismatch")
    assert grade_classification(case, TargetResponse(label="misapplied_payment"))["verdict"] is True
    assert grade_classification(case, TargetResponse(label="duplicate_processing"))["verdict"] is False
    assert grade_classification(case, None, error="boom")["verdict"] is False
