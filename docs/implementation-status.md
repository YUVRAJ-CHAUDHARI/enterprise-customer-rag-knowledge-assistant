# Implementation Status

This repository contains a research-led portfolio implementation. Status is intentionally separated from design intent.

## Implemented in this branch

- FastAPI demo API with health, demo login, tenant-scoped knowledge answers, customer context and ticket escalation endpoints.
- HMAC-signed short-lived demo access tokens and synthetic Northstar/BluePeak tenant identities.
- PDF/DOCX extraction, heading/table parsing, page and section provenance, overlapping chunking and SHA-256 deduplication.
- Optional 1536-dimensional OpenAI-compatible embeddings.
- PostgreSQL document, immutable-version, chunk, vector and ingestion-job persistence when DATABASE_URL is configured.
- PostgreSQL English full-text search plus optional pgvector cosine search fused with Reciprocal Rank Fusion.
- Tenant-local database transactions, RLS-backed row filtering and document-role grants for support_staff roles.
- Version-aware re-ingestion, current-version search and soft-delete lifecycle.
- Authenticated upload/list/search/delete APIs; support chat uses indexed chunks when present and returns chunk/document citations.
- In-memory fallback for local tests when DATABASE_URL is absent.
- Existing React + TypeScript support workspace, synthetic customer context and mock escalation.
- Backend unit/API tests plus PostgreSQL RLS and persistence integration tests in CI.

## Explicit limitations

- Demo authentication maps synthetic users to fixed tenant UUIDs; production OIDC and database membership resolution are not implemented.
- Original file binaries are not retained; the current storage URI is an inline checksum reference. Encrypted object storage is required for production.
- Scanned PDF OCR, malware scanning, durable background workers, retries and extraction sandboxing are not included.
- Chat answer synthesis is deterministic, not an external LLM call. No reranker, retrieval calibration or measured benchmark is claimed.
- Soft deletion hides data from the application but does not implement retention/purge or external object-store deletion.
- In-memory fallback is process-local and not suitable for multi-replica production use.
- Customer-specific document ACLs and production authorization policy are not implemented.
- JWT secret and demo credentials are local demonstration values only.

## Local run

Backend:

    cd backend
    python -m venv .venv
    pip install -e ".[dev]"
    uvicorn app.main:app --reload
    pytest -q

For PostgreSQL-backed local execution, configure DATABASE_URL for the non-owner app_runtime role and apply the numbered migrations using a separate MIGRATION_DATABASE_URL.

Frontend:

    cd frontend
    npm install
    npm run dev

## Knowledge pipeline

See [Knowledge Pipeline](knowledge-pipeline.md) for API usage, database storage, hybrid retrieval, configuration, versioning, deletion and remaining production gaps.

## Demo credentials

- Support agent: agent@northstar.demo / northstar-demo
- Customer: maya@northstar.demo / maya-demo
- BluePeak agent: agent@bluepeak.demo / bluepeak-demo

These are intentionally public synthetic demo credentials. Never reuse them outside the demo.
