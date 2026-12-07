-- Customer Support Knowledge Assistant
-- PostgreSQL 16+ with pgvector. Run with a database role allowed to create extensions.
-- Application transactions MUST set app.tenant_id after authenticating the request:
--   SET LOCAL app.tenant_id = '<tenant-uuid>';
-- Never accept tenant_id from an untrusted request body or from the LLM.

BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS app;

CREATE OR REPLACE FUNCTION app.current_tenant_id()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
  SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
$$;

CREATE TABLE tenants (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name varchar(160) NOT NULL,
  slug varchar(100) NOT NULL UNIQUE,
  status varchar(20) NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'suspended', 'deleted')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, slug)
);

-- A user is a global login identity. Tenant-specific permissions live on memberships.
CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email varchar(320) NOT NULL,
  password_hash text,
  display_name varchar(160),
  identity_provider varchar(40) NOT NULL DEFAULT 'local',
  provider_subject varchar(255),
  status varchar(20) NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'disabled', 'pending')),
  email_verified_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email));
CREATE UNIQUE INDEX uq_users_provider_subject
  ON users(identity_provider, provider_subject)
  WHERE provider_subject IS NOT NULL;

CREATE TABLE tenant_memberships (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  status varchar(20) NOT NULL DEFAULT 'active'
    CHECK (status IN ('invited', 'active', 'suspended', 'revoked')),
  joined_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, user_id),
  UNIQUE (tenant_id, id)
);

CREATE TABLE roles (
  code varchar(40) PRIMARY KEY,
  description text NOT NULL
);
INSERT INTO roles(code, description) VALUES
  ('tenant_admin', 'Manage tenant configuration, users, documents and reporting'),
  ('support_agent', 'Handle permitted customer conversations and support tickets'),
  ('customer', 'Ask questions and access only explicitly linked customer records')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE membership_roles (
  tenant_id uuid NOT NULL,
  membership_id uuid NOT NULL,
  role_code varchar(40) NOT NULL REFERENCES roles(code) ON DELETE RESTRICT,
  granted_by_membership_id uuid,
  granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, membership_id, role_code),
  FOREIGN KEY (tenant_id, membership_id)
    REFERENCES tenant_memberships(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, granted_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id) ON DELETE RESTRICT
);

-- Customer records are not login accounts. Link a customer to one or more customer memberships.
CREATE TABLE customers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  external_ref varchar(160) NOT NULL,
  full_name varchar(200),
  email varchar(320),
  status varchar(20) NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'inactive', 'deleted')),
  attributes jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, external_ref)
);

CREATE TABLE customer_user_access (
  tenant_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  membership_id uuid NOT NULL,
  access_level varchar(20) NOT NULL DEFAULT 'self'
    CHECK (access_level IN ('self', 'delegate')),
  granted_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, customer_id, membership_id),
  FOREIGN KEY (tenant_id, customer_id)
    REFERENCES customers(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, membership_id)
    REFERENCES tenant_memberships(tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE products (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  external_ref varchar(160),
  name varchar(200) NOT NULL,
  description text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, external_ref)
);

CREATE TABLE subscriptions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  product_id uuid,
  external_ref varchar(160),
  plan_name varchar(160) NOT NULL,
  status varchar(30) NOT NULL,
  started_at timestamptz,
  current_period_start timestamptz,
  current_period_end timestamptz,
  cancelled_at timestamptz,
  source_updated_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers(tenant_id, id),
  FOREIGN KEY (tenant_id, product_id) REFERENCES products(tenant_id, id),
  UNIQUE (tenant_id, external_ref)
);

