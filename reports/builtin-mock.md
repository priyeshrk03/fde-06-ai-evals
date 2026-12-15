# Eval report: builtin

- created_at (UTC): 2026-12-15T06:01:47+00:00  |  repeats: 3  |  judge: none (deterministic)
- provider: mock  |  dataset hashes: {'kb': 'ba41eda530648797', 'qa': '36e1e74559e2936d', 'classification': '8ce3f529bcf94ba1', 'regression': '0452fd652bb13d26'}

Note: output_rate and call_success_rate show whether the system responded. They are NOT correctness.

## qa

| metric | value |
|---|---|
| cases | 26 |
| calls | 78 |
| output_rate | 1.000 |
| semantic_accuracy | 0.962 |
| answerable_accuracy | 1.000 |
| abstention_accuracy | 0.667 |
| false_abstention_rate | 0.000 |
| exact_match | 0.000 |
| token_f1 | 0.620 |
| key_fact_recall | 1.000 |
| number_accuracy | 1.000 |
| citation_validity | 1.000 |
| citation_recall | 1.000 |
| faithfulness | 1.000 |
| retrieval_recall_at_k | 1.000 |
| retrieval_mrr | 1.000 |

## classification

| metric | value |
|---|---|
| cases | 15 |
| skipped | 0 |
| accuracy | 1.000 |
| macro_f1 | 1.000 |

## reliability

| metric | value |
|---|---|
| calls | 123 |
| error_rate | 0.000 |
| call_success_rate | 1.000 |
| consistency_rate | 1.000 |
| latency_ms_p50 | 0.018 |
| latency_ms_p95 | 0.028 |
| latency_ms_p99 | 0.098 |

## regression suite

pass_rate: 1.000 over 9 cases

| category | passed / total |
|---|---|
| abstention | 1 / 1 |
| deadlines | 1 / 1 |
| entity_mismatch | 5 / 5 |
| reason_codes | 1 / 1 |
| refund_during_dispute | 1 / 1 |

## all cases by category

| category | passed / total |
|---|---|
| abstention | 2 / 3 |
| deadlines | 3 / 3 |
| entity_mismatch | 11 / 11 |
| escalation | 2 / 2 |
| finance | 1 / 1 |
| matching | 2 / 2 |
| reason_codes | 15 / 15 |
| refund_during_dispute | 1 / 1 |
| refunds | 3 / 3 |

## failing cases (1)

- qa-020 [abstention]: answered an unanswerable question
