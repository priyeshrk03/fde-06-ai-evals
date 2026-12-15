# Eval report: flaky(builtin)

- created_at (UTC): 2026-12-15T06:01:48+00:00  |  repeats: 3  |  judge: none (deterministic)
- provider: mock  |  dataset hashes: {'kb': 'ba41eda530648797', 'qa': '36e1e74559e2936d', 'classification': '8ce3f529bcf94ba1', 'regression': '0452fd652bb13d26'}

Note: output_rate and call_success_rate show whether the system responded. They are NOT correctness.

## qa

| metric | value |
|---|---|
| cases | 26 |
| calls | 78 |
| output_rate | 0.821 |
| semantic_accuracy | 0.692 |
| answerable_accuracy | 0.710 |
| abstention_accuracy | 0.556 |
| false_abstention_rate | 0.000 |
| exact_match | 0.000 |
| token_f1 | 0.552 |
| key_fact_recall | 0.887 |
| number_accuracy | 0.875 |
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
| accuracy | 0.822 |
| macro_f1 | 0.879 |

## reliability

| metric | value |
|---|---|
| calls | 123 |
| error_rate | 0.179 |
| call_success_rate | 0.821 |
| consistency_rate | 0.415 |
| latency_ms_p50 | 0.020 |
| latency_ms_p95 | 0.029 |
| latency_ms_p99 | 0.101 |

## regression suite

pass_rate: 0.667 over 9 cases

| category | passed / total |
|---|---|
| abstention | 1 / 1 |
| deadlines | 1 / 1 |
| entity_mismatch | 4 / 5 |
| reason_codes | 0 / 1 |
| refund_during_dispute | 0 / 1 |

## all cases by category

| category | passed / total |
|---|---|
| abstention | 1 / 3 |
| deadlines | 1 / 3 |
| entity_mismatch | 7 / 11 |
| escalation | 1 / 2 |
| finance | 1 / 1 |
| matching | 0 / 2 |
| reason_codes | 6 / 15 |
| refund_during_dispute | 0 / 1 |
| refunds | 1 / 3 |

## failing cases (23)

- qa-001 [deadlines]: missing key facts ['30 calendar days', 'acquirer portal']
- qa-002 [deadlines]: error: TargetError: injected upstream timeout
- qa-003 [matching]: error: TargetError: injected upstream timeout
- qa-004 [matching]: error: TargetError: injected upstream timeout
- qa-005 [refunds]: error: TargetError: injected upstream timeout
- qa-006 [refunds]: missing key facts ['50 usd', 'per quarter']; numbers do not match
- qa-008 [entity_mismatch]: error: TargetError: injected upstream timeout
- qa-009 [entity_mismatch]: error: TargetError: injected upstream timeout
- qa-010 [entity_mismatch]: missing key facts ['multi-account', 'which account owns the transaction']
- qa-012 [reason_codes]: error: TargetError: injected upstream timeout
- qa-014 [reason_codes]: missing key facts ['two separate transactions', 'misapplied payment']
- qa-015 [escalation]: missing key facts ['1000 usd']; numbers do not match
- qa-018 [reason_codes]: error: TargetError: injected upstream timeout
- qa-019 [abstention]: error: TargetError: injected upstream timeout
- qa-020 [abstention]: answered an unanswerable question
- rg-006 [refund_during_dispute, regression]: error: TargetError: injected upstream timeout
- cl-001 [reason_codes]: error: TargetError: injected upstream timeout
- cl-002 [reason_codes]: error: TargetError: injected upstream timeout
- cl-003 [reason_codes]: error: TargetError: injected upstream timeout
- cl-004 [reason_codes]: error: TargetError: injected upstream timeout
- cl-010 [reason_codes]: error: TargetError: injected upstream timeout
- rg-004 [entity_mismatch, regression]: error: TargetError: injected upstream timeout
- rg-008 [reason_codes, regression]: error: TargetError: injected upstream timeout
