# API Contract (Demo v0.1)

Base URL: `http://localhost:8000`

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | No | Health and demo-mode status |
| POST | `/auth/demo-login` | No | Issue a short-lived demo bearer token |
| POST | `/chat` | Bearer | Tenant-scoped retrieval, answer and citations |
| GET | `/customers/{customer_id}` | Bearer | Authorized customer context |
| POST | `/tickets` | Bearer + Idempotency-Key | Create/replay a mock escalation |

## Login

Request: `{"email":"agent@northstar.demo","password":"northstar-demo"}`

Response: `{"access_token":"...","token_type":"bearer","profile":{"email":"...","role":"support_agent","tenant_id":"tenant-northstar"}}`

## Chat

Request: `{"question":"How do I enable SSO?"}`

Response includes `answer`, `citations[]`, `abstained`, `reason`, and a demo conversation ID. Citation fields: document ID, title, version, section, lexical relevance score.

## Customer context

Customer records are filtered by the authenticated tenant. Customer-role users can access only the customer ID mapped into their authenticated identity claims. Support roles can access records in their tenant.

## Ticket escalation

Requires a support role and an `Idempotency-Key` header of at least 12 characters. Replaying the same key within the tenant returns the original mock ticket rather than creating another one.

## Error semantics

- 400: invalid request or missing idempotency key
- 401: missing, invalid or expired bearer token
- 403: authenticated identity lacks permission
- 404: customer does not exist in the caller's tenant (avoids cross-tenant existence disclosure)
- 422: request validation error

## Production follow-up

Replace demo login with OIDC, bind identity to verified tenant membership, use transaction-local tenant context for PostgreSQL RLS, and persist conversations/tickets through repository adapters. Never trust tenant or customer IDs supplied by the LLM.
