# PostgreSQL data foundation

## Local startup

1. Copy .env.example to .env and set unique strong local-only passwords.
2. Run docker compose up -d db. On an empty data volume PostgreSQL initializes the schema and provisions app_runtime as a non-owner, non-superuser, NOBYPASSRLS login.
3. The API container connects using app_runtime, not the bootstrap account.
4. Inspect startup with docker compose logs db and verify role flags with docker compose exec db psql -U postgres -d support_assistant -c '\\du+'.

## Versioned migrations

- 0001_initial_schema.sql is the initial PostgreSQL + pgvector schema.
- 0002_runtime_role.sql defines role attributes and least-privilege grants.
- 0003_seed_demo_tenants.sql creates stable UUID tenant records for the fictional demo identities.
- migrate.py applies numbered migrations once and records them in schema_migrations.
- Set MIGRATION_DATABASE_URL to a dedicated migration/admin connection and run python database/migrate.py. Never use app_runtime for migrations.
- Never edit an applied migration; add a new numbered SQL file.

## Knowledge pipeline persistence

When DATABASE_URL is configured, the API automatically uses PostgresKnowledgeStore:
- documents stores the logical document and current version pointer.
- document_versions stores immutable checksum, parser/chunking profile and ingestion status.
- document_chunks stores extracted text, page/section provenance, generated tsvector and optional 1536-dimension pgvector embedding.
- document_role_grants limits retrieval to tenant_admin and support_agent roles by default.
- ingestion_jobs records successful ingest and soft-delete lifecycle events.
- Re-uploading identical content in the same tenant is idempotent. Uploading changed content under the same filename creates a new immutable version.
- Search combines PostgreSQL full-text ranking and pgvector cosine ranking using Reciprocal Rank Fusion. If no embedding key is configured, it falls back to PostgreSQL full-text search.
- DELETE /knowledge/documents/{document_id} marks the document and its versions deleted; content remains retained for audit/retention until a separate purge policy is implemented.

The API persists extracted text and metadata in PostgreSQL. storage_uri is an inline://sha256 reference; original PDF/DOCX binary objects are not retained. Add encrypted object storage before production use.

## Tenant-safe access pattern

Authenticate the user and verify active tenant membership before opening a tenant transaction. This demo maps its signed synthetic users to two fixed tenant UUIDs; production authentication must resolve tenant membership from the database. tenant_transaction sets app.tenant_id transaction-locally and resets it on commit/rollback. Never accept tenant IDs from request bodies, prompts, retrieved content or model output.

## Security and tests

- app_runtime is not a superuser, table owner, or BYPASSRLS role.
- Tenant-owned tables use ENABLE and FORCE ROW LEVEL SECURITY.
- Runtime role has no schema creation or migration ledger access.
- RLS is a backstop, not a replacement for role, customer assignment and document ACL checks.
- CI runs RLS tests and PostgreSQL knowledge persistence tests using DATABASE_URL as app_runtime and DATABASE_ADMIN_URL only for fixture administration.

This is a portfolio demo foundation, not a production deployment. The API's demo login credentials and JWT secret must be replaced; uploaded originals are not retained; OCR, malware scanning, object storage, async workers and production SSO remain future work.
