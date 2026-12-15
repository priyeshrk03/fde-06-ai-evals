import json

import httpx
import pytest

from evals.llm import AnthropicProvider, GeminiProvider, OpenAIProvider, ProviderError, get_provider
from evals.runner import percentile, run_suite
from evals.targets import DisputeAssistant, FlakyAssistant, HttpTarget


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([10, 20], 95) == pytest.approx(19.5)
    assert percentile([], 50) is None


def test_deterministic_target_is_fully_consistent(suite):
    m = run_suite(suite, DisputeAssistant(suite.kb), repeats=3)["metrics"]["reliability"]
    assert m["consistency_rate"] == 1.0 and m["error_rate"] == 0.0
    assert m["latency_ms_p50"] is not None and m["latency_ms_p95"] >= m["latency_ms_p50"]


def test_flaky_target_errors_are_counted_and_never_correct(suite):
    run = run_suite(suite, FlakyAssistant(DisputeAssistant(suite.kb), seed=1), repeats=3)
    m = run["metrics"]
    assert m["reliability"]["error_rate"] > 0
    assert m["reliability"]["consistency_rate"] < 1.0
    errored = [a for c in run["cases"] for a in c["attempts"] if a["error"]]
    assert errored and all(a["verdict"] is False for a in errored)


def test_missing_key_for_target_provider_is_an_error_not_a_silent_swap():
    assert get_provider("mock", env={}) is None
    with pytest.raises(ProviderError, match="OPENAI_API_KEY"):
        get_provider("openai", env={})
    with pytest.raises(ProviderError):
        get_provider("bogus", env={})


def _client(payload, seen):
    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    "cls,payload",
    [
        (AnthropicProvider, {"content": [{"text": "ok"}]}),
        (OpenAIProvider, {"choices": [{"message": {"content": "ok"}}]}),
        (GeminiProvider, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}),
    ],
)
def test_provider_adapters_parse_responses(cls, payload):
    seen = []
    assert cls(api_key="k", client=_client(payload, seen)).complete("sys", "user") == "ok"
    assert "sys" in seen[0].content.decode()


class FakeLLM:
    name = "fake"

    def complete(self, system, user):
        if "Classify" in system:
            return "Label: misapplied_payment"
        return "Flag the ticket as multi-account and confirm which account owns the transaction. [KB-07] [KB-99]"


def test_builtin_with_llm_provider_parses_citations_and_labels(suite):
    target = DisputeAssistant(suite.kb, provider=FakeLLM())
    resp = target.answer("Two customer ids share a card fingerprint. What first?")
    assert resp.citations == ["KB-07", "KB-99"]  # graders, not the target, judge citation validity
    assert target.classify("anything").label == "misapplied_payment"


def test_http_target_against_project4_style_api(suite):
    payload = {
        "answer": "Use the ARN, the amount and the transaction date. [SOP-001#1]",
        "citations": [{"chunk_id": "SOP-001#1", "doc_id": "SOP-001"}],
    }
    seen = []
    target = HttpTarget("http://rag.local/query", client=_client(payload, seen))
    resp = target.answer("How do I find the transaction?")
    assert resp.citations == ["SOP-001#1"]
    assert json.loads(seen[0].content) == {"question": "How do I find the transaction?"}
    run = run_suite(suite, target)
    assert run["metrics"]["classification"]["skipped"] == len(suite.classification)
    assert run["metrics"]["classification"]["accuracy"] is None
