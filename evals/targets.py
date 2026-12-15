"""Systems under test.

- builtin: ILLUSTRATIVE dispute Q&A / triage assistant (retrieval over kb.jsonl + mock or real LLM).
- builtin-degraded: the same assistant with an injected regression, used to demo regression detection.
- confident-wrong: always returns fluent, cited, non-empty output that is wrong. Shows that
  "the call succeeded" is not correctness.
- flaky: wraps builtin and injects seeded errors and truncated answers (reliability demo).
- http: any HTTP service that answers {"question": ...} with {"answer": ..., "citations": [...]}.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field

import httpx

from .datasets import LABELS
from .text import content_tokens

IDK = "I don't know. The knowledge base does not cover this."


@dataclass
class TargetResponse:
    answer: str = ""
    label: str | None = None
    citations: list[str] = field(default_factory=list)
    retrieved_ids: list[str] = field(default_factory=list)


class TargetError(RuntimeError):
    pass


QA_SYSTEM = (
    "You answer questions for payment-dispute operations staff using ONLY the passages provided. "
    "Cite passage ids in square brackets like [KB-01]. If the passages do not answer the question, reply "
    "exactly: " + IDK
)
CLS_SYSTEM = (
    "Classify the dispute description into exactly one label from: "
    + ", ".join(LABELS)
    + ". Use misapplied_payment when a payment was applied to the wrong transaction or customer, including "
    "when one customer appears under two accounts. Reply with the label only."
)


class DisputeAssistant:
    name = "builtin"
    supports_classification = True

    def __init__(self, kb: dict[str, dict], provider=None, top_k: int = 3, min_coverage: float = 0.34) -> None:
        self.kb = kb
        self.provider = provider
        self.top_k = top_k
        self.min_coverage = min_coverage
        self.doc_tokens = {k: Counter(content_tokens(d["title"] + " " + d["text"])) for k, d in kb.items()}
        df = Counter(t for c in self.doc_tokens.values() for t in c)
        n = len(kb)
        self.idf = {t: math.log((n + 1) / (d + 0.5)) for t, d in df.items()}

    def retrieve(self, question: str) -> list[str]:
        q = set(content_tokens(question))
        if not q:
            return []
        scored = []
        for kid, toks in self.doc_tokens.items():
            matched = q.intersection(toks)
            if len(matched) / len(q) < self.min_coverage:
                continue
            scored.append((sum(self.idf[t] for t in matched), kid))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [kid for _, kid in scored[: self.top_k]]

    def _mock_answer(self, retrieved: list[str]) -> str:
        top = retrieved[0]
        return f"{self.kb[top]['text']} [{top}]"

    def answer(self, question: str) -> TargetResponse:
        retrieved = self.retrieve(question)
        if not retrieved:
            return TargetResponse(answer=IDK, retrieved_ids=[])
        if self.provider is None:
            text = self._mock_answer(retrieved)
        else:
            passages = "\n".join(f"[{k}] {self.kb[k]['text']}" for k in retrieved)
            text = self.provider.complete(QA_SYSTEM, f"Passages:\n{passages}\n\nQuestion: {question}")
        cited = list(dict.fromkeys(re.findall(r"\[(KB-\d+)\]", text)))
        return TargetResponse(answer=text, citations=cited, retrieved_ids=retrieved)

    def _mock_classify(self, text: str) -> str:
        t = text.lower()
        twice = any(w in t for w in ("twice", "two charges", "identical charges", "double"))
        cross_account = any(
            w in t for w in ("different customer account", "two different customer", "different email", "new account", "old account")
        )
        if any(w in t for w in ("wrong invoice", "wrong transaction", "allocated to", "applied to the wrong", "different customer")):
            return "misapplied_payment"
        if twice and cross_account:
            return "misapplied_payment"
        if twice:
            return "duplicate_processing"
        if "cancel" in t:
            return "subscription_cancelled"
        if ("refund" in t or "credit" in t) and any(w in t for w in ("never", "not issued", "not been")):
            return "credit_not_processed"
        if any(w in t for w in ("never delivered", "not delivered", "never received", "tracking")):
            return "product_not_received"
        if any(w in t for w in ("never made", "unauthori", "stolen", "recognise", "recognize")):
            return "fraud"
        return "unknown"

    def classify(self, text: str) -> TargetResponse:
        if self.provider is None:
            return TargetResponse(label=self._mock_classify(text))
        raw = self.provider.complete(CLS_SYSTEM, text).strip().lower()
        label = next((lab for lab in LABELS if lab in raw), raw)
        return TargetResponse(label=label)


class DegradedAssistant(DisputeAssistant):
    """Injected regression (for demos/tests): answers keep only the first sentence, and triage
    ignores cross-account signals, so multi-account customers look like duplicate charges."""

    name = "builtin-degraded"

    def _mock_answer(self, retrieved: list[str]) -> str:
        top = retrieved[0]
        return f"{self.kb[top]['text'].split('. ')[0].rstrip('.')}. [{top}]"

    def _mock_classify(self, text: str) -> str:
        t = text.lower()
        if any(w in t for w in ("twice", "two charges", "identical charges", "double")):
            return "duplicate_processing"
        return super()._mock_classify(text)


class ConfidentWrongAssistant(DisputeAssistant):
    """Always answers, always cites, never errors, and is wrong: it answers from an unrelated passage."""

    name = "confident-wrong"

    def answer(self, question: str) -> TargetResponse:
        retrieved = self.retrieve(question)
        ids = sorted(self.kb)
        anchor = retrieved[0] if retrieved else ids[0]
        wrong = ids[(ids.index(anchor) + len(ids) // 2) % len(ids)]
        return TargetResponse(answer=f"{self.kb[wrong]['text']} [{wrong}]", citations=[wrong], retrieved_ids=[wrong])

    def classify(self, text: str) -> TargetResponse:
        right = self._mock_classify(text)
        idx = LABELS.index(right) if right in LABELS else 0
        return TargetResponse(label=LABELS[(idx + 1) % len(LABELS)])


class FlakyAssistant:
    """Wraps a target and injects seeded failures: errors and truncated answers."""

    supports_classification = True

    def __init__(self, inner: DisputeAssistant, error_rate: float = 0.15, garble_rate: float = 0.15, seed: int = 7):
        self.inner, self.error_rate, self.garble_rate = inner, error_rate, garble_rate
        self.rng = random.Random(seed)
        self.name = f"flaky({inner.name})"

    def _roll(self) -> str:
        x = self.rng.random()
        return "error" if x < self.error_rate else "garble" if x < self.error_rate + self.garble_rate else "ok"

    def answer(self, question: str) -> TargetResponse:
        roll = self._roll()
        if roll == "error":
            raise TargetError("injected upstream timeout")
        resp = self.inner.answer(question)
        if roll == "garble":
            resp.answer = resp.answer[: max(10, len(resp.answer) // 3)]
        return resp

    def classify(self, text: str) -> TargetResponse:
        if self._roll() == "error":
            raise TargetError("injected upstream timeout")
        return self.inner.classify(text)


class HttpTarget:
    """POSTs {question_field: question} as JSON. Citations may be strings or objects with chunk_id/id."""

    supports_classification = False

    def __init__(
        self,
        url: str,
        headers: dict | None = None,
        question_field: str = "question",
        timeout: float = 30,
        client: httpx.Client | None = None,
    ):
        self.url, self.question_field = url, question_field
        self.client = client or httpx.Client(timeout=timeout, headers=headers or {})
        self.name = f"http({url})"

    def answer(self, question: str) -> TargetResponse:
        r = self.client.post(self.url, json={self.question_field: question})
        r.raise_for_status()
        data = r.json()
        cites = [c if isinstance(c, str) else c.get("chunk_id") or c.get("id") for c in data.get("citations", [])]
        return TargetResponse(
            answer=data.get("answer", ""),
            citations=[c for c in cites if c],
            retrieved_ids=list(data.get("retrieved_ids", [])),
        )

    def classify(self, text: str) -> TargetResponse:
        raise TargetError("http target does not support classification")


def build_target(kind: str, kb: dict[str, dict], provider=None, url: str | None = None, headers=None, seed: int = 7):
    if kind == "builtin":
        return DisputeAssistant(kb, provider)
    if kind == "builtin-degraded":
        return DegradedAssistant(kb, provider)
    if kind == "confident-wrong":
        return ConfidentWrongAssistant(kb, provider)
    if kind == "flaky":
        return FlakyAssistant(DisputeAssistant(kb, provider), seed=seed)
    if kind == "http":
        if not url:
            raise ValueError("--url is required for the http target")
        return HttpTarget(url, headers)
    raise ValueError(f"unknown target {kind!r}")
