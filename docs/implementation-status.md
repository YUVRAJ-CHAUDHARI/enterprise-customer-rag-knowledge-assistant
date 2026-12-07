# Implementation Status

This repository contains a research-led portfolio implementation. Status is intentionally separated from design intent.

## Implemented in this branch

- FastAPI demo API with health, demo login, tenant-scoped knowledge answers, customer context and ticket escalation endpoints.
- HMAC-signed short-lived demo access tokens.
- Synthetic Northstar and BluePeak tenants and fictional customer/document records.
- Tenant-filtered lexical retrieval with source/version/section citations and abstention when no evidence is found.
- Customer ownership checks and tenant boundary checks in API routes.
- Role-gated, idempotent mock ticket creation.
- React + TypeScript support workspace with login, assistant, citations, customer context and escalation views.
- Backend API tests for login, citations, abstention, customer authorization, tenant scoping and ticket idempotency.

## Explicit limitations

- Demo data and tickets are held in process memory; restart clears them.
- Retrieval is lexical and deterministic, not dense/sparse hybrid retrieval.
- No external LLM is called. The answer generator is deterministic to make the demo safe and reproducible.
- The existing PostgreSQL schema is a design/database foundation; this demo API does not yet persist application records to it.
- The JWT secret and demo credentials are for local demonstration only.
- No production SSO, refresh-token rotation, customer-provider integration, external ticketing integration, or production deployment is included.
- API-level tenant checks are implemented in this demo; database RLS integration and least-privilege runtime-role tests remain separate work.

## Local run

Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload
pytest
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL. The API defaults to http://localhost:8000.

## Demo credentials

- Support agent: `agent@northstar.demo` / `northstar-demo`
- Customer: `maya@northstar.demo` / `maya-demo`
- BluePeak agent: `agent@bluepeak.demo` / `bluepeak-demo`

These credentials are intentionally public demo credentials. Never reuse them outside the synthetic demo.
