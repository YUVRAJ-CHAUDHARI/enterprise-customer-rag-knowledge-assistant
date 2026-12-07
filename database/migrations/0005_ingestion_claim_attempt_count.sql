-- Fix the ingestion claim contract to include retry count and reclaim abandoned worker leases.
DROP FUNCTION IF EXISTS app.claim_ingestion_job();
-- Keep this as a new migration: never rewrite an already-applied migration.
CREATE OR REPLACE FUNCTION app.claim_ingestion_job()
RETURNS TABLE(
  job_id uuid,
  tenant_id uuid,
  document_id uuid,
  version_id uuid,
  storage_uri text,
  attempt_count integer
)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, app
AS $$
BEGIN
  UPDATE public.ingestion_jobs
     SET status = 'failed',
         finished_at = now(),
         error_code = 'MAX_ATTEMPTS_EXCEEDED',
         error_summary = 'Worker lease expired after the maximum number of attempts'
   WHERE job_type IN ('ingest', 'reindex')
     AND status = 'running'
     AND started_at < now() - interval '15 minutes'
     AND attempt_count >= 3;

  RETURN QUERY
  WITH candidate AS (
    SELECT j.id
    FROM public.ingestion_jobs j
    WHERE j.job_type IN ('ingest', 'reindex')
      AND (
        (j.status = 'queued' AND j.attempt_count < 3)
        OR (j.status = 'running' AND j.started_at < now() - interval '15 minutes'
            AND j.attempt_count < 3)
      )
    ORDER BY j.created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
  ), claimed AS (
    UPDATE public.ingestion_jobs j
       SET status = 'running',
           attempt_count = j.attempt_count + 1,
           started_at = now(),
           finished_at = NULL
      FROM candidate c
     WHERE j.id = c.id
    RETURNING j.id, j.tenant_id, j.document_id, j.document_version_id, j.attempt_count
  )
  SELECT c.id, c.tenant_id, c.document_id, c.document_version_id,
         v.storage_uri, c.attempt_count
  FROM claimed c
  JOIN public.document_versions v
    ON v.tenant_id = c.tenant_id
   AND v.id = c.document_version_id;
END
$$;

REVOKE ALL ON FUNCTION app.claim_ingestion_job() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.claim_ingestion_job() TO app_worker;
REVOKE EXECUTE ON FUNCTION app.claim_ingestion_job() FROM app_runtime;

COMMENT ON FUNCTION app.claim_ingestion_job() IS
'Atomically claims one queued ingestion job across tenants using SKIP LOCKED and returns the incremented attempt count.';
