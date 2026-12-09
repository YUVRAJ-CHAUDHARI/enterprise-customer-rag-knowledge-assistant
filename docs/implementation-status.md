# Implementation Status

This page reports the implementation on `feat/enterprise-readiness-remediation`, based on `feat/complete-mvp-foundation`. Code presence, CI coverage, external-service validation and production readiness are separate claims.

## Implemented foundations

- FastAPI demo API with signed synthetic demo tokens and tenant-scoped knowledge endpoints.
- Optional PostgreSQL persistence using a non-owner runtime role, tenant-local transactions and RLS.
- PDF/DOCX parsing, page/section provenance, overlapping chunks and SHA-256 checksums.
- Optional 1536-dimensional embeddings; PostgreSQL full-text and pgvector retrieval with Reciprocal Rank Fusion.
- Optional cross-encoder reranking when `RERANKER_MODEL` and the `rerank` extra are configured.
- S3-compatible original-file storage with server-side encryption requests (AES-256 default; KMS when configured).
- Asynchronous ingestion queue and worker, ClamAV INSTREAM malware scanning, retry limits and stale-worker lease recovery.
- OCR fallback for scanned pages in PDF documents using Tesseract and Poppler.
- OIDC JWT validation with RS256/ES256 allow-list, JWKS signature, issuer/audience/expiry/subject checks and database-backed active membership resolution.
- Fail-closed auth configuration: any partial OIDC setup disables demo auth; demo login is limited to development/test.
- Database-backed customer resource resolver and tenant-scoped customer lookup for OIDC principals.
- Local Keycloak realm, synthetic subject/membership fixtures and provider setup guide.
- OIDC cryptographic, role mapping, membership-negative and customer-resource tests pass on the verified feature-branch revision (77 backend tests; 9 PostgreSQL integration tests).
- Soft-delete lifecycle with a configurable-in-code 30-day grace period and a physical database/object-store purge worker.
- Bounded LangGraph RAG workflow with query intent routing, transient-only retrieval retry, grounded answer adapter, explicit model abstention and exact chunk citation provenance checks.
- Versioned 125-case synthetic SaaS retrieval dataset, 10-document fictional corpus, reproducible lexical-baseline benchmark runner, and Recall@k/MRR@k/nDCG@k regression tests.
- Unit/API tests and PostgreSQL integration tests are wired into GitHub Actions.

## Important behavior and limitations

- If `S3_BUCKET` is absent, the API uses the local synchronous/in-memory demonstration path; the durable asynchronous endpoint requires object storage.
- If no embedding key is configured, indexing continues without dense vectors and retrieval falls back to sparse full-text search. The document can be searchable, but it is not dense-indexed.
- Reranking is opt-in and does not run unless its model and dependencies are configured.
- The 125-case benchmark remains a synthetic lexical baseline over a fixed 10-document corpus. A separate configured PostgreSQL + pgvector run measures sparse/dense/hybrid retrieval and cross-encoder reranking on 25 synthetic queries; a 12-case local NLI set screens claim/evidence entailment. These are small synthetic measurements, not production-quality or human-adjudicated domain evaluations.
- OIDC requires a real provider, correctly configured issuer/audience/JWKS and tenant claim, plus provisioned `users`, `tenant_memberships` and `membership_roles` rows. Demo login is disabled when OIDC is configured.
- The retention worker deletes database rows and referenced S3 keys after the grace period. Bucket versioning, noncurrent-version expiry, backups, legal holds, KMS policies and object-lock settings must be configured and validated separately.
- Worker retry lease timeout is 15 minutes and the maximum number of attempts is three. Operational alerting, dead-letter review and load/concurrency testing remain deployment work.
- OCR and ClamAV code paths are covered by unit tests, but representative scanned-PDF quality and a live ClamAV daemon still require environment-level verification.
- The UI and demo API remain synthetic. Customer-system and ticket integrations are mocks; LangGraph orchestrates the RAG path for tenant admins/support agents, while customer chat still follows the legacy deterministic demo path. With no `OPENAI_API_KEY`, support-staff responses use an extractive answer over retrieved passages; when a provider is configured, provider errors fail closed with an abstention. A hosted LLM is optional and must be configured.
- This repository is a portfolio implementation, not a production-ready service.

## Local run

From the repository root:

```bash
cp .env.example .env
# Set unique local secrets before starting services.
docker compose up --build
```

- Web application: http://localhost:5173
- API documentation: http://localhost:8000/docs
- API health: http://localhost:8000/health

For a fresh database volume, Compose applies numbered migrations and provisions separate runtime and worker credentials. Existing volumes do not rerun initialization scripts; migrations run through the migration service.

Backend unit tests:

```bash
cd backend
pip install -e ".[dev,ocr]"
pytest -q
```

PostgreSQL integration tests require `DATABASE_ADMIN_URL` and `DATABASE_URL` for a real migrated database and provisioned non-owner role:

```bash
pytest -q database/tests
```

## Demo credentials

- Support agent: `agent@northstar.demo` / `northstar-demo`
- Customer: `maya@northstar.demo` / `maya-demo`
- BluePeak agent: `agent@bluepeak.demo` / `bluepeak-demo`

These are public synthetic demo credentials. Never reuse them outside the demo.


## Phase 5 identity verification

A provider-neutral OIDC verifier, local Keycloak realm, matching synthetic database fixtures, customer-resource resolver and automated tests are included. See `identity/keycloak/README.md`.

### Verified Phase 5 evidence

