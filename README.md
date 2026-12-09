# Enterprise Customer RAG Knowledge Assistant

<p align="center">
  <img src="assets/repository-banner.svg" alt="Enterprise Customer RAG Knowledge Assistant — Advanced RAG, secure customer context and human escalation" width="100%" />
</p>

> A secure, tenant-aware AI support assistant that connects product knowledge with authorized customer context and controlled human escalation.

![Database schema validation](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/workflows/database-schema.yml/badge.svg)

**Advanced RAG · AI Application Engineering · Secure Data Integration · Agentic Workflows**

**Status:** In Development — PostgreSQL-backed knowledge pipeline and synthetic full-stack demo; external infrastructure and production validation remain open  
**Project format:** Independent portfolio project · Synthetic data only

[Architecture](docs/architecture.md) · [Showcase overview](docs/showcase-overview.md) · [Demo scenarios](docs/demo-scenarios.md) · [Requirements](docs/requirements.md) · [Database design](docs/database-design.md) · [Threat model](docs/threat-model.md) · [Evaluation plan](docs/evaluation-plan.md) · [Benchmark results](docs/benchmark-results.md) · [Observability setup](docs/observability-deployment.md) · [Local deployment](docs/local-deployment.md) · [Operations runbook](docs/operations-runbook.md) · [Phase 9 acceptance](docs/phase-9-acceptance.md) · [Manual acceptance checklist](docs/manual-acceptance-checklist.md) · [Security review](docs/security-review.md) · [Roadmap](docs/roadmap.md)

---

## Why this project?

Support teams often search across product manuals, troubleshooting guides, customer records, and ticketing tools to answer a single question. A basic chatbot cannot safely solve this problem: it may invent answers, expose another customer's data, or trigger an action without the right permission.

This project designs an enterprise-style support assistant that retrieves evidence, checks customer access, explains what it knows, and escalates when it should not answer.

## Product concept

A support agent or customer asks a question through a web console. The application authenticates the user, resolves their tenant and permissions, retrieves approved knowledge, optionally fetches authorized customer context, and then produces a cited answer or a controlled escalation.

![System architecture](docs/assets/system-architecture.svg)

*Logical architecture; use the repository status table and current CI runs to distinguish implemented code, automated validation, and external-service acceptance.*

See [Architecture](docs/architecture.md) for the request lifecycle, trust boundaries, and component responsibilities.

## V1 capability design

| Capability | What the system is designed to do |
|---|---|
| Enterprise knowledge RAG | Dense + sparse retrieval, rank fusion, reranking, grounded responses, source citations |
| Customer-aware support | Fetch customer context through scoped adapters after authorization |
| Multi-tenant security | Tenant membership, RBAC, row-level security, tenant-safe relationships |
| Bounded agent workflow | Explicit states, controlled retries, timeouts, and deterministic policy gates |
| Human escalation | Route unresolved or sensitive requests to support |
| Controlled ticket creation | Validated, allow-listed, idempotent, auditable ticket action |
| Knowledge lifecycle | Source tracking, immutable document versions, chunking, re-indexing, deletion propagation |
| Quality & operations | Retrieval/answer evaluation, security regression, latency, token and cost telemetry |

## Architecture decisions

- **Modular monolith:** one backend application with clear module boundaries; no premature microservices.
- **FastAPI + Python:** typed APIs and integration services.
- **LangGraph:** bounded workflow orchestration; not an unrestricted autonomous agent.
- **PostgreSQL + pgvector:** relational system of record, dense embeddings, and PostgreSQL full-text search.
- **React + TypeScript:** implemented support-facing synthetic demo console; manual accessibility and production UX acceptance remain open.
- **Provider adapters:** isolate model, customer-system, and ticketing integrations.
- **Structured telemetry + optional OpenTelemetry:** implemented request correlation, process-local metrics and optional tracing; durable multi-instance metrics and alert delivery remain open.
- **Docker Compose:** reproducible local development environment.

The status table below distinguishes implemented, CI-validated, and externally unvalidated capabilities.

## Repository status — honest implementation tracking

| Area | Current status |
|---|---|
| PostgreSQL/pgvector schema baseline | Published; PostgreSQL 16 + pgvector CI schema apply and structural checks passing |
| Docker Compose and environment template | Published |
| Database setup/security notes | Published |
| Logical database design | Published |
| Product requirements | Documented in this showcase baseline |
| Application architecture | Documented in this showcase baseline |
| Threat model | Documented in this showcase baseline |
| Evaluation plan | Documented in this showcase baseline |
| PostgreSQL migrations, runtime/worker roles and RLS tests | Implemented; latest PostgreSQL CI passed |
| PDF/DOCX extraction, chunking, checksums and versioning | Implemented; OCR fallback added; scanned-file quality still needs fixture validation |
| S3-compatible encrypted object storage and async ingestion | Implemented behind configuration; real bucket/KMS/IAM validation pending |
| ClamAV scanning and worker retry/lease recovery | Implemented; backend and scanner CI passed; live daemon validation pending |
| PostgreSQL sparse/dense retrieval and RRF | Implemented; dense search requires configured embeddings |
| LangGraph support RAG workflow | Implemented with intent routing, bounded transient retry, grounded generation adapter and abstention |
| Citation provenance | Generator-selected chunk IDs validated against retrieved chunks; automated regression tests added |
| Optional cross-encoder reranking | Implemented behind RERANKER_MODEL; not enabled by default |
| OIDC JWT validation and DB membership resolution | Implemented behind provider configuration; real IdP integration pending |
| Retention and physical purge worker | Implemented; object-version lifecycle and legal-hold policy remain infrastructure responsibilities |
| React UI and synthetic demo | Implemented in the feature branch; not production-ready |
| Latest verified remediation CI | Backend 128 tests passed; PostgreSQL/RLS integration passed (including sparse/dense/hybrid query modes and persistent ticket isolation); frontend build, Chromium browser smoke, OIDC and local-operations workflows passed; dependency audit reported no known Python vulnerabilities and 0 frontend vulnerabilities; NLI gate passed 12/12; the real cross-encoder reranker ranked the SSO document first; and the local PostgreSQL benchmark reached 1.00 dense/hybrid Recall@5 and 1.00 reranked MRR@5 on 25 synthetic queries. See [GitHub Actions](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions) for current-head evidence |
| Retrieval and semantic-evaluation tests | 128 backend tests passed; NLI model benchmark passed 12/12 synthetic cases and cross-encoder reranker smoke passed |
| Measured retrieval/answer evaluation results | Synthetic configured retrieval and NLI smoke results are published; full 125-query configured benchmark and human-adjudicated domain evaluation remain pending |

