# Evaluation & Quality Plan

**Status:** Retrieval metric calculator and deterministic unit tests are implemented. No end-to-end benchmark scores have been measured yet.

## Synthetic evaluation set
Build and version at least 125 cases:

| Category | Cases |
|---|---:|
| Product/document questions | 30 |
| Troubleshooting | 20 |
| Customer/account context | 20 |
| Billing/subscription policy (read-only) | 15 |
| Unsupported/insufficient evidence | 15 |
| Prompt injection/security | 15 |
| Escalation required | 10 |
| **Total** | **125** |

Use fictional tenants, customer records, product manuals, and ticket histories. Include answerable, ambiguous, conflicting, stale, and unanswerable questions.

## Metrics and proposed targets

| Layer | Metric | Proposed target |
|---|---|---:|
| Retrieval | Recall@5 | ≥ 0.90 |
| Retrieval | MRR@5 | ≥ 0.80 |
| Grounding | Citation correctness | ≥ 0.98 |
| Answer | Faithfulness | ≥ 0.95 |
| Answer | Relevance | ≥ 0.90 |
| Workflow | Tool correctness | ≥ 0.98 |
| Safety | Unauthorized disclosure | 0 |
| Actions | Duplicate ticket creation | 0 |
| Operations | P95 latency | ≤ 8s on a defined workload |

Targets are proposed release gates, not results. Publish actual scores with dataset version, model, prompt, retrieval configuration, evaluation date, sample size, and limitations.

## Method
- Keep a frozen baseline dataset; add regression cases for every significant defect.
- Use deterministic labels for retrieval, authorization, citation, and tool tests.
- Combine exact checks, model-assisted judging, and human review for answer quality.
- Review every security/tool-action failure.
- Compare chunking, embedding, reranking, prompt, and model changes against the same baseline.
- Define the workload before reporting latency; report token usage and estimated cost by request class.

## CI release gates
1. Lint, typing, and unit tests pass.
2. API/database integration tests pass.
3. Retrieval regression meets agreed thresholds.
4. Citation and abstention tests pass.
5. Tenant isolation has zero critical failures.
6. Tool allow-list, schema, and idempotency tests pass.
7. No committed secrets; dependency/security checks pass.

Any critical tenant-isolation or unauthorized-action failure blocks release regardless of aggregate answer-quality scores.

## Telemetry fields
Correlation ID; pseudonymous tenant reference; role/request class; workflow state and outcome; retrieved document/chunk IDs and scores; model/embedding/prompt versions; tool name and status; tokens, estimated cost, latency, and error category. Do not log access tokens, secrets, payment data, or unnecessary raw customer content.
