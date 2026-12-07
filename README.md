# Enterprise Customer RAG Knowledge Assistant

<p align="center">
  <img src="assets/repository-banner.svg" alt="Enterprise Customer RAG Knowledge Assistant — Advanced RAG, secure customer context and human escalation" width="100%" />
</p>

> A secure, tenant-aware AI support assistant that connects product knowledge with authorized customer context and controlled human escalation.

![Database schema validation](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/workflows/database-schema.yml/badge.svg)

**Advanced RAG · AI Application Engineering · Secure Data Integration · Agentic Workflows**

**Status:** In Development — design/database foundation plus synthetic full-stack demo foundation  
**Project format:** Independent portfolio project · Synthetic data only

[Architecture](docs/architecture.md) · [Showcase overview](docs/showcase-overview.md) · [Demo scenarios](docs/demo-scenarios.md) · [Requirements](docs/requirements.md) · [Database design](docs/database-design.md) · [Threat model](docs/threat-model.md) · [Evaluation plan](docs/evaluation-plan.md) · [Roadmap](docs/roadmap.md)

---

## Why this project?

Support teams often search across product manuals, troubleshooting guides, customer records, and ticketing tools to answer a single question. A basic chatbot cannot safely solve this problem: it may invent answers, expose another customer's data, or trigger an action without the right permission.

This project designs an enterprise-style support assistant that retrieves evidence, checks customer access, explains what it knows, and escalates when it should not answer.

## Product concept

A support agent or customer asks a question through a web console. The application authenticates the user, resolves their tenant and permissions, retrieves approved knowledge, optionally fetches authorized customer context, and then produces a cited answer or a controlled escalation.

![System architecture](docs/assets/system-architecture.svg)

*Logical target architecture. Application modules shown here are planned until marked implemented in the status table.*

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
- **React + TypeScript:** planned support-facing web experience.
- **Provider adapters:** isolate model, customer-system, and ticketing integrations.
- **Langfuse + structured telemetry:** planned tracing and LLM observability.
- **Docker Compose:** reproducible local development environment.

These are planned application-level choices unless explicitly marked as implemented below.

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
| FastAPI demo API and signed demo tokens | Implemented (synthetic demo only; no production identity) |
| Deterministic tenant-filtered lexical retrieval | Implemented; hybrid retrieval and ingestion remain planned |
| LangGraph workflow and production provider adapters | Not implemented |
| React UI and local synthetic demo | Implemented in the feature branch; not production-ready |
| Backend API regression tests | Added; CI result pending |\n| Measured retrieval/answer evaluation results | Not available yet |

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

The repeatable, synthetic demo scripts are documented in [Demo scenarios](docs/demo-scenarios.md): cited product answers, troubleshooting, authorized customer context, cross-customer and cross-tenant denial, prompt-injection resistance, abstention, and idempotent human escalation. These are planned test scenarios, not claims that the workflows are already implemented.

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

No application screenshots are published yet because the end-to-end UI and workflows are not implemented. The [demo guide](docs/demo-scenarios.md) defines the six screenshots to capture after each flow is runnable. We will publish only genuine runs with synthetic data and measured results.

## Success criteria

The project becomes a **runnable MVP showcase** only when a new user can start it from a clean checkout, execute the core scenarios, and reproduce published test results. The release gate includes zero unauthorized disclosures in the security test suite, citation/abstention checks, idempotent ticket actions, and documented retrieval/latency/cost measurements.

---

*Independent portfolio project. Not affiliated with or endorsed by any employer, customer, or technology vendor.*

## Runnable synthetic demo (implementation branch)

A first end-to-end demonstration is now included on the `feat/complete-mvp-foundation` branch:

- FastAPI endpoints for demo login, tenant-scoped knowledge answers, customer context and mock escalation.
- React + TypeScript support workspace with citations, customer context and escalation panels.
- Synthetic Northstar Cloud and BluePeak tenant fixtures.
- API tests covering citation responses, abstention, customer ownership, cross-tenant denial and idempotent ticket creation.
- Backend test workflow and local Docker Compose application services.

**Demo limitations:** this first implementation uses deterministic lexical retrieval and in-memory records. It does not yet connect the application to the PostgreSQL schema, a hosted LLM, LangGraph, production identity, external customer systems or a real ticketing provider. It is a portfolio demo foundation, not a production system. See [Implementation Status](docs/implementation-status.md) and [API Contract](docs/api-contract.md).

### Run the application locally

```bash
# From repository root
docker compose up --build
```

- Web application: http://localhost:5173
- API documentation: http://localhost:8000/docs
- API health: http://localhost:8000/health

Demo support-agent login: `agent@northstar.demo` / `northstar-demo`.

For direct backend tests, follow [Implementation Status](docs/implementation-status.md). The UI and API are separate services; the database service initializes the existing schema but is not yet the persistence layer used by this demo API.
