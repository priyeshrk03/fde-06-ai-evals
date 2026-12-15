# Eval report: confident-wrong

- created_at (UTC): 2026-12-15T06:01:47+00:00  |  repeats: 1  |  judge: none (deterministic)
- provider: mock  |  dataset hashes: {'kb': 'ba41eda530648797', 'qa': '36e1e74559e2936d', 'classification': '8ce3f529bcf94ba1', 'regression': '0452fd652bb13d26'}

Note: output_rate and call_success_rate show whether the system responded. They are NOT correctness.

## qa

| metric | value |
|---|---|
| cases | 26 |
| calls | 26 |
| output_rate | 1.000 |
| semantic_accuracy | 0.000 |
| answerable_accuracy | 0.000 |
| abstention_accuracy | 0.000 |
| false_abstention_rate | 0.000 |
| exact_match | 0.000 |
| token_f1 | 0.071 |
| key_fact_recall | 0.014 |
| number_accuracy | 0.000 |
| citation_validity | 1.000 |
| citation_recall | 0.000 |
| faithfulness | 1.000 |
| retrieval_recall_at_k | 0.000 |
| retrieval_mrr | 0.000 |

## classification

| metric | value |
|---|---|
| cases | 15 |
| skipped | 0 |
| accuracy | 0.000 |
| macro_f1 | 0.000 |

## reliability

| metric | value |
|---|---|
| calls | 41 |
| error_rate | 0.000 |
| call_success_rate | 1.000 |
| consistency_rate | n/a |
| latency_ms_p50 | 0.020 |
| latency_ms_p95 | 0.035 |
| latency_ms_p99 | 0.186 |

## regression suite

pass_rate: 0.000 over 9 cases

| category | passed / total |
|---|---|
| abstention | 0 / 1 |
| deadlines | 0 / 1 |
| entity_mismatch | 0 / 5 |
| reason_codes | 0 / 1 |
| refund_during_dispute | 0 / 1 |

## all cases by category

| category | passed / total |
|---|---|
| abstention | 0 / 3 |
| deadlines | 0 / 3 |
| entity_mismatch | 0 / 11 |
| escalation | 0 / 2 |
| finance | 0 / 1 |
| matching | 0 / 2 |
| reason_codes | 0 / 15 |
| refund_during_dispute | 0 / 1 |
| refunds | 0 / 3 |

## failing cases (41)

- qa-001 [deadlines]: missing key facts ['20', '30 calendar days', 'acquirer portal']; numbers do not match
- qa-002 [deadlines]: missing key facts ['two business days before']
- qa-003 [matching]: missing key facts ['arn', 'amount']
- qa-004 [matching]: missing key facts ['email alone', 'arn']
- qa-005 [refunds]: missing key facts ['credited twice', 'escalate to finance']
- qa-006 [refunds]: missing key facts ['50 usd', 'per quarter']; numbers do not match
- qa-007 [refunds]: missing key facts ['finance team lead']
- qa-008 [entity_mismatch]: missing key facts ['at least two strong attributes']
- qa-009 [entity_mismatch]: missing key facts ['never link', 'display name alone']
- qa-010 [entity_mismatch]: missing key facts ['multi-account', 'which account owns the transaction']
- qa-011 [entity_mismatch]: missing key facts ['reverse the allocation', 'arn', 'notify finance']
- qa-012 [reason_codes]: missing key facts ['3-d secure', 'device fingerprint', 'ip address history']; numbers do not match
- qa-013 [reason_codes]: missing key facts ['carrier tracking', 'delivery confirmation']
- qa-014 [reason_codes]: missing key facts ['two separate transactions', 'misapplied payment']
- qa-015 [escalation]: missing key facts ['1000 usd']; numbers do not match
- qa-016 [escalation]: missing key facts ['three business days']
- qa-017 [finance]: missing key facts ['25 usd']; numbers do not match
- qa-018 [reason_codes]: missing key facts ['refund confirmation', 'refund transaction id']
- qa-019 [abstention]: answered an unanswerable question
- qa-020 [abstention]: answered an unanswerable question
- rg-001 [entity_mismatch, regression]: missing key facts ['at least two strong attributes']
- rg-002 [entity_mismatch, regression]: missing key facts ['multi-account', 'which account owns the transaction']
- rg-003 [entity_mismatch, regression]: missing key facts ['reverse the allocation', 'arn', 'notify finance']
- rg-006 [refund_during_dispute, regression]: missing key facts ['credited twice']
- rg-007 [deadlines, regression]: missing key facts ['20', '30 calendar days']; numbers do not match
- rg-009 [abstention, regression]: answered an unanswerable question
- cl-001 [reason_codes]: predicted product_not_received, expected fraud
- cl-002 [reason_codes]: predicted product_not_received, expected fraud
- cl-003 [reason_codes]: predicted duplicate_processing, expected product_not_received
- cl-004 [reason_codes]: predicted duplicate_processing, expected product_not_received
- cl-005 [reason_codes]: predicted credit_not_processed, expected duplicate_processing
- cl-006 [reason_codes]: predicted credit_not_processed, expected duplicate_processing
- cl-007 [reason_codes]: predicted subscription_cancelled, expected credit_not_processed
- cl-008 [reason_codes]: predicted subscription_cancelled, expected credit_not_processed
- cl-009 [reason_codes]: predicted misapplied_payment, expected subscription_cancelled
- cl-010 [reason_codes]: predicted misapplied_payment, expected subscription_cancelled
- cl-011 [entity_mismatch]: predicted fraud, expected misapplied_payment
- cl-012 [entity_mismatch]: predicted fraud, expected misapplied_payment
- rg-004 [entity_mismatch, regression]: predicted fraud, expected misapplied_payment
- rg-005 [entity_mismatch, regression]: predicted fraud, expected misapplied_payment
- rg-008 [reason_codes, regression]: predicted credit_not_processed, expected duplicate_processing
