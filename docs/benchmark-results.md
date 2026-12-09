# Phase 7 — Synthetic benchmark results

**Evidence commit:** d58d282eca854abfe12cc5c48a6cc8192fab8375  
**CI run:** https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48140010608  
**Executed at:** 2026-12-08 19:16:29 UTC  
**Runtime:** Python 3.12.16

## Retrieval benchmark

| Field | Value |
|---|---|
| Benchmark | synthetic_saas_hybrid_retrieval_v1 |
| Dataset | backend/eval/retrieval_golden.json |
| Cases | 125 |
| Corpus | 10 fictional SaaS documents |
| Retrieval method | Repository hybrid_search implementation over a lexical-only fixture |
| Embeddings | Not configured for this benchmark |
| Recall@5 | 0.9920 |
| MRR@5 | 0.9093 |
| nDCG@5 | 0.9305 |

This is a reproducible lexical retrieval baseline. It is not a measurement of configured PostgreSQL dense-vector retrieval, embedding quality, reranker lift, or production retrieval performance.

## Answer-grounding regression benchmark

| Field | Value |
|---|---|
| Benchmark | synthetic_answer_grounding_v1 |
| Dataset version | answer-grounding-v1 |
| Cases | 8 |
| Evaluator | evaluate_claim_support |
| Method | lexical_overlap_heuristic |
| Minimum token coverage | 0.2 |
| Correct cases | 8/8 |
| Fixture accuracy | 100% |
| Supported-case acceptance | 100% |
| Unsupported-case rejection | 100% |

This small deterministic fixture verifies that selected synthetic claims overlap with their cited evidence and that unsupported/empty-evidence cases are rejected. It does not establish semantic entailment, factual faithfulness, or human-reviewed answer quality.

## Model and cost metadata

No hosted model or embedding provider was configured for these synthetic benchmark runs. Model name, prompt version, live token usage and provider cost therefore do not apply. Production cost estimates require current provider pricing rates to be configured explicitly.

## Reproduction

From the backend directory:

```bash
python eval/run_retrieval_benchmark.py
python eval/run_quality_benchmark.py
pytest -q
```

The CI workflow runs both benchmark commands after the backend test suite. Treat their output as synthetic regression evidence, not a production SLA or accuracy guarantee.


## Remediation branch evaluation additions (not yet measured)

The remediation branch adds:

- backend/eval/run_configured_retrieval_benchmark.py — configured PostgreSQL + pgvector sparse/dense/hybrid comparison, each with and without cross-encoder reranking.
- backend/eval/run_semantic_faithfulness.py — local NLI cross-encoder evaluation against a synthetic claim/evidence golden set.
- backend/app/knowledge/semantic_evaluation.py — claim-level entailment/contradiction probability scoring.

**No configured dense retrieval, reranker-lift or NLI benchmark result is published yet.** These runners require local model/provider configuration. Do not treat the existing lexical baseline or synthetic NLI fixture as measured production faithfulness. See docs/evaluation-plan.md for setup and limitations.


## Semantic claim-faithfulness NLI benchmark

**CI run:** https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48292659221  
**Model:** cross-encoder/nli-deberta-v3-base  
**Dataset:** backend/eval/answer_faithfulness_golden.json  
**Cases:** 12 synthetic claim/evidence examples

| Metric | Result |
|---|---:|
| Accuracy | 100% (12/12) |
| False acceptance rate | 0% |
| Minimum accuracy gate | 80% |
| Maximum false acceptance gate | 20% |
| Gate | PASS |

This is a small synthetic benchmark, not human-reviewed domain evidence. It validates that the NLI model and evaluator can distinguish these curated supported/unsupported examples; it does not prove production answer faithfulness or generalize to real customer questions. Expand and human-adjudicate the dataset before treating these thresholds as a release-quality guarantee.


## PostgreSQL retrieval-mode integration

**CI run:** https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48293453644  
**Result:** 10 PostgreSQL/RLS integration tests passed.

The persistence integration test now exercises sparse-only, dense-only and hybrid PostgreSQL/pgvector search independently. It uses a deterministic 1536-dimensional test embedder to validate SQL mode selection, vector persistence and ranking metadata. This validates the database retrieval mechanics, not the semantic quality of a real embedding provider. The configured benchmark runner remains required for provider-specific Recall@5/MRR@5/nDCG@5 and reranker-lift measurements.


## Cross-encoder reranker smoke benchmark

**CI run:** https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48293554563  
**Model:** cross-encoder/ms-marco-MiniLM-L-6-v2  
**Query:** "How do I configure SSO for my workspace?"  
**Top result:** sso-guide (rerank score 5.6905), ahead of billing-guide and export-guide (both approximately -11.31).

The real cross-encoder loaded and ranked the relevant synthetic SSO document first. This is a smoke test, not a measurement of reranker lift across the complete 125-query retrieval benchmark.
