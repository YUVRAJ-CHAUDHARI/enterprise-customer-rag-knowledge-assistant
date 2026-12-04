# Project Roadmap

## Delivery principle
Build a credible showcase in verified increments. A capability is labelled **Implemented** only after code and relevant tests exist; **Validated** requires reproducible evidence and measured results.

## Phase 1 — Showcase foundation
- [x] Define product problem, personas, goals, and V1 exclusions.
- [x] Document requirements and acceptance criteria.
- [x] Document architecture and trust boundaries.
- [x] Document logical data model and tenant isolation.
- [x] Document threat scenarios and controls.
- [x] Define evaluation dataset, metrics, and proposed release gates.
- [ ] Review cross-document consistency and approve baseline.
- [ ] Add polished architecture visual and demo narrative.

**Exit:** A reviewer can understand the business problem, system design, security posture, and honest implementation status.

## Phase 2 — Data foundation
- [ ] Versioned PostgreSQL migrations and schema checks.
- [ ] Tenant-safe relationships and RLS.
- [ ] Dedicated non-owner runtime role without BYPASSRLS.
- [ ] Synthetic tenants, users, customers, documents, and tickets.
- [ ] Cross-tenant negative tests.

**Exit:** Clean database setup succeeds and isolation is demonstrated with the runtime role.

## Phase 3 — Backend foundation
- [ ] FastAPI app structure and typed contracts.
- [ ] Authentication, refresh rotation/revocation, and RBAC.
- [ ] Correlation IDs, validation, and error handling.
- [ ] API and authorization tests.

**Exit:** Protected endpoints work for authorized membership and fail closed otherwise.

## Phase 4 — Knowledge ingestion
- [ ] Supported file parsing and allow-listed URL ingestion.
- [ ] Content validation, source registry, versioning, checksums.
- [ ] Chunking, embeddings, and lexical index.
- [ ] Deduplication, re-index, and deletion propagation tests.

**Exit:** An admin can ingest synthetic content and inspect versioned chunks/status.

## Phase 5 — RAG workflow
- [ ] Tenant/role-filtered dense and sparse retrieval.
- [ ] Rank fusion and reranking.
- [ ] Bounded LangGraph workflow.
- [ ] Grounded generation, citation validation, and abstention.
- [ ] Retrieval and answer regression suite.

**Exit:** Synthetic questions produce validated citations or safe abstention.

## Phase 6 — Customer context and escalation
- [ ] Mock customer-system adapter.
- [ ] Customer mapping and field minimization.
- [ ] Escalation policy.
- [ ] Mock ticket adapter with validation, idempotency, and audit.
- [ ] Unauthorized lookup and duplicate-ticket tests.

**Exit:** Customer lookups are scoped and approved escalation creates one mock ticket.

## Phase 7 — Evaluation and observability
- [ ] 125+ synthetic evaluation cases.
- [ ] Retrieval, grounding, workflow, and security tests.
- [ ] Tracing, latency, token, and cost reporting.
- [ ] CI quality/security gates.
- [ ] Publish measured results and limitations.

**Exit:** A reviewer can reproduce tests and inspect operational evidence.

## Phase 8 — Demo experience
- [ ] React/TypeScript support console.
- [ ] Docker Compose quick start and environment template.
- [ ] Seeded demo walkthrough and screenshots.
- [ ] Short demo recording and case study.
- [ ] Clean-checkout end-to-end validation.

**Exit:** A new user can run the demo and reproduce the published scenarios.

## Status vocabulary
- **Documented:** design/requirements exist, not implemented.
- **In progress:** implementation underway and may be incomplete.
- **Implemented:** code exists and relevant tests pass.
- **Validated:** reproducible evidence and measured results published.
- **Production-ready:** not a label for this portfolio project without a separate deployment, operational review, and security assessment.
