# fde-06-ai-evals: Evaluation framework for AI quality, reliability and regressions

> Part of **Priyesh Singh's Forward Deployed Engineer (FDE) learning portfolio**. This is **project 6 of 7**. Portfolio index: https://github.com/priyeshrk03/fde-portfolio

Scoped from the course: [Evals Workshop] Mastering AI Evaluation: From Playground to Production, AI Engineer (https://www.youtube.com/watch?v=9iN-cPnp7xg). I used the course only to decide the scope. None of its code is copied here.

`evals` is a small, dependency-light framework (runtime dependency: `httpx`). It runs a system under test against **verified ground-truth datasets**, grades **what the answers say** rather than whether a call returned, measures **reliability** over repeated runs, and **fails CI** when quality regresses against a saved baseline.

> **ILLUSTRATIVE DATA.** The knowledge base, Q&A pairs and triage cases in `data/` are fictional and describe payment-dispute operations for a made-up merchant.

## The problem

A dispute-operations assistant can look healthy (HTTP 200, fluent text, real-looking citations) while being wrong. In payment disputes, a wrong answer has a cost. The failure mode behind this project: **one customer looked different across the payment, ticketing and comms systems, so a payment was pinned to the wrong transaction.** A model or prompt change that quietly starts treating "charged twice on two accounts" as a duplicate charge would bring that bug back. The goal is to catch that kind of change before it ships:

- grade semantic correctness against verified answers, not "did it run";
- keep a **regression suite** of known-hard cases, tagged by category (including `entity_mismatch`), where one previously passing case that now fails blocks the release;
- measure reliability (errors, consistency across repeats, latency percentiles) separately from correctness.

## Architecture

```mermaid
flowchart LR
    subgraph Data [data/ ILLUSTRATIVE]
        KB[kb.jsonl<br/>source passages]
        QA[qa.jsonl<br/>verified Q&A + key facts]
        CL[classification.jsonl<br/>labelled triage]
        RG[regression.jsonl<br/>tagged categories]
    end
    Data --> V[validate<br/>schema, ids, labels,<br/>key facts present in source]
    V --> R[runner<br/>repeats N, timing,<br/>errors captured]
    subgraph Targets [system under test]
        B[builtin assistant<br/>mock or Claude/Gemini/OpenAI]
        D[builtin-degraded<br/>injected regression]
        W[confident-wrong]
        F[flaky wrapper]
        H[HTTP target<br/>e.g. project 4 /query]
    end
    R <--> Targets
    R --> G[graders<br/>exact, token F1, key facts, numbers,<br/>abstention, citations, faithfulness,<br/>retrieval, optional LLM judge]
    G --> A[aggregate<br/>quality, reliability, regression]
    A --> J[(run.json / run.md)]
    J --> C{compare vs baseline}
    BL[(baselines/builtin-mock.json)] --> C
    C -->|metric drop > threshold<br/>or regression case flips| FAIL[exit 1]
    C -->|otherwise| PASS[exit 0]
```

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pip install -e .

evals validate                                   # dataset checks
evals run --repeats 3 --out runs/builtin         # writes runs/builtin/run.json + run.md
evals compare --baseline baselines/builtin-mock.json --current runs/builtin/run.json
evals run --target builtin-degraded --baseline baselines/builtin-mock.json   # exits 1: regression caught
pytest -q
```

Options: `--target builtin|builtin-degraded|confident-wrong|flaky|http`, `--provider mock|anthropic|gemini|openai` (the system under test), `--judge none|anthropic|gemini|openai`, `--repeats N`, `--max-drop 0.02`, `--latency-tolerance 0.5` (opt-in, because latency is machine-dependent).

Evaluate another service over HTTP, for example the project 4 RAG app (QA cases only; classification is skipped):

```bash
evals run --target http --url http://localhost:8000/query --header "X-API-Key: demo-admin-key" --out runs/rag
```

(Project 4's corpus differs from `data/kb.jsonl`, so the citation and retrieval metrics against KB ids don't apply there. Key-fact grading still does. To evaluate it properly, you would add a dataset written against its corpus.)

## What is measured

| Area | Metrics |
|---|---|
| Semantic accuracy (QA) | **verdict**: an answerable case is correct only if it is not an abstention, *all* key facts are present, and every expected number appears. Unanswerable cases are correct only if the system abstains. Also reported: exact/normalised match, token F1, key-fact recall, number accuracy, false-abstention rate |
| Optional LLM-as-judge | `--judge` asks a model for CORRECT/INCORRECT against the reference. If it is missing, errors, or gives unparseable output, grading **falls back to the deterministic verdict**. Agreement with the deterministic grader is reported |
| Citations / faithfulness | citation present, validity (cited id exists *and* was retrieved), citation recall vs expected source, faithfulness (share of answer sentences whose content words are ≥70% found in the cited passages) |
| Retrieval | recall@k and MRR vs expected sources (when the target reports retrieved ids) |
| Classification | accuracy, per-label precision/recall/F1, macro-F1 |
| Reliability | error rate, call-success rate, consistency across repeats (same output *and* same verdict), latency p50/p95/p99 |
| Regression | pass rate per category. Comparison fails on a guarded-metric drop > `--max-drop` or **any** regression case that passed in the baseline and now fails |

**Output is never correctness.** Errors and empty answers always grade as incorrect. `output_rate` and `call_success_rate` are reported next to `semantic_accuracy`, so the gap between them stays visible.

## Measured results (local run, mock provider, Python 3.13)

All numbers below come from the commands shown, run on 2026-12-15 against the ILLUSTRATIVE datasets (26 QA cases including 7 regression QA cases; 17 classification cases including 3 regression cases). Full reports are in [`reports/`](reports/).

| Command | semantic_accuracy (QA) | output_rate | classification accuracy | regression pass rate | error rate | consistency | exit |
|---|---|---|---|---|---|---|---|
| `evals run --repeats 3` (builtin) | 0.962 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0 |
| `evals run --target confident-wrong` | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 | n/a | 0 |
| `evals run --target flaky --repeats 3` | 0.692 | 0.821 | 0.822 | 0.667 | 0.179 | 0.415 | 0 |
| `evals run --target builtin-degraded --repeats 3 --baseline baselines/builtin-mock.json` | 0.654 | 1.000 | 0.867 | 0.778 | 0.000 | 1.000 | **1** |

How to read these:
- **Builtin (mock):** this is a *reference implementation*, not evidence of AI quality. The expected answers were written from the same KB passages the mock returns verbatim, so high scores are expected. Its one genuine failure: `qa-020` ("Which pizza toppings does the finance team prefer?") was answered from the goodwill-credit passage instead of abstaining, because "finance team" matched lexically. That gives abstention accuracy 0.667, and the case is left in deliberately.
- **Confident-wrong:** it answered every question with well-formed, real citations (`output_rate` 1.000, `citation_validity` 1.000) and scored 0.000 semantic accuracy. This is the "it returned output" trap made measurable.
- **Flaky:** errors (17.9% of calls, seeded) and truncated answers are injected. Errors are never counted as correct, and consistency drops to 0.415.
- **Degraded:** a simulated prompt/model change. Answers keep only the first sentence, and triage ignores cross-account signals. The gate exits 1 and names the regression cases that flipped: `rg-002 [entity_mismatch]` (missing "which account owns the transaction") and `rg-004 [entity_mismatch]` (multi-account customer triaged as `duplicate_processing`).

No real LLM was evaluated. Running `--provider anthropic|gemini|openai` needs your own key, and no results for real models are claimed here.

Unit tests: `pytest -q` gives **42 passed** (local run). They cover grader correctness (normalisation, token F1 values, wrong numbers, abstention, citations, faithfulness, retrieval, judge fallback), a confident-wrong target and a parrot target that always return output but score below 0.2, detection of an injected regression (metric drops, a single case flip, latency opt-in, CLI exit codes), dataset validation (bad labels, duplicate ids, key facts not present in the cited source, invalid JSON), reliability (seeded flaky target), provider adapters (mocked HTTP), and the HTTP target against a project-4-style response.

## Design decisions

- **Key facts over string similarity.** Token F1 rewards wording overlap. A wrong number ("500 USD" vs "50 USD") can still score F1 > 0.5, and a test proves it. The verdict therefore requires every hand-verified key fact and number, and F1 is reported only as a diagnostic.
- **Datasets are verified mechanically.** `evals validate` rejects an answerable case if any key fact is missing from the text of its expected source passages, so the ground truth can't drift away from its source.
- **Regression cases are pass/fail, not averaged.** One entity-mismatch case flipping fails the gate even if aggregate metrics barely move.
- **The target's model is never silently swapped.** A missing API key for the system under test is an error (exit 2). For the *judge*, the fallback is to deterministic grading, and the report records which grader decided each case.
- **Latency gating is opt-in** because it depends on the machine. Quality gates are deterministic with the mock provider, so CI is stable.

## Limitations

- The datasets are small (14 passages, 26 QA, 17 classification cases) and written by me. They demonstrate the method; they say nothing statistically about any real system.
- Key-fact matching is lexical. A correct paraphrase with different words fails the deterministic grader. The optional LLM judge addresses this but brings its own bias, and it has not been exercised against a live model here.
- Faithfulness is a word-overlap heuristic, not entailment checking.
- The LLM adapters are tested only with mocked HTTP. Default model names may need updating.
- The consistency metric uses exact normalised-output equality. That is strict for real LLMs at temperature > 0.
- The baseline file contains latency values from the machine that produced it. Compare runs from similar machines if you enable `--latency-tolerance`.

## License

MIT, see [LICENSE](LICENSE).
