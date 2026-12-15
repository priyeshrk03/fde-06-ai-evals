"""Graders. A response is correct only if its CONTENT matches the ground truth.
Returning output, a 200 status or a well-formed citation never counts as correctness by itself."""

from __future__ import annotations

from collections import Counter

from .datasets import ClassificationCase, QACase
from .targets import TargetResponse
from .text import content_tokens, normalize, numbers, split_sentences, tokens

ABSTAIN_MARKERS = ("i don t know", "i do not know", "knowledge base does not cover", "cannot find")


def is_abstention(answer: str) -> bool:
    n = normalize(answer)
    return any(m in n for m in ABSTAIN_MARKERS)


def exact_match(pred: str, gold: str) -> float:
    return float(normalize(pred) == normalize(gold))


def token_f1(pred: str, gold: str) -> float:
    p, g = tokens(pred), tokens(gold)
    if not p or not g:
        return float(p == g)
    common = sum((Counter(p) & Counter(g)).values())
    if common == 0:
        return 0.0
    precision, recall = common / len(p), common / len(g)
    return 2 * precision * recall / (precision + recall)


def fact_present(answer: str, fact: str) -> bool:
    a, f = normalize(answer), normalize(fact)
    return f in a or set(f.split()) <= set(a.split())


def key_fact_recall(answer: str, facts: list[str]) -> float | None:
    if not facts:
        return None
    return sum(fact_present(answer, f) for f in facts) / len(facts)


def number_match(answer: str, facts: list[str]) -> float | None:
    """1.0 if every number in the key facts appears in the answer, else 0.0; None if no numbers expected."""
    expected = set().union(*(numbers(f) for f in facts)) if facts else set()
    if not expected:
        return None
    return float(expected <= numbers(answer))


def citation_metrics(resp: TargetResponse, kb: dict, expected_sources: list[str]) -> dict:
    if not resp.citations:
        return {"citation_present": 0.0, "citation_validity": None, "citation_recall": 0.0 if expected_sources else None}
    known = [c for c in resp.citations if c in kb and (not resp.retrieved_ids or c in resp.retrieved_ids)]
    return {
        "citation_present": 1.0,
        "citation_validity": len(known) / len(resp.citations),
        "citation_recall": float(bool(set(resp.citations) & set(expected_sources))) if expected_sources else None,
    }


def faithfulness(answer: str, citations: list[str], kb: dict, threshold: float = 0.7) -> float | None:
    """Share of answer sentences whose content words are mostly found in the cited passages."""
    sentences = [s for s in split_sentences(answer) if content_tokens(s)]
    if not sentences:
        return None
    source = set(content_tokens(" ".join(kb[c]["text"] for c in citations if c in kb)))
    if not source:
        return 0.0
    supported = 0
    for s in sentences:
        toks = content_tokens(s)
        supported += sum(t in source for t in toks) / len(toks) >= threshold
    return supported / len(sentences)


def retrieval_metrics(retrieved: list[str], expected: list[str], k: int = 3) -> dict:
    if not expected:
        return {"retrieval_recall_at_k": None, "retrieval_mrr": None}
    top = retrieved[:k]
    rr = next((1 / (i + 1) for i, r in enumerate(retrieved) if r in expected), 0.0)
    return {"retrieval_recall_at_k": len(set(top) & set(expected)) / len(expected), "retrieval_mrr": rr}


JUDGE_SYSTEM = (
    "You grade answers against a verified reference answer. Reply with exactly CORRECT if the candidate "
    "states the same facts as the reference (wording may differ) and contradicts nothing, otherwise INCORRECT."
)


def llm_judge(judge, case: QACase, answer: str) -> bool:
    raw = judge.complete(
        JUDGE_SYSTEM,
        f"Question: {case.question}\nReference: {case.expected_answer}\nKey facts: {case.key_facts}\nCandidate: {answer}",
    )
    verdict = raw.strip().upper()
    if verdict.startswith("CORRECT"):
        return True
    if verdict.startswith("INCORRECT"):
        return False
    raise ValueError(f"unparseable judge output: {raw[:80]!r}")


def grade_qa(case: QACase, resp: TargetResponse | None, kb: dict, error: str | None = None, judge=None, k: int = 3) -> dict:
    out: dict = {"error": error, "has_output": bool(resp and resp.answer.strip()) and error is None}
    if error or resp is None:
        out.update(verdict=False, reason=f"error: {error}", graded_by="deterministic")
        return out
    answer = resp.answer
    abstained = is_abstention(answer)
    out.update(
        abstained=abstained,
        exact_match=exact_match(answer, case.expected_answer),
        token_f1=token_f1(answer, case.expected_answer),
        **retrieval_metrics(resp.retrieved_ids, case.expected_sources, k),
    )
    if not case.answerable:
        out.update(verdict=abstained, reason="abstained as expected" if abstained else "answered an unanswerable question")
        out["graded_by"] = "deterministic"
        return out
    kfr, num = key_fact_recall(answer, case.key_facts), number_match(answer, case.key_facts)
    out.update(key_fact_recall=kfr, number_match=num, **citation_metrics(resp, kb, case.expected_sources))
    out["faithfulness"] = None if abstained else faithfulness(answer, resp.citations, kb)
    deterministic = (not abstained) and kfr == 1.0 and num in (None, 1.0)
    if abstained:
        reason = "abstained on an answerable question"
    elif deterministic:
        reason = "all key facts present"
    else:
        missing = [f for f in case.key_facts if not fact_present(answer, f)]
        reason = f"missing key facts {missing}" + ("; numbers do not match" if num == 0.0 else "")
    out.update(deterministic_verdict=deterministic, verdict=deterministic, reason=reason, graded_by="deterministic")
    if judge is not None and not abstained:
        try:
            jv = llm_judge(judge, case, answer)
            out.update(verdict=jv, judge_verdict=jv, graded_by="llm_judge")
        except Exception as exc:  # judge problems must never break or bias a run
            out["graded_by"] = f"deterministic (judge failed: {type(exc).__name__})"
    return out


def grade_classification(case: ClassificationCase, resp: TargetResponse | None, error: str | None = None) -> dict:
    predicted = resp.label if resp and error is None else None
    return {
        "error": error,
        "has_output": predicted is not None,
        "predicted": predicted,
        "verdict": predicted == case.label,
        "reason": f"error: {error}" if error else f"predicted {predicted}, expected {case.label}",
        "graded_by": "deterministic",
    }
