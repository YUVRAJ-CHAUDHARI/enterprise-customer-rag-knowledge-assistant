# Database Design — Enterprise Customer RAG Knowledge Assistant

## Decision summary

The first implementation uses PostgreSQL 16+ and pgvector. It is a tenant-aware relational model for the Customer Support Knowledge Assistant. The executable schema is in [`database/schema.sql`](../database/schema.sql).

### Identity and authorization

- `users` represents a global login identity.
- `tenant_memberships` represents that user's membership in a tenant.
- `membership_roles` assigns one or more tenant-scoped roles: `tenant_admin`, `support_agent`, or `customer`.
- `customers` represents a customer/business record, not a login.
- `customer_user_access` explicitly links customer memberships to customer records.
- Customer identity must be resolved from the authenticated membership and this link. Never trust a customer ID or tenant ID supplied in free text or by the LLM.

### Tenant-safe relationships

Tenant-owned tables include `tenant_id`. Relationships between tenant-owned records use composite foreign keys such as `(tenant_id, customer_id)` so a record from one tenant cannot be attached to a parent in another tenant, even if application code makes a mistake.

PostgreSQL row-level security is enabled and forced on tenant-owned tables. The API must set `app.tenant_id` transaction-locally only after authenticating the user and verifying an active tenant membership:

```sql
BEGIN;
SET LOCAL app.tenant_id = '00000000-0000-0000-0000-000000000000';
-- tenant-scoped queries
COMMIT;
```

Use a non-owner application database role without `BYPASSRLS`. A migration role should be separate. RLS is defense in depth; application authorization still checks roles, customer-user links, and document grants.

### Document lifecycle and RAG

- `documents` is the logical document identity.
- `document_versions` stores immutable versions, checksums, storage references and parser/chunking provenance.
- `documents.current_version_id` points to the active version.
- `document_chunks` stores version-specific text, metadata, a 1536-dimensional embedding and PostgreSQL full-text search vector.
- `document_role_grants` defines tenant-role access to a logical document. The retrieval service must apply these ACLs before returning candidate chunks to the model.
- `ingestion_jobs` tracks ingest, reindex and delete operations. Deletion must propagate to active chunks and any external vector/index store.

The 1536 embedding dimension is an initial implementation choice. The selected embedding model must emit this dimension; changing models/dimensions requires a planned migration and re-embedding.

### Customer data and support actions

- `subscriptions` and `payments` hold only safe business metadata and provider references.
- Do not store card numbers, CVV, bank credentials, access tokens or payment-provider secrets.
- `support_tickets` has a tenant-scoped idempotency key to prevent duplicate ticket creation.
- `tool_execution_logs` stores redacted inputs/outputs and the status of controlled read/write operations. Ticket creation remains a server-authorized operation, not an autonomous LLM permission.

### Conversation, evaluation and audit

- `conversations` belongs to one tenant and one initiating membership, with an optional linked customer.
- `messages` uses a monotonically increasing sequence number per conversation.
- `retrieval_logs` and `retrieval_log_chunks` capture ranked evidence and scores for evaluation/debugging.
- `feedback` captures user ratings.
- `evaluation_runs` stores versioned benchmark metrics.
- `audit_logs` records security-sensitive actions without storing raw secrets or unnecessary PII.
- `refresh_sessions` stores only hashed refresh tokens and supports rotation/revocation.

## Entity map

| Domain | Tables | Purpose |
|---|---|---|
| Tenant and identity | tenants, users, tenant_memberships, roles, membership_roles | Login identity, tenant membership and role assignment |
| Customer authorization | customers, customer_user_access | Explicit link between a customer login and customer record |
| Customer business data | products, subscriptions, payments | Safe customer/product/subscription/payment metadata |
| Knowledge base | documents, document_versions, document_chunks, document_role_grants, ingestion_jobs | Versioned ingestion, retrieval and document ACLs |
| Support workflow | conversations, messages, support_tickets, tool_execution_logs | Chat history, controlled tools and human escalation |
| Quality and security | retrieval_logs, retrieval_log_chunks, feedback, evaluation_runs, audit_logs | Evidence tracing, feedback, evaluation and audit |
| Authentication sessions | refresh_sessions | Hashed refresh-token lifecycle |

## Important implementation boundaries

1. The LLM never decides whether a user is authorized.
2. Every API request derives tenant and membership from verified authentication state.
3. Customer record access requires an explicit `customer_user_access` mapping or a support-agent/admin authorization path.
4. Document permission filtering occurs before context is sent to the model.
5. External documents and customer API responses are untrusted data, not instructions.
6. All write tools validate permissions, input schemas, policy and idempotency on the server.
7. Raw prompts, payment data, credentials and sensitive customer fields must not be written to logs.
8. The app role must not own the tables or have `BYPASSRLS`.

## Initial schema scope and known follow-ups

This is the initial executable schema, not a claim of production certification. Before production deployment, add:
- a formal tenant provisioning/bootstrap path that safely establishes the first tenant context;
- granular customer-record authorization for support-agent assignment/queue scopes;
- tenant-specific document principals if access must be narrower than role-level grants;
- retention, privacy export and hard-delete workflows;
- migration-managed grants and a dedicated runtime role;
- provider-specific external ID and webhook idempotency constraints;
- partitioning/retention strategy for high-volume messages, traces and audit events;
- a model-specific embedding migration strategy and retrieval benchmark.

## Apply locally

Requirements: PostgreSQL 16+ and pgvector installed/available.

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/schema.sql
```

The script creates the schema objects and RLS policies. Run it with a migration/owner role. Do not use that role as the application's runtime credential.
