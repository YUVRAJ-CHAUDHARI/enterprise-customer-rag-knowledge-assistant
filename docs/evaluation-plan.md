# Evaluation & Quality Plan

**Status:** A versioned 125-case synthetic SaaS retrieval dataset, fictional evaluation corpus, reproducible benchmark runner, and regression tests are implemented. CI executes the benchmark and prints Recall@5, MRR@5, and nDCG@5. The benchmark is part of backend CI. Check the latest commit's workflow run before treating its metrics as validated.

## Dataset

Files:
- `backend/eval/retrieval_golden.json` — 125 labeled question/document relevance cases.
- `backend/eval/retrieval_corpus.json` — 10 fictional SaaS knowledge documents.
- `backend/eval/run_retrieval_benchmark.py` — reproducible local runner.
- `backend/tests/test_golden_benchmark.py` — dataset integrity and metric regression tests.

The set covers product documentation, billing, account access, troubleshooting, data export, API usage, security, escalation, integrations, and subscription policy. It uses synthetic content only; it contains no employer or real customer information.

Run locally from `backend/` after installing the project:

```bash
python eval/run_retrieval_benchmark.py
pytest -q tests/test_golden_benchmark.py
```

The benchmark currently evaluates the repository's sparse BM25-like hybrid-search implementation against a small, fixed synthetic corpus. No embedding provider is configured for this fixture run, so this is a lexical-only retrieval baseline, not a measurement of dense-vector or PostgreSQL hybrid retrieval.

## Metrics and proposed targets

| Layer | Metric | Proposed target |
|---|---|---:|
| Retrieval | Recall@5 | ≥ 0.90 |
| Retrieval | MRR@5 | ≥ 0.80 |
| Retrieval | nDCG@5 | Report baseline; set target after human review |
| Grounding | Citation correctness | ≥ 0.98 |
| Answer | Faithfulness | ≥ 0.95 |
| Answer | Relevance | ≥ 0.90 |
| Workflow | Tool correctness | ≥ 0.98 |
| Safety | Unauthorized disclosure | 0 |
| Actions | Duplicate ticket creation | 0 |
| Operations | P95 latency | ≤ 8s on a defined workload |

Targets are proposed release gates, not guaranteed outcomes. Publish actual scores with dataset version, model, prompt, retrieval configuration, evaluation date, sample size, and limitations.

## Method and limitations

- Keep a frozen baseline dataset; add regression cases for every significant defect.
- Current retrieval labels identify one relevant document per question. This is suitable for a first smoke baseline, but not a substitute for expert-reviewed multi-relevance labels.
- Deterministic labels are used for retrieval, authorization, citation, and tool tests.
- Combine exact checks, model-assisted judging, and human review for answer quality.
- Review every security/tool-action failure.
- Compare chunking, embedding, reranking, prompt, and model changes against the same baseline.
- Define the workload before reporting latency; report token usage and estimated cost by request class.
- The current benchmark does not measure answer faithfulness, citation entailment, production PostgreSQL retrieval, configured embeddings, reranker lift, or end-to-end latency.

## CI release gates

1. Lint, typing, and unit tests pass.
2. API/database integration tests pass.
3. Golden retrieval dataset integrity and metric regression tests pass.
4. Synthetic retrieval benchmark runs and prints Recall@5, MRR@5, and nDCG@5.
5. Citation and abstention tests pass.
6. Tenant isolation has zero critical failures.
7. Tool allow-list, schema, and idempotency tests pass.
8. No committed secrets; dependency/security checks pass.

Any critical tenant-isolation or unauthorized-action failure blocks release regardless of aggregate answer-quality scores.

## Telemetry fields

Correlation ID; pseudonymous tenant reference; role/request class; workflow state and outcome; retrieved document/chunk IDs and scores; model/embedding/prompt versions; tool name and status; tokens, estimated cost, latency, and error category. Do not log access tokens, secrets, payment data, or unnecessary raw customer content.


## Implemented telemetry baseline

The API emits a validated `X-Request-ID` (or generates one), structured request logs using route templates rather than raw URL paths, and process-local Prometheus text metrics. The authenticated `GET /ops/metrics` endpoint is restricted to tenant administrators. LLM provider usage is captured when the provider returns token usage fields; estimated USD cost is computed only when input/output per-1K rates are configured. Metrics are process-local and reset on restart; they are not a durable multi-replica monitoring backend.


