# Local PostgreSQL database

## Requirements

- Docker Engine and Docker Compose plugin
- PostgreSQL 16 image with pgvector (provided by the Compose service)

## Start from a clean local database

1. Copy the environment template:

   ```bash
   cp .env.example .env
   ```

2. Set a strong local password in `.env`. Keep `.env` out of Git.

3. Start PostgreSQL:

   ```bash
   docker compose up -d db
   docker compose ps
   docker compose logs -f db
   ```

The schema is mounted as the PostgreSQL image's first-initialization script. It runs only when the named data volume is first created.

## Connect and verify

   ```bash
   docker compose exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
   ```

Inside psql:

   ```sql
   SELECT extname FROM pg_extension WHERE extname = 'vector';
   SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename;
   SELECT schemaname, tablename, rowsecurity, forc e
   FROM pg_tables
   WHERE schemaname = 'public';
   ```

For RLS flags, use this valid query instead of the abbreviated example above:

   ```sql
   SELECT c.relname AS table_name,
          c.relrowsecurity AS rls_enabled,
          c.relforcerowsecurity AS rls_forced
   FROM pg_class c
   JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE n.nspname = 'public' AND c.relkind = 'r'
   ORDER BY c.relname;
   ```

## Important initialization and security notes

- Initialization scripts execute only for an empty PostgreSQL data directory. Editing `database/schema.sql` later does not automatically migrate an existing volume.
- For a disposable local reset only, run `docker compose down -v` and then `docker compose up -d db`. This permanently deletes the local database volume.
- The Compose credentials are for local development only. Do not reuse them in a shared or production environment.
- The initial Compose service uses one bootstrap database role for convenience. Before exposing an application, create a dedicated non-owner runtime role with no `BYPASSRLS`, grant only required privileges, and keep migration credentials separate.
- Tenant RLS requires the API to authenticate a user, verify active membership, then set `app.tenant_id` transaction-locally. Never accept a tenant ID from the prompt, LLM output, or an untrusted request body.
- The `tenants` registry has a special policy keyed on `id`; other tenant-owned tables use `tenant_id`.
- The initial embedding column is `vector(1536)`. Select a matching embedding model or change the schema and rebuild indexes before ingestion.
- The SQL file is an initial schema baseline. Production readiness still requires reviewed migrations, runtime grants, tenant provisioning, authorization integration tests, backups, retention and privacy workflows.
