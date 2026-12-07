# PostgreSQL data foundation

## Local startup

1. Copy `.env.example` to `.env` and set unique strong local-only passwords.
2. Run `docker compose up -d db`. On an empty data volume PostgreSQL initializes the schema, then provisions `app_runtime` as a non-owner, non-superuser, `NOBYPASSRLS` login.
3. The API container connects using `app_runtime`, not the bootstrap account.
4. Inspect startup with `docker compose logs db` and verify role flags with `docker compose exec db psql -U postgres -d support_assistant -c '\\du+'`.

Init scripts execute only for an empty data volume. For a disposable local reset, `docker compose down -v` deletes the database volume; then start it again.

## Versioned migrations

- `migrations/0001_initial_schema.sql` is the initial schema baseline.
- `migrations/0002_runtime_role.sql` defines role attributes and grants.
- `migrate.py` applies numbered migrations once and records them in `schema_migrations`.
- Set `MIGRATION_DATABASE_URL` to a dedicated migration/admin connection and run `python database/migrate.py`. Never use `app_runtime` for migrations.
- Never edit an applied migration; add a new numbered SQL file.

## Tenant-safe access pattern

Authenticate the user and verify active tenant membership before opening a tenant transaction. Use only the verified tenant identifier:

```python
with tenant_transaction(verified_tenant_id) as connection:
    rows = connection.execute(text("SELECT id FROM customers"))
```

The helper uses transaction-local `set_config('app.tenant_id', ..., true)`; context resets on commit/rollback and cannot leak between pooled transactions. Never accept tenant IDs from request bodies, prompts, retrieved content or model output.

## Security model and tests

- Runtime role is not superuser, database/table owner, or `BYPASSRLS`; it has no schema-creation or migration-ledger access.
- RLS is enabled and forced on tenant-owned tables.
- Missing tenant context exposes no tenant rows; cross-tenant writes are rejected.
- RLS is not a substitute for membership, role, customer assignment or document ACL checks in the API.
- CI runs `database/tests/test_rls.py` as the actual runtime role. Variables: `DATABASE_ADMIN_URL` (fixture setup/cleanup only) and `DATABASE_URL` (runtime role).
- Locally run `pip install 'psycopg[binary]>=3.2,<4' pytest` then `pytest -q database/tests/test_rls.py` after provisioning a clean database and roles.

## Current implementation boundary

The schema, numbered SQL migrations, migration runner, runtime connection helper and RLS integration tests are included. The FastAPI demo endpoints still use in-memory fixtures; the next persistence step must migrate API repositories/services to PostgreSQL and verify membership before setting tenant context. This branch is not production-ready.
