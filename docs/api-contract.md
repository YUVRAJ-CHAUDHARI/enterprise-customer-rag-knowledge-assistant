# API Contract (Demo v0.1)

Base URL: `http://localhost:8000`

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | No | Health and demo-mode status |
| POST | `/auth/demo-login` | No | Issue a short-lived demo bearer token |
| POST | `/chat` | Bearer | Tenant-scoped retrieval, answer and citations |
| GET | `/customers/{customer_id}` | Bearer | Authorized customer context |
| POST | `/tickets` | Bearer + Idempotency-Key | Submit a customer-scoped escalation for approval (202) |
| GET | `/tickets` | Bearer | List completed tickets in the authenticated tenant |
| POST | `/agent/tools/execute` | Bearer + Idempotency-Key | Submit allow-listed agent actions, including ticket creation |
| GET | `/agent/approvals` | Bearer | List tenant approval requests |
| POST | `/agent/approvals/{approval_id}/decision` | Tenant-admin Bearer | Approve/reject a request; requester cannot approve own action |

## Login

Request: `{"email":"agent@northstar.demo","password":"northstar-demo"}`

Response: `{"access_token":"...","token_type":"bearer","profile":{"email":"...","role":"support_agent","tenant_id":"tenant-northstar"}}`

## Chat

Request: `{"question":"How do I enable SSO?"}`

Response includes `answer`, `citations[]`, `abstained`, `reason`, and a demo conversation ID. Citation fields: document ID, title, version, section, lexical relevance score.

## Customer context

Customer records are filtered by the authenticated tenant. Customer-role users can access only the customer ID mapped into their authenticated identity claims. Support roles can access records in their tenant.

## Ticket escalation

Request body: `{"customer_id":"customer-maya","subject":"SSO outage","description":"Users cannot sign in."}`. Requires a support role and an `Idempotency-Key` header of at least 12 characters. The endpoint submits a `ticket.create` approval request and returns HTTP 202 with the approval record. It does not create a ticket immediately. A different tenant administrator must approve the request; only then does the ticketing adapter create one persistent ticket. Replaying the same key within the tenant returns the same approval request. Completed ticket listing is tenant-scoped.

## Error semantics

- 400: invalid request or missing idempotency key
- 401: missing, invalid or expired bearer token
- 403: authenticated identity lacks permission
- 404: customer does not exist in the caller's tenant (avoids cross-tenant existence disclosure)
- 409: approval is no longer pending or has expired\n- 422: request validation error\n- 503: database, provider or downstream tool is temporarily unavailable

## Production follow-up

OIDC validation, database-backed tenant membership, transaction-local tenant context, RLS, approval persistence and tenant-scoped ticket storage are implemented. Remaining production work is hosted IdP lifecycle, live downstream provider contracts, durable conversation persistence and operational security review. Never trust tenant or customer IDs supplied by the LLM.


When TICKETING_API_BASE_URL is configured, the adapter expects the provider contract GET /v1/tickets with Authorization: Bearer and X-Tenant-ID headers plus limit=100. The response may be an array or an object containing a tickets array. The adapter projects only id, subject, description, status and priority. This contract is unit-tested with a mock provider; a live provider integration remains unvalidated.