-- Store provider references and safe status/amount metadata only; never store PAN, CVV or bank credentials.
CREATE TABLE payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  subscription_id uuid,
  provider varchar(60),
  external_ref varchar(160),
  status varchar(30) NOT NULL,
  amount_minor bigint CHECK (amount_minor IS NULL OR amount_minor >= 0),
  currency char(3),
  paid_at timestamptz,
  source_updated_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers(tenant_id, id),
  FOREIGN KEY (tenant_id, subscription_id) REFERENCES subscriptions(tenant_id, id),
  UNIQUE (tenant_id, provider, external_ref)
);

CREATE TABLE documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  source_type varchar(30) NOT NULL
    CHECK (source_type IN ('upload', 'website', 'connector', 'manual')),
  source_uri text,
  title varchar(500) NOT NULL,
  current_version_id uuid,
  lifecycle_status varchar(20) NOT NULL DEFAULT 'active'
    CHECK (lifecycle_status IN ('active', 'disabled', 'deleting', 'deleted')),
  created_by_membership_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);

-- Immutable version rows preserve provenance and allow safe re-indexing/rollback.
CREATE TABLE document_versions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  version_number integer NOT NULL CHECK (version_number > 0),
  checksum_sha256 char(64) NOT NULL,
  mime_type varchar(160),
  storage_uri text NOT NULL,
  extraction_status varchar(20) NOT NULL DEFAULT 'pending'
    CHECK (extraction_status IN ('pending', 'processing', 'ready', 'failed', 'deleted')),
  chunking_profile varchar(100),
  parser_version varchar(100),
  created_by_membership_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, document_id, version_number),
  UNIQUE (tenant_id, document_id, checksum_sha256),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, created_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);
ALTER TABLE documents
  ADD CONSTRAINT fk_documents_current_version
  FOREIGN KEY (tenant_id, current_version_id)
  REFERENCES document_versions(tenant_id, id)
  DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE document_chunks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  document_version_id uuid NOT NULL,
  chunk_index integer NOT NULL CHECK (chunk_index >= 0),
  content text NOT NULL,
  token_count integer CHECK (token_count IS NULL OR token_count >= 0),
  page_number integer,
  section_path text,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  embedding vector(1536),
  search_vector tsvector GENERATED ALWAYS AS (to_tsvector('english', coalesce(content, ''))) STORED,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, document_version_id, chunk_index),
  FOREIGN KEY (tenant_id, document_version_id)
    REFERENCES document_versions(tenant_id, id) ON DELETE CASCADE
);

-- ACLs are explicit grants to tenant roles; authorization is applied before retrieval.
CREATE TABLE document_role_grants (
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  role_code varchar(40) NOT NULL REFERENCES roles(code),
  permission varchar(20) NOT NULL DEFAULT 'read'
    CHECK (permission IN ('read', 'manage')),
  granted_by_membership_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, document_id, role_code),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, granted_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);

CREATE TABLE ingestion_jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  document_id uuid,
  document_version_id uuid,
  job_type varchar(30) NOT NULL
    CHECK (job_type IN ('ingest', 'reindex', 'delete')),
  status varchar(20) NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
  attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
  error_code varchar(100),
  error_summary text,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id),
  FOREIGN KEY (tenant_id, document_version_id) REFERENCES document_versions(tenant_id, id)
);

CREATE TABLE conversations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  created_by_membership_id uuid NOT NULL,
  customer_id uuid,
  status varchar(20) NOT NULL DEFAULT 'open'
    CHECK (status IN ('open', 'resolved', 'escalated', 'closed')),
  channel varchar(30) NOT NULL DEFAULT 'web',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers(tenant_id, id)
);

