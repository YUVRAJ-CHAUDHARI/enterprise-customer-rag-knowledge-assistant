# Project Roadmap

## Delivery principle
Build a credible showcase in verified increments. **Documented** means the design exists; **Implemented** means code and relevant tests exist; **Validated** means reproducible evidence and measured results are published. Production readiness is a separate deployment and security review.

## Phase 1 — Demo foundation
- [x] FastAPI API and React/TypeScript synthetic support demo.
- [x] Initial product flows, API contracts and demo scenarios.
- [x] Docker Compose foundation and CI workflows.
- [x] Capture genuine desktop/mobile screenshots as CI artifacts from verified synthetic end-to-end runs (Phase 8 evidence).

**Exit:** A reviewer can understand and run the synthetic showcase.

## Phase 2 — PostgreSQL data foundation
- [x] Versioned PostgreSQL migrations.
- [x] Separate non-owner runtime and worker roles.
- [x] Tenant-scoped transactions and RLS policies.
- [x] Cross-tenant and role-isolation integration tests.
- [x] Migration and schema CI.

**Exit:** Schema and RLS integration tests pass using restricted roles.

## Phase 3 — Knowledge pipeline
- [x] PDF/DOCX extraction, chunking, checksums, provenance and versioning.
- [x] OCR fallback for scanned PDF pages.
- [x] Optional encrypted S3-compatible original-file storage.
- [x] Async ingestion worker, ClamAV scanning and retry/lease recovery.
- [x] PostgreSQL full-text and pgvector retrieval foundations.
- [x] Retention and physical purge worker.
- [x] Add worker retry/permanent-failure, object-store cleanup/encryption and retention-recovery unit tests.
- [ ] Validate live S3/KMS, ClamAV, OCR quality and deletion lifecycle in a configured environment.

**Exit:** Core pipeline code and integration paths exist; external infrastructure validation remains explicit.

## Phase 4 — Advanced RAG and orchestration
- [x] Tenant/role-filtered sparse and dense retrieval with reciprocal-rank fusion.
- [x] Optional cross-encoder reranking.
- [x] Bounded LangGraph workflow integrated with the support chat endpoint.
- [x] Intent classification for product how-to, troubleshooting, billing, account-context, clarification and unsafe requests.
- [x] Grounded answer adapter with deterministic extractive fallback.
- [x] Model-selected source chunk IDs and exact citation provenance validation.
- [x] Safe abstention and clarification paths.
- [x] Bounded retry for transient retrieval failures only.
- [x] Regression tests for retrieval, citations, injection, clarification and retries.
- [x] Add explicit sparse/dense/hybrid retrieval modes, PostgreSQL integration coverage for each mode, and a configured benchmark runner with fail-closed embedding and reranker requirements.
- [x] Run a real cross-encoder reranker smoke benchmark in the model-evaluation CI workflow.
- [x] Build a frozen 125-case synthetic evaluation dataset and fictional corpus; add reproducible lexical-baseline Recall@k, MRR@k and nDCG@k benchmark runner to CI.
- [x] Add a local NLI claim-entailment evaluator, synthetic faithfulness golden set, benchmark runner and dedicated GitHub Actions evaluation job.
- [x] Execute configured local PostgreSQL + pgvector dense/hybrid/reranker benchmark on 25 synthetic queries and publish metrics.
- [ ] Run the full 125-query set and expand to domain-expert human-adjudicated examples; validate release thresholds on real target-domain documents. 

**Exit:** Workflow regression tests pass; configured service integration and measured benchmark gates are published.

