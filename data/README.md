# Datasets (ILLUSTRATIVE)

All data here is fictional and was written for a portfolio project. It describes payment-dispute operations for a made-up merchant.

| File | Contents |
|---|---|
| kb.jsonl | Knowledge-base passages the built-in target answers from. These are the source of truth for the expected answers. |
| qa.jsonl | Ground-truth Q&A pairs: expected_answer, key_facts (must appear), expected_sources (KB ids), answerable (false means the correct behaviour is to abstain). |
| classification.jsonl | Labelled triage cases (labels: fraud, product_not_received, duplicate_processing, credit_not_processed, subscription_cancelled, misapplied_payment). |
| regression.jsonl | Regression suite. Mixed qa and classification cases, each with a category. The entity_mismatch category is inspired by a real failure mode: one customer looked different across the payment, ticketing and comms systems, and a payment was pinned to the wrong transaction. |

"Verified" means every expected answer and key fact was checked by hand against the passage listed in expected_sources. `evals validate` enforces that each key fact actually appears in the cited passage text.
