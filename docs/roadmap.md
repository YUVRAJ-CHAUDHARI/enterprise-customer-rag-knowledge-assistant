# Project Roadmap

## Delivery principle
Build a credible showcase in verified increments. **Documented** means the design exists; **Implemented** means code and relevant tests exist; **Validated** means reproducible evidence and measured results are published.

## Phase 1 — Showcase foundation
- [x] Define product problem, target buyer, personas, goals, and V1 exclusions.
- [x] Document functional/non-functional requirements and acceptance criteria.
- [x] Document architecture, query lifecycle, and trust boundaries.
- [x] Document logical data model and tenant-isolation strategy.
- [x] Document threat scenarios and required controls.
- [x] Define synthetic evaluation dataset, metrics, and proposed release gates.
- [x] Audit terminology and align the README, requirements, architecture, database design, threat model, evaluation plan, and roadmap.
- [x] Publish branded repository banner and architecture visual.
- [x] Publish showcase overview and synthetic demo scenarios.
- [x] Publish screenshot plan with evidence/integrity rules.
- [ ] Capture actual application screenshots (deferred until UI/workflows exist).

**Exit:** A reviewer can understand the business problem, intended design, security posture, current maturity, and planned demonstrations without mistaking design for implementation.

## Phase 2 — Data foundation
- [ ] Convert initial schema baseline into versioned migrations.
- [ ] Create dedicated non-owner runtime role without BYPASSRLS and least-privilege grants.
- [ ] Add tenant provisioning/bootstrap path.
- [ ] Add synthetic tenants, users, customers, documents, and tickets.
- [ ] Add cross-tenant and cross-customer negative tests using the runtime role.
- [ ] Add migration and schema drift checks.

**Exit:** Clean database setup succeeds and tenant isolation is demonstrated with a non-owner runtime role.

## Phase 3 — Backend foundation
- [ ] Create FastAPI modular application and typed API contracts.
- [ ] Implement authentication, refresh rotation/revocation, and RBAC.
- [ ] Derive tenant and membership context from verified sessions.
- [ ] Add correlation IDs, validation, rate limits, and safe error handling.
- [ ] Add API and authorization tests.

**Exit:** Protected endpoints work for authorized membership and fail closed otherwise.

## Phase 4 — Knowledge ingestion
- [ ] Add PDF, DOCX, TXT, Markdown parsing and allow-listed URL ingestion.
- [ ] Add source registry, content validation, versioning, checksums, and provenance.
- [ ] Add chunking, embedding generation, and lexical index maintenance.
- [ ] Add deduplication, re-indexing, and deletion propagation tests.

**Exit:** An admin can ingest synthetic content and inspect versioned chunks and ingestion status.

## Phase 5 — RAG workflow
- [ ] Implement tenant/role-filtered dense and sparse retrieval.
- [ ] Add rank fusion and reranking.
- [ ] Implement bounded LangGraph workflow and controlled retries/timeouts.
- [ ] Add grounded generation, citation validation, clarification, and abstention.
- [ ] Add retrieval and answer regression tests.

**Exit:** Synthetic questions produce validated citations or safe abstention.

## Phase 6 — Customer context and escalation
- [ ] Implement mock customer-system adapter with field minimization.
- [ ] Enforce customer mapping and support-agent assignment/queue scope.
- [ ] Implement escalation policy and human handoff.
- [ ] Implement mock ticket adapter with validation, idempotency, and audit.
- [ ] Add unauthorized lookup and duplicate-ticket tests.

**Exit:** Customer lookups are scoped and approved escalation creates one mock ticket.

## Phase 7 — Evaluation and observability
- [ ] Build and version 125+ synthetic evaluation cases.
- [ ] Implement retrieval, grounding, workflow, and security tests.
- [ ] Add traces, latency, token, and cost reporting with redaction.
- [ ] Add CI quality/security gates.
- [ ] Publish measured results with model/dataset/configuration metadata and limitations.

**Exit:** A reviewer can reproduce tests and inspect operational evidence.

## Phase 8 — Demo experience
- [ ] Build React/TypeScript support console.
- [ ] Complete Docker Compose quick start and environment template.
- [ ] Run seeded demo scenarios end to end.
- [ ] Capture genuine screenshots and short demo recording.
- [ ] Write reproducible case study and validate clean-checkout setup.

**Exit:** A new user can run the demo and reproduce the published scenarios.

## Status vocabulary
- **Documented:** design/requirements exist, not implemented.
- **In progress:** implementation underway and may be incomplete.
- **Implemented:** code exists and relevant tests pass.
- **Validated:** reproducible evidence and measured results published.
- **Production-ready:** not a label for this portfolio project without separate deployment, operational review, and security assessment.