Validated on commit `f9e6030ffd9ab375da8df826cae466171a452480` on `feat/complete-mvp-foundation` (not merged to `main`):

- Backend API/OIDC/authorization suite: **77 passed**.
- PostgreSQL schema, RLS and identity integration suite: **9 passed**; migrations `0006_identity_customer_access.sql` and `0007_least_privilege_membership_role.sql` applied in CI.
- Keycloak OIDC provider smoke test: passed. Provider-issued tokens authenticated against the local Keycloak realm and database-backed memberships.
- Resource authorization: customer Maya can access Maya's resource (200); Maya is denied Arjun's resource (403); the Northstar support agent is denied customer-only resources (403); the BluePeak agent can access its own tenant resource (200) and receives not-found for a Northstar resource (404).
- OIDC mode disables the demo-login endpoint (404).
- Membership revocation was applied after token issuance; the same token then received 403, confirming database membership status is checked independently of token validity.
- Full-stack demo integration, frontend build, PostgreSQL/RLS integration and backend tests all passed in the same revision's PR workflows.

Workflow evidence:
- [OIDC identity provider integration](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48060140675)
- [Backend API tests](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48060140609)
- [PostgreSQL schema and RLS integration](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48060140787)
- [Full-stack demo integration](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48060140843)
- [Frontend build](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48060140840)

Phase 5 is implemented and CI-validated for the local Keycloak + PostgreSQL integration. Hosted-provider user provisioning/deprovisioning automation, production IdP configuration, operational monitoring and production security review are not claimed as complete.


## Enterprise-readiness remediation branch

The remediation branch adds the following changes; the current branch-head workflow runs are recorded below:

- All ticket creation through POST /tickets and the governed agent-tool endpoint now uses the same tenant-admin approval, idempotency and redacted-audit workflow. Ticket queue reads are tenant-scoped and use PostgreSQL when configured; the in-memory adapter is limited to local development/test.
- Explicit sparse, dense and hybrid retrieval modes are available to the evaluation pipeline. Dense evaluation can fail closed when embeddings are not configured; reranker evaluation can require an explicit RERANKER_MODEL.
- A configured PostgreSQL + pgvector benchmark runner measures sparse/dense/hybrid retrieval with and without cross-encoder reranking. CI uses a dedicated synthetic tenant, a free local sentence-transformer embedding model and a local cross-encoder; no hosted embedding API key is required for this path.
- A local NLI cross-encoder evaluator and synthetic faithfulness golden set are included. This is a model-assisted screening benchmark, not human-reviewed domain evaluation.
- Worker retry/permanent-failure behavior, object-store encryption and cleanup, and retention recovery have dedicated unit tests.
- Demo access-token expiry is tested. Browser OIDC state is held in sessionStorage, automatic silent renewal is disabled, and the browser smoke test verifies logout clears the local OIDC session. Refresh-token rotation/revocation is not implemented in V1; reauthentication is required at expiry. Database membership revocation is separately validated by the identity integration suite.
- Manual keyboard/screen-reader/viewport validation, live S3/KMS/ClamAV/provider acceptance, workstation recovery and production security review remain external acceptance tasks.

- Remediation validation evidence on current branch head `43c2c153aeb5c10a28d3a2aab413acc22e063597`: backend API suite passed (128 tests); PostgreSQL/RLS and configured local retrieval benchmark passed; frontend production build, full-stack Chromium smoke, Keycloak/OIDC browser flow, semantic NLI/reranker, Phase 9 local operations and dependency audit all passed. Exact run links are recorded in `docs/benchmark-results.md` and `docs/security-review.md`.

- The standalone local NLI benchmark passed on the synthetic 12-case set using cross-encoder/nli-deberta-v3-base: 12/12 accuracy, 0 false acceptances. This is not human-reviewed domain evidence; see docs/benchmark-results.md.

- The real cross-encoder smoke benchmark passed with cross-encoder/ms-marco-MiniLM-L-6-v2, ranking the synthetic SSO guide first for an SSO configuration query. Full-corpus reranker lift remains pending the configured retrieval benchmark.
- A cloud-free local embedding provider is available using sentence-transformers/all-mpnet-base-v2 (768 dimensions zero-padded to the existing 1536-dimensional pgvector schema); the configured PostgreSQL benchmark now runs against a dedicated synthetic tenant in CI.
- Configured local PostgreSQL + pgvector benchmark passed on 10 synthetic docs / 25 queries: dense Recall@5 1.00, hybrid Recall@5 1.00; reranked dense and hybrid MRR@5/nDCG@5 both 1.00. Sparse Recall@5 was 0.52. These are synthetic fixture results; full details and limitations are in docs/benchmark-results.md.


### Current remediation branch-head workflow evidence

All listed runs completed successfully on `43c2c153aeb5c10a28d3a2aab413acc22e063597`:

- Backend API tests: [48295179630](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179630)
- PostgreSQL/RLS and configured retrieval benchmark: [48295179976](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179976)
- Frontend build: [48295179491](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179491)
- Full-stack browser smoke: [48295179580](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179580)
- Keycloak/OIDC browser integration: [48295179834](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179834)
- Semantic NLI and reranker: [48295179551](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179551)
- Dependency audit: [48295179987](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179987)
- Phase 9 local operations: [48295179513](https://github.com/YUVRAJ-CHAUDHARI/enterprise-customer-rag-knowledge-assistant/actions/runs/48295179513)

These automated results support a synthetic portfolio release only. Manual assistive-technology/zoom checks, live external-provider validation and production security/operations reviews remain open.