-- Apply as the controlled migration administrator after the initial schema.
-- Password is provisioned out-of-band; never commit credentials to migration files.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN
    CREATE ROLE app_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
  END IF;
END $$;
ALTER ROLE app_runtime NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE support_assistant TO app_runtime;
GRANT USAGE ON SCHEMA public, app TO app_runtime;
GRANT SELECT ON TABLE users, roles TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  tenants, tenant_memberships, membership_roles, customers, customer_user_access,
  products, subscriptions, payments, documents, document_versions, document_chunks,
  document_role_grants, ingestion_jobs, conversations, messages, support_tickets,
  tool_execution_logs, retrieval_logs, retrieval_log_chunks, feedback,
  evaluation_runs, audit_logs, refresh_sessions TO app_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_runtime;
GRANT EXECUTE ON FUNCTION app.current_tenant_id() TO app_runtime;
-- Deliberately no privileges on schema_migrations and no default table grants.