## Phase 5 — Customer identity and authorization
- [x] OIDC JWT validation, issuer/audience/JWKS checks and database-backed active membership lookup.
- [x] Fail-closed configuration; demo login restricted to local development/test.
- [x] Database-backed customer-resource resolver and tenant-scoped customer lookup.
- [x] Cryptographic, role-resolution, membership-negative and resource-authorization tests added.
- [x] Reproducible local Keycloak realm and synthetic membership fixtures added.
- [x] Run PostgreSQL identity lifecycle tests: 9 passed, including membership status, tenant status, disabled-user and customer-link checks.
- [x] Run live Keycloak OIDC smoke test using provider-issued tokens and database-backed synthetic memberships.
- [x] Verify customer resource allow/deny outcomes across users and tenants (200/403/404 as expected).
- [x] Verify demo login is unavailable when OIDC is enabled.
- [x] Verify browser OIDC state is sessionStorage-only and cleared on logout; automatic silent renewal is disabled and access-token expiry requires reauthentication.
- [ ] Implement and validate refresh-token rotation/revocation if it remains a V1 requirement; it is not implemented in the current session-only design.
- [x] Revoke an active membership while retaining the already-issued token and verify access is denied.
- [x] Verify backend/API, PostgreSQL/RLS, frontend, full-stack and OIDC CI workflows pass on the earlier identity integration revision; rerun evidence is tracked on the remediation branch Actions page.

**Exit:** Provider-backed identity and authorization behavior is reproducible and audited. Local Keycloak + PostgreSQL integration is validated in CI. Hosted identity-provider provisioning/deprovisioning automation and production IdP operations remain deployment/integration work.

## Phase 6 — Agentic AI and tool integrations
- [x] Bounded customer lookup adapter with strict field projection and tenant scoping.
- [x] Ticketing adapter using existing support_tickets storage or configured downstream API.
- [x] Role-scoped tool allow-list and strict Pydantic input schemas; unknown tools and extra fields rejected.
- [x] Tenant-scoped idempotency for write requests; no blind retries of remote writes.
- [x] Independent tenant-admin approval, self-approval denial, expiry and single-use execution.
- [x] PostgreSQL approval state and redacted audit trail protected by forced tenant RLS; memory mode only for local demo/test.
- [x] Authenticated catalog, execution, approval queue, decision and tenant-admin audit endpoints.
- [x] Unit, API and database RLS/idempotency tests added.
- [x] Route the legacy POST /tickets endpoint through the same approval/idempotency/audit service as agent tools; use tenant-scoped persistent ticket listing.
- [x] Backend API, PostgreSQL/RLS, frontend build, full-stack Compose and Keycloak OIDC CI workflows pass on the earlier agent-tools revision; ticket approval unification is covered by remediation-branch tests.
- [ ] Configure and live-validate real external customer and ticketing providers; current demo ticket queue is synthetic.

**Exit:** Agent actions are narrow, authorized, auditable and safe to retry. External provider behavior remains environment-dependent.

## Phase 7 — Evaluation, observability and governance
- [x] Build and version 125 synthetic evaluation cases and a 10-document fictional corpus.
- [x] Extend evaluation beyond retrieval with a versioned deterministic answer-grounding benchmark and local NLI evaluator; retain citation, abstention, workflow, agent-tool and security regression tests. Human-reviewed faithfulness and configured model evaluation remain pending.
- [x] Add request correlation IDs, structured redacted request logs, process-local HTTP latency/request metrics, RAG outcome counters, and configurable LLM token/cost metrics (cost rates default to zero until configured).
- [x] Add optional OpenTelemetry spans for HTTP requests, RAG workflows and retrieval, exported through OTLP/HTTP when configured.
- [x] Add tenant-admin operational dashboard cards for HTTP requests, average latency, LLM tokens and estimated cost.
- [ ] Add durable multi-instance metrics storage and alert delivery.
- [x] Add CI quality/security gates for backend, PostgreSQL/RLS, OIDC, frontend build, retrieval benchmark, answer-grounding benchmark and security regression tests.
- [x] Publish synthetic benchmark results with dataset/evaluator/environment metadata and explicit limitations.

**Exit:** A reviewer can reproduce tests and inspect operational evidence.

