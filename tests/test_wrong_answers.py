"""A system that always returns output but gives wrong answers must score low on semantic accuracy."""

from evals.runner import run_suite
from evals.targets import ConfidentWrongAssistant, DisputeAssistant, TargetResponse


class ParrotTarget:
    """Returns fluent, non-empty output: it repeats the question. Never errors."""

    name = "parrot"
    supports_classification = True

    def answer(self, question):
        return TargetResponse(answer=f"Great question! {question}")

    def classify(self, text):
        return TargetResponse(label="fraud")


def test_confident_wrong_target_responds_every_time_but_scores_low(suite):
    m = run_suite(suite, ConfidentWrongAssistant(suite.kb))["metrics"]
    assert m["qa"]["output_rate"] == 1.0
    assert m["reliability"]["call_success_rate"] == 1.0
    assert m["qa"]["citation_validity"] == 1.0  # citations are well-formed and real...
    assert m["qa"]["semantic_accuracy"] < 0.2  # ...but the content is wrong
    assert m["classification"]["accuracy"] < 0.2
    assert m["regression"]["pass_rate"] < 0.2


def test_parrot_target_scores_low(suite):
    m = run_suite(suite, ParrotTarget())["metrics"]
    assert m["qa"]["output_rate"] == 1.0
    assert m["qa"]["semantic_accuracy"] < 0.2


def test_reference_assistant_scores_high(suite):
    m = run_suite(suite, DisputeAssistant(suite.kb))["metrics"]
    assert m["qa"]["semantic_accuracy"] > 0.8