**Important:** A schema and design documents do not make this a completed or production-ready application. Features will be marked implemented only after code and relevant tests exist. Metrics are targets until measured.

## Data and security boundaries

- Use synthetic users, tenants, customers, product documents, and support tickets in the demo.
- Never commit employer, client, production, payment-card, credential, or personal customer data.
- Tenant identity comes from verified authentication and membership—not free text, request payloads, or model output.
- The LLM is not an authorization authority and cannot execute arbitrary SQL or code.
- Retrieved documents and customer API responses are untrusted data.
- No autonomous refunds, payments, subscription changes, or other high-impact account mutations in V1.

Read the [Threat Model](docs/threat-model.md) and [Database Design](docs/database-design.md).

## Local database foundation

The repository includes a PostgreSQL 16 + pgvector schema and Docker Compose setup.

1. Copy the environment template to .env.
2. Set a strong local-only database password.
3. Start the database with docker compose up -d db.
4. Follow [database setup and verification](database/README.md).

The schema initialization script runs only when the PostgreSQL data volume is first created. Editing the SQL file does not migrate an existing volume. Use a separate least-privilege, non-owner runtime role before connecting an application; the bootstrap database role is for local initialization only.

## Showcase scenarios

The repeatable, synthetic demo scripts are documented in [Demo scenarios](docs/demo-scenarios.md): cited product answers, troubleshooting, authorized customer context, cross-customer and cross-tenant denial, prompt-injection resistance, abstention, and idempotent human escalation. The demo implements these synthetic scenarios and has API/browser regression coverage; real customer/ticketing providers remain optional external integrations.

## Delivery roadmap

1. Showcase baseline: product brief, requirements, architecture, data model, threat model, evaluation plan.
2. Data foundation: migrations, least-privilege database role, tenant-isolation tests, synthetic seed data.
3. Backend foundation: FastAPI, authentication, tenant authorization, API contracts.
4. Knowledge pipeline: ingestion, versioning, chunking, hybrid indexes, deletion lifecycle.
5. RAG workflow: hybrid retrieval, reranking, citation validation, abstention, LangGraph.
6. Customer context and escalation: scoped adapters, mock ticketing, idempotency, audit.
7. Evaluation and observability: regression suite, security gates, traces, cost/latency metrics.
8. Demo release: React UI, clean Docker quick start, screenshots, reproducible case study.

Full milestones and exit criteria: [Roadmap](docs/roadmap.md).

## Screenshots and evidence

Genuine desktop/mobile application screenshots are captured as CI artifacts from verified synthetic end-to-end runs; they are not committed as fabricated static evidence. See the [demo guide](docs/demo-scenarios.md) and latest full-stack workflow artifacts.

## Success criteria

The project becomes a **runnable MVP showcase** only when a new user can start it from a clean checkout, execute the core scenarios, and reproduce published test results. The release gate includes zero unauthorized disclosures in the security test suite, citation/abstention checks, idempotent ticket actions, and documented retrieval/latency/cost measurements.

---

*Independent portfolio project. Not affiliated with or endorsed by any employer, customer, or technology vendor.*

## Runnable synthetic demo (implementation branch)

The `feat/complete-mvp-foundation` branch contains the synthetic demo and a PostgreSQL-backed knowledge pipeline:

- FastAPI endpoints for demo login, tenant-scoped knowledge answers, customer context and mock escalation.
- React + TypeScript support workspace with citations, customer context and escalation panels.
- Synthetic Northstar Cloud and BluePeak tenant fixtures.
- API tests covering citation responses, abstention, customer ownership, cross-tenant denial and idempotent ticket creation.
- Backend test workflow and local Docker Compose application services.

**Demo limitations:** S3/KMS, ClamAV, embeddings, reranking and OIDC require explicit configuration for external-service validation. The support UI, customer data and ticketing provider are synthetic/demo integrations. The LangGraph RAG workflow and deterministic fallback are implemented; configured local PostgreSQL dense/hybrid/reranker and NLI smoke measurements are published for synthetic fixtures. Full 125-query configured evaluation, human-adjudicated domain evaluation and hosted-provider validation remain pending. This is a portfolio implementation, not a production-ready service. See [Implementation Status](docs/implementation-status.md), [Evaluation Plan](docs/evaluation-plan.md) and [API Contract](docs/api-contract.md).

### Run the application locally

```bash
# From repository root
docker compose up --build
```

- Web application: http://localhost:5173
- API documentation: http://localhost:8000/docs
- API health: http://localhost:8000/health

Demo support-agent login: `agent@northstar.demo` / `northstar-demo`.

For setup, tests, configuration and known limitations, see [Implementation Status](docs/implementation-status.md) and [Knowledge Pipeline](docs/knowledge-pipeline.md).