## Phase 8 — Enterprise UI and user experience
- [x] Initial React/TypeScript synthetic support console.
- [x] Complete tenant-scoped knowledge upload/list/delete, citation views, customer context and escalation queue views.
- [x] Add workflow state, claim-support status and abstention UX without fabricating numeric confidence scores.
- [x] Capture genuine desktop/mobile screenshots and a browser walkthrough video as CI artifacts (run 48141618946).
- [x] Implement semantic controls, accessible labels/status announcements and responsive layout breakpoints.
- [ ] Complete manual keyboard, screen-reader and viewport validation; automated DOM/browser smoke tests do not replace assistive-technology review.

**Exit:** The demo exposes the implemented workflow clearly and reproducibly.

## Phase 9 — Deployment and production readiness (cloud-free/local)
- [x] 9.1 Repository and infrastructure audit; findings and CI baseline recorded in [Phase 9 audit](phase-9-audit.md).
- [x] 9.2 Add non-root backend runtime, production frontend image, hardened Compose overlay, health checks and container restrictions. CI builds the production frontend and validates the overlay; full-stack E2E remains a separate gate.
- [x] 9.3 Document local/demo versus hardened local profile, secret-generation and safe handling guidance; hardened profile avoids direct host exposure of database/API/frontend. Compose environment variables remain visible to Docker administrators.
- [x] 9.4 Add encrypted PostgreSQL logical backup and guarded restore scripts, plus retention and recovery-drill instructions. Actual workstation restore drill remains to be executed.
- [x] 9.5 Add local Caddy reverse proxy with internal TLS and API path routing; public trusted TLS/DNS are not configured; Caddy runtime and network-boundary smoke validation is now included in Phase 9 CI.
- [x] 9.6 Implement optional browser OIDC Authorization Code + PKCE (S256), callback handling, sessionStorage state and server-resolved profile endpoint; local Keycloak fixture updated. A Playwright browser PKCE login/logout smoke test is now part of the Keycloak workflow; current-head result and production session/lifecycle review remain pending.
- [x] 9.7 Add CI validation for hardened Compose and production frontend image build. Image publishing/signing is intentionally omitted; no registry or cloud deployment required.
- [x] 9.8 Add backend health check, restart behavior and process/resource restrictions in the local Compose overlay. Host-level resource isolation and multi-host resilience remain outside local validation.
- [x] 9.9 Keep optional OpenTelemetry/Prometheus metrics integration and document process-local metric and single-host limitations; durable storage and alert delivery remain open.
- [x] Add Python/frontend dependency audits and weekly Dependabot update monitoring; latest audited dependencies reported no known vulnerabilities.
- [x] 9.10 Current remediation-head full-stack E2E, encrypted PostgreSQL restore smoke, live Keycloak browser PKCE flow and dependency audit pass in CI.
- [ ] Complete container-image/static-analysis review and manual accessibility, workstation recovery and threat-model acceptance. See [manual acceptance checklist](manual-acceptance-checklist.md) and [security review](security-review.md).

**Constraint:** No cloud account, paid hosting or public deployment is assumed. Local validation does not prove production-scale readiness. See [Phase 9 audit](phase-9-audit.md) and [local deployment guide](local-deployment.md).

**Exit:** Phase 9 is not considered production-ready until all remaining external/runtime acceptance gates are evidenced.

## Phase 10 — Portfolio and demonstration
- [x] Capture genuine application screenshots (desktop/mobile CI artifacts).
- [ ] Publish architecture walkthrough and demo video.
- [ ] Publish measured benchmark report and reproducible setup.
- [ ] Add project case study, design trade-offs and known limitations.

**Exit:** Recruiters and engineering reviewers can inspect the architecture, run the demo and reproduce the published evidence.

## Status vocabulary
- **Documented:** design/requirements exist, not implemented.
- **In progress:** implementation underway and may be incomplete.
- **Implemented:** code exists and relevant tests pass.
- **Validated:** reproducible evidence and measured results published.
- **Production-ready:** requires separate deployment, operational review and security assessment.