CREATE TABLE messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  conversation_id uuid NOT NULL,
  sequence_no bigint NOT NULL CHECK (sequence_no > 0),
  sender_type varchar(20) NOT NULL
    CHECK (sender_type IN ('user', 'assistant', 'tool', 'system')),
  content text NOT NULL,
  content_redacted boolean NOT NULL DEFAULT false,
  model_name varchar(120),
  prompt_version varchar(100),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, conversation_id, sequence_no),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE support_tickets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  conversation_id uuid,
  assigned_to_membership_id uuid,
  external_ref varchar(160),
  subject varchar(300) NOT NULL,
  description text,
  priority varchar(20) NOT NULL DEFAULT 'normal'
    CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
  status varchar(30) NOT NULL DEFAULT 'open'
    CHECK (status IN ('open', 'in_progress', 'waiting_on_customer', 'resolved', 'closed')),
  idempotency_key varchar(160) NOT NULL,
  created_by_membership_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, idempotency_key),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers(tenant_id, id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id),
  FOREIGN KEY (tenant_id, assigned_to_membership_id)
    REFERENCES tenant_memberships(tenant_id, id),
  FOREIGN KEY (tenant_id, created_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);

CREATE TABLE tool_execution_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  conversation_id uuid NOT NULL,
  message_id uuid,
  tool_name varchar(120) NOT NULL,
  operation_type varchar(20) NOT NULL CHECK (operation_type IN ('read', 'write')),
  status varchar(20) NOT NULL
    CHECK (status IN ('requested', 'approved', 'succeeded', 'failed', 'denied')),
  idempotency_key varchar(160),
  input_redacted jsonb NOT NULL DEFAULT '{}'::jsonb,
  output_redacted jsonb,
  error_code varchar(100),
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, message_id) REFERENCES messages(tenant_id, id)
);
CREATE UNIQUE INDEX uq_tool_idempotency
  ON tool_execution_logs(tenant_id, tool_name, idempotency_key)
  WHERE idempotency_key IS NOT NULL;

CREATE TABLE retrieval_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  conversation_id uuid NOT NULL,
  message_id uuid,
  query_class varchar(80),
  retrieval_profile varchar(100),
  model_version varchar(120),
  latency_ms integer CHECK (latency_ms IS NULL OR latency_ms >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, message_id) REFERENCES messages(tenant_id, id)
);

CREATE TABLE retrieval_log_chunks (
  tenant_id uuid NOT NULL,
  retrieval_log_id uuid NOT NULL,
  chunk_id uuid NOT NULL,
  rank_position integer NOT NULL CHECK (rank_position > 0),
  dense_score double precision,
  sparse_score double precision,
  rerank_score double precision,
  PRIMARY KEY (tenant_id, retrieval_log_id, chunk_id),
  UNIQUE (tenant_id, retrieval_log_id, rank_position),
  FOREIGN KEY (tenant_id, retrieval_log_id) REFERENCES retrieval_logs(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, chunk_id) REFERENCES document_chunks(tenant_id, id)
);

CREATE TABLE feedback (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  conversation_id uuid NOT NULL,
  message_id uuid,
  submitted_by_membership_id uuid,
  rating smallint CHECK (rating BETWEEN 1 AND 5),
  category varchar(60),
  comments text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, message_id) REFERENCES messages(tenant_id, id),
  FOREIGN KEY (tenant_id, submitted_by_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);

CREATE TABLE evaluation_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  dataset_version varchar(100) NOT NULL,
  application_version varchar(100),
  model_name varchar(120),
  status varchar(20) NOT NULL DEFAULT 'running'
    CHECK (status IN ('running', 'succeeded', 'failed')),
  metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  UNIQUE (tenant_id, id)
);

CREATE TABLE audit_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
  actor_membership_id uuid,
  action varchar(120) NOT NULL,
  resource_type varchar(80) NOT NULL,
  resource_id uuid,
  outcome varchar(20) NOT NULL CHECK (outcome IN ('success', 'denied', 'failure')),
  request_id varchar(120),
  metadata_redacted jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, actor_membership_id)
    REFERENCES tenant_memberships(tenant_id, id)
);

CREATE TABLE refresh_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  tenant_membership_id uuid NOT NULL,
  token_hash char(64) NOT NULL UNIQUE,
  family_id uuid NOT NULL,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  replaced_by_session_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_used_at timestamptz,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, tenant_membership_id)
    REFERENCES tenant_memberships(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, replaced_by_session_id)
    REFERENCES refresh_sessions(tenant_id, id)
);

