# Implementation Status

This repository contains a research-led portfolio implementation. Status is intentionally separated from design intent.

## Implemented in this branch

- FastAPI demo API with health, demo login, tenant-scoped knowledge answers, customer context and ticket escalation endpoints.
- HMAC-signed short-lived demo access tokens.
- Synthetic Northstar and BluePeak tenants and fictional customer/document records.
- Tenant-filtered lexical retrieval over the original fixture corpus with source/version/section citations and abstention.
- PDF/DOCX knowledge ingestion module: PDF page text, DOCX paragraphs/headings/tables, chunking with overlap and provenance.
- Optional OpenAI-compatible 1536-dimensional embedding adapter; missing credentials explicitly falls back to sparse retrieval.
- BM25-style sparse ranking, cosine dense ranking and reciprocal-rank fusion when vectors are available.
- Authenticated knowledge upload, listing and search endpoints with tenant scope taken from the signed demo principal.
- SHA-256 duplicate detection within tenant, 10 MB upload cap and file-extension allow-list.
- Customer ownership checks and tenant boundary checks in API routes.
- Role-gated, idempotent mock ticket creation.
- React + TypeScript support workspace with login, assistant, citations, customer context and escalation views.
- Backend API and knowledge-pipeline tests covering extraction, chunking, retrieval fusion, duplicate handling, tenant isolation and upload validation.

## Explicit limitations

- Demo data, uploaded document metadata and chunks are held in process memory; restart clears them.
- The knowledge pipeline is exposed through dedicated knowledge endpoints; the existing chat endpoint still uses its original synthetic fixture corpus.
- PostgreSQL/pgvector schema exists, but document and chunk repositories are not wired to it; the knowledge pipeline is not durable or suitable for multiple API replicas.
- Semantic embeddings require an explicitly configured OpenAI-compatible API key. Without it, search is sparse-only. No embeddings are fabricated.
- PDF support extracts embedded text only. Scanned PDFs need an OCR adapter.
- Retrieval is a portfolio BM25-like sparse implementation plus optional cosine dense ranking and RRF; no production reranker, calibrated thresholds or measured benchmark is claimed.
- No external LLM is called. The current chat answer generator is deterministic.
- No production SSO, refresh-token rotation, external customer-provider integration, external ticketing integration, malware scanning, durable ingestion workers, production deployment or complete deletion lifecycle is included.
- The JWT secret and demo credentials are for local demonstration only.
- Database RLS integration and least-privilege runtime-role tests remain separate work.

## Local run

Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload
pytest -q
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL. The API defaults to http://localhost:8000.

## Knowledge pipeline

See [Knowledge Pipeline](knowledge-pipeline.md) for ingestion, chunking, embedding, hybrid retrieval API, configuration and limitations.

## Demo credentials

- Support agent: `agent@northstar.demo` / `northstar-demo`
- Customer: `maya@northstar.demo` / `maya-demo`
- BluePeak agent: `agent@bluepeak.demo` / `bluepeak-demo`

These credentials are intentionally public demo credentials. Never reuse them outside the synthetic demo.