# Regression check: FAIL

baseline: builtin  ->  current: builtin-degraded  (max allowed drop 0.02)

| metric | baseline | current | delta | regressed |
|---|---|---|---|---|
| qa.semantic_accuracy | 0.962 | 0.654 | -0.308 | YES |
| qa.answerable_accuracy | 1.000 | 0.652 | -0.348 | YES |
| qa.abstention_accuracy | 0.667 | 0.667 | +0.000 |  |
| qa.key_fact_recall | 1.000 | 0.790 | -0.210 | YES |
| qa.token_f1 | 0.620 | 0.512 | -0.108 | YES |
| qa.number_accuracy | 1.000 | 1.000 | +0.000 |  |
| qa.citation_validity | 1.000 | 1.000 | +0.000 |  |
| qa.faithfulness | 1.000 | 1.000 | +0.000 |  |
| qa.retrieval_recall_at_k | 1.000 | 1.000 | +0.000 |  |
| classification.accuracy | 1.000 | 0.867 | -0.133 | YES |
| classification.macro_f1 | 1.000 | 0.903 | -0.097 | YES |
| regression.pass_rate | 1.000 | 0.778 | -0.222 | YES |
| reliability.error_rate | 0.000 | 0.000 | +0.000 |  |
| reliability.consistency_rate | 1.000 | 1.000 | +0.000 |  |

## regression-suite cases that passed in baseline and now fail (2)

- rg-002 [entity_mismatch]: missing key facts ['which account owns the transaction']
- rg-004 [entity_mismatch]: predicted duplicate_processing, expected misapplied_payment
