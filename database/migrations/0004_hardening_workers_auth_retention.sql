-- OIDC membership lookup, isolated worker claims and scheduled retention.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS purge_after timestamptz;
CREATE INDEX IF NOT EXISTS ix_documents_purge_after
  ON documents(purge_after) WHERE lifecycle_status = 'deleted';

CREATE OR REPLACE FUNCTION app.resolve_membership(
  p_subject text, p_provider text, p_tenant_slug text
)
RETURNS TABLE(tenant_id uuid, membership_id uuid, user_id uuid, role_code varchar)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
  SELECT t.id, m.id, u.id, mr.role_code
  FROM public.users u
  JOIN public.tenant_memberships m ON m.user_id = u.id AND m.status = 'active'
  JOIN public.tenants t ON t.id = m.tenant_id AND t.status = 'active'
  JOIN public.membership_roles mr ON mr.tenant_id = m.tenant_id AND mr.membership_id = m.id
  WHERE u.provider_subject = p_subject
    AND u.identity_provider = p_provider
    AND u.status = 'active'
    AND t.slug = p_tenant_slug
  ORDER BY CASE mr.role_code WHEN 'tenant_admin' THEN 1 WHEN 'support_agent' THEN 2 ELSE 3 END
  LIMIT 1
$$;
REVOKE ALL ON FUNCTION app.resolve_membership(text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.resolve_membership(text,text,text) TO app_runtime;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_worker') THEN
    CREATE ROLE app_worker LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
      NOINHERIT NOREPLICATION NOBYPASSRLS;
  END IF;
END
$$;
ALTER ROLE app_worker NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE support_assistant TO app_worker;
GRANT USAGE ON SCHEMA public, app TO app_worker;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  tenants, tenant_memberships, membership_roles, customers, customer_user_access,
  products, subscriptions, payments, documents, document_versions, document_chunks,
  document_role_grants, ingestion_jobs, conversations, messages, support_tickets,
  tool_execution_logs, retrieval_logs, retrieval_log_chunks, feedback,
  evaluation_runs, audit_logs, refresh_sessions TO app_worker;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_worker;

CREATE OR REPLACE FUNCTION app.claim_ingestion_job()
RETURNS TABLE(job_id uuid, tenant_id uuid, document_id uuid, version_id uuid, storage_uri text, attempt_count integer)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
BEGIN
  RETURN QUERY
  WITH candidate AS (
    SELECT j.id FROM public.ingestion_jobs j
    WHERE j.job_type IN ('ingest','reindex') AND j.status = 'queued'
    ORDER BY j.created_at
    FOR UPDATE SKIP LOCKED LIMIT 1
  ), claimed AS (
    UPDATE public.ingestion_jobs j
       SET status = 'running', attempt_count = attempt_count + 1, started_at = now()
      FROM candidate c WHERE j.id = c.id
    RETURNING j.id, j.tenant_id, j.document_id, j.document_version_id, j.attempt_count
  )
  SELECT c.id, c.tenant_id, c.document_id, c.document_version_id, v.storage_uri, c.attempt_count
  FROM claimed c
  JOIN public.document_versions v
    ON v.tenant_id = c.tenant_id AND v.id = c.document_version_id;
END
$$;
REVOKE ALL ON FUNCTION app.claim_ingestion_job() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_ingestion_job() TO app_worker;

CREATE OR REPLACE FUNCTION app.claim_retention_candidate()
RETURNS TABLE(tenant_id uuid, document_id uuid, storage_uris text[])
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
BEGIN
  RETURN QUERY
  WITH candidate AS (
    SELECT d.id, d.tenant_id FROM public.documents d
    WHERE d.lifecycle_status = 'deleted'
      AND d.purge_after IS NOT NULL AND d.purge_after <= now()
    ORDER BY d.purge_after FOR UPDATE SKIP LOCKED LIMIT 1
  ), claimed AS (
    UPDATE public.documents d SET lifecycle_status = 'deleting'
    FROM candidate c WHERE d.id = c.id AND d.tenant_id = c.tenant_id
    RETURNING d.id, d.tenant_id
  )
  SELECT c.tenant_id, c.id,
         COALESCE(array_agg(v.storage_uri) FILTER (WHERE v.storage_uri IS NOT NULL), ARRAY[]::text[])
  FROM claimed c
  LEFT JOIN public.document_versions v
    ON v.tenant_id = c.tenant_id AND v.document_id = c.id
  GROUP BY c.tenant_id, c.id;
END
$$;
REVOKE ALL ON FUNCTION app.claim_retention_candidate() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_retention_candidate() TO app_worker;
REVOKE EXECUTE ON FUNCTION app.claim_ingestion_job() FROM app_runtime;
REVOKE EXECUTE ON FUNCTION app.claim_retention_candidate() FROM app_runtime;

COMMENT ON FUNCTION app.resolve_membership(text,text,text) IS
'Constrained OIDC subject + provider + tenant-slug membership resolver.';
COMMENT ON FUNCTION app.claim_ingestion_job() IS
'Atomically claims one queued ingestion job across tenants using SKIP LOCKED.';
COMMENT ON FUNCTION app.claim_retention_candidate() IS
'Atomically marks one expired deleted document as deleting for physical purge.';