-- Query and operational indexes.
CREATE INDEX ix_memberships_user_status ON tenant_memberships(user_id, status);
CREATE INDEX ix_memberships_tenant_status ON tenant_memberships(tenant_id, status);
CREATE INDEX ix_customer_access_membership ON customer_user_access(tenant_id, membership_id);
CREATE INDEX ix_subscriptions_customer_status ON subscriptions(tenant_id, customer_id, status);
CREATE INDEX ix_payments_customer_created ON payments(tenant_id, customer_id, created_at DESC);
CREATE INDEX ix_documents_tenant_status ON documents(tenant_id, lifecycle_status);
CREATE INDEX ix_document_versions_document ON document_versions(tenant_id, document_id, version_number DESC);
CREATE INDEX ix_chunks_search_vector ON document_chunks USING gin(search_vector);
CREATE INDEX ix_chunks_embedding ON document_chunks USING hnsw(embedding vector_cosine_ops);
CREATE INDEX ix_ingestion_jobs_status_created ON ingestion_jobs(tenant_id, status, created_at);
CREATE INDEX ix_conversations_customer_created ON conversations(tenant_id, customer_id, created_at DESC);
CREATE INDEX ix_messages_conversation_sequence ON messages(tenant_id, conversation_id, sequence_no);
CREATE INDEX ix_tickets_status_created ON support_tickets(tenant_id, status, created_at DESC);
CREATE INDEX ix_tool_logs_conversation_created ON tool_execution_logs(tenant_id, conversation_id, started_at DESC);
CREATE INDEX ix_retrieval_logs_conversation_created ON retrieval_logs(tenant_id, conversation_id, created_at DESC);
CREATE INDEX ix_audit_logs_tenant_created ON audit_logs(tenant_id, created_at DESC);
CREATE INDEX ix_refresh_sessions_membership_expiry
  ON refresh_sessions(tenant_id, tenant_membership_id, expires_at);

-- Enable and FORCE tenant isolation on every tenant-owned table.
-- The API must set the tenant context inside each transaction after verifying membership.
DO $$
DECLARE
  table_name text;
BEGIN
  FOREACH table_name IN ARRAY ARRAY[
    'tenant_memberships', 'membership_roles', 'customers',
    'customer_user_access', 'products', 'subscriptions', 'payments',
    'documents', 'document_versions', 'document_chunks', 'document_role_grants',
    'ingestion_jobs', 'conversations', 'messages', 'support_tickets',
    'tool_execution_logs', 'retrieval_logs', 'retrieval_log_chunks', 'feedback',
    'evaluation_runs', 'audit_logs', 'refresh_sessions'
  ]
  LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', table_name);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', table_name);
    EXECUTE format(
      'CREATE POLICY tenant_isolation ON %I USING (tenant_id = app.current_tenant_id()) WITH CHECK (tenant_id = app.current_tenant_id())',
      table_name
    );
  END LOOP;
END $$;

-- The tenant registry is keyed by id rather than tenant_id.
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON tenants
  USING (id = app.current_tenant_id())
  WITH CHECK (id = app.current_tenant_id());

COMMIT;

-- Operational notes:
-- 1. Use a non-owner application DB role; table owners/BYPASSRLS roles can bypass policies.
-- 2. Set app.tenant_id with SET LOCAL in the same transaction as each query.
-- 3. Use a separate, tightly controlled migration role for schema changes.
-- 4. Configure the embedding model to emit exactly 1536 dimensions or change vector(1536)
--    and rebuild the HNSW index as part of a deliberate migration.
-- 5. RLS is a backstop, not a replacement for role, customer-link and document-ACL checks.
-- 6. Add provider-specific customer API adapters; do not let the LLM execute SQL directly.
