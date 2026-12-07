#!/bin/sh
set -eu
: "${APP_DB_PASSWORD:?APP_DB_PASSWORD must be set for the runtime role}"
export PGPASSWORD="${POSTGRES_PASSWORD}"
python3 - <<'PY'
import os
import psycopg
from psycopg import sql

conninfo = (
    f"host=127.0.0.1 dbname={os.environ['POSTGRES_DB']} "
    f"user={os.environ['POSTGRES_USER']} password={os.environ['POSTGRES_PASSWORD']}"
)
with psycopg.connect(conninfo, autocommit=True) as connection:
    connection.execute("""
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
            CREATE ROLE app_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
              NOINHERIT NOREPLICATION NOBYPASSRLS;
          END IF;
        END $$;
    """)
    connection.execute("""
        ALTER ROLE app_runtime NOSUPERUSER NOCREATEDB NOCREATEROLE
          NOINHERIT NOREPLICATION NOBYPASSRLS
    """)
    connection.execute(
        sql.SQL("ALTER ROLE app_runtime PASSWORD {}").format(
            sql.Literal(os.environ["APP_DB_PASSWORD"])
        )
    )
    connection.execute("GRANT CONNECT ON DATABASE support_assistant TO app_runtime")
    connection.execute("GRANT USAGE ON SCHEMA public, app TO app_runtime")
    connection.execute("GRANT SELECT ON TABLE users, roles TO app_runtime")
    connection.execute("""
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
          tenants, tenant_memberships, membership_roles, customers, customer_user_access,
          products, subscriptions, payments, documents, document_versions, document_chunks,
          document_role_grants, ingestion_jobs, conversations, messages, support_tickets,
          tool_execution_logs, retrieval_logs, retrieval_log_chunks, feedback,
          evaluation_runs, audit_logs, refresh_sessions TO app_runtime
    """)
    connection.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_runtime")
    connection.execute("GRANT EXECUTE ON FUNCTION app.current_tenant_id() TO app_runtime")
PY