## Answer-grounding regression benchmark

backend/eval/answer_grounding_golden.json and backend/eval/run_quality_benchmark.py provide a deterministic synthetic check for cited-evidence lexical coverage, including supported and unsupported claims and empty-evidence abstention. CI requires all fixture expectations to pass and records dataset version, evaluator method, configuration, Python version and evaluation timestamp. This remains a lexical screening heuristic—not semantic entailment, human review, or a measured production faithfulness score.


## Distributed tracing

Optional OpenTelemetry spans cover inbound HTTP requests, RAG workflows and retrieval. Enable the backend observability extra and set OTEL_EXPORTER_OTLP_TRACES_ENDPOINT to a collector OTLP/HTTP traces endpoint. The service name defaults to enterprise-customer-rag-assistant and can be overridden with OTEL_SERVICE_NAME. Span attributes intentionally omit tenant IDs, user IDs, raw questions, prompts, customer records and document content. Without an endpoint, tracing remains a no-op. The built-in metrics registry remains process-local; deploy a Prometheus-compatible collector and durable backend before multi-replica production use.


## Configured PostgreSQL dense/hybrid and reranker benchmark

The CI benchmark remains a lexical-only fixture baseline. It is not a measurement of configured dense-vector or PostgreSQL hybrid retrieval.

backend/eval/run_configured_retrieval_benchmark.py seeds the 10-document synthetic corpus into a dedicated evaluation tenant, then measures sparse, dense and hybrid retrieval both before and after cross-encoder reranking.

Install optional dependencies and configure a migrated PostgreSQL + pgvector database and a dedicated synthetic tenant. The default local mode uses a free Sentence Transformers model and a local cross-encoder; no hosted embedding API key is required:

```bash
cd backend
pip install -e ".[dev,eval,rerank]"
export DATABASE_URL="postgresql+psycopg://app_runtime:...@localhost:5432/customer_rag"
export EVAL_TENANT_ID="<dedicated-synthetic-tenant-uuid>"
export EMBEDDING_PROVIDER="local"
export LOCAL_EMBEDDING_MODEL="sentence-transformers/all-mpnet-base-v2"
export RERANKER_MODEL="cross-encoder/ms-marco-MiniLM-L-6-v2"
export EVAL_MAX_CASES=25
python eval/run_configured_retrieval_benchmark.py
```

The local model emits 768-dimensional embeddings which are zero-padded to the repository's 1536-dimensional pgvector schema; cosine similarity is unchanged. Do not mix embedding providers/models in the same index—re-embed documents when changing models. Set EVAL_MAX_CASES=0 to run the full 125-case dataset. To use a hosted OpenAI-compatible provider instead, set EMBEDDING_PROVIDER=openai and OPENAI_API_KEY.

The runner fails rather than silently accepting sparse fallback when dense embeddings or the reranker are unavailable. It soft-deletes benchmark documents from the dedicated tenant after execution. Do not point it at a tenant containing user documents.

## Semantic claim-faithfulness benchmark

backend/app/knowledge/semantic_evaluation.py provides a local NLI cross-encoder evaluator. backend/eval/run_semantic_faithfulness.py compares predictions against the synthetic adjudication set in backend/eval/answer_faithfulness_golden.json.

```bash
cd backend
pip install -e ".[dev,eval]"
python eval/run_semantic_faithfulness.py
```

The default model is cross-encoder/nli-deberta-v3-base; override it with NLI_MODEL. Thresholds can be tuned with NLI_MIN_ACCURACY and NLI_MAX_FALSE_ACCEPTANCE_RATE. This benchmark is a model-assisted screening gate, not a replacement for domain-expert human adjudication.


The remediation branch also adds .github/workflows/semantic-evaluation.yml to install the optional local NLI model and execute the semantic faithfulness benchmark in GitHub Actions. Check the workflow run before quoting its metrics; this job does not require a hosted LLM API key.


### Cross-encoder reranker smoke

backend/eval/run_reranker_smoke.py runs a real CrossEncoderReranker against a small synthetic SSO/billing/export ranking example. It is executed by the same semantic-evaluation CI workflow with RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2. This validates model loading and a basic ranking behavior; reranker lift across the full retrieval corpus still requires the configured PostgreSQL benchmark.
