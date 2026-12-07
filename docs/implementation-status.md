# Implementation Status

This page reports the implementation on `feat/complete-mvp-foundation`. Code presence, CI coverage, external-service validation and production readiness are separate claims.

## Implemented foundations

- FastAPI demo API with signed synthetic demo tokens and tenant-scoped knowledge endpoints.
- Optional PostgreSQL persistence using a non-owner runtime role, tenant-local transactions and RLS.
- PDF/DOCX parsing, page/section provenance, overlapping chunks and SHA-256 checksums.
- Optional 1536-dimensional embeddings; PostgreSQL full-text and pgvector retrieval with Reciprocal Rank Fusion.
- Optional cross-encoder reranking when `RERANKER_MODEL` and the `rerank` extra are configured.
- S3-compatible original-file storage with server-side encryption requests (AES-256 default; KMS when configured).
- Asynchronous ingestion queue and worker, ClamAV INSTREAM malware scanning, retry limits and stale-worker lease recovery.
- OCR fallback for scanned pages in PDF documents using Tesseract and Poppler.
- OIDC JWT validation and database-backed tenant membership resolution when OIDC is configured.
- Soft-delete lifecycle with a configurable-in-code 30-day grace period and a physical database/object-store purge worker.
- Bounded LangGraph RAG workflow with query intent routing, transient-only retrieval retry, grounded answer adapter, explicit model abstention and exact chunk citation provenance checks.
- Versioned 125-case synthetic SaaS retrieval dataset, 10-document fictional corpus, reproducible lexical-baseline benchmark runner, and Recall@k/MRR@k/nDCG@k regression tests.
- Unit/API tests and PostgreSQL integration tests are wired into GitHub Actions.

## Important behavior and limitations

- If `S3_BUCKET` is absent, the API uses the local synchronous/in-memory demonstration path; the durable asynchronous endpoint requires object storage.
- If no embedding key is configured, indexing continues without dense vectors and retrieval falls back to sparse full-text search. The document can be searchable, but it is not dense-indexed.
- Reranking is opt-in and does not run unless its model and dependencies are configured.
- The 125-case benchmark is a synthetic lexical-only baseline over a fixed 10-document corpus. It is not a measured dense-vector/PostgreSQL hybrid benchmark, answer-faithfulness evaluation, claim-level citation entailment test, or production dataset. CI runs the benchmark and reports metrics; inspect the run for the current revision before quoting measured values.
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
