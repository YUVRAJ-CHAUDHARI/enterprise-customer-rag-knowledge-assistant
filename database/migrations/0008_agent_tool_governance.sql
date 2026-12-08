-- Phase 6 approval queue and redacted tenant audit trail.
CREATE TABLE agent_tool_approvals (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
 requested_by_sub varchar(255) NOT NULL,
 approved_by_sub varchar(255),
 tool_name varchar(80) NOT NULL,
 input_redacted jsonb NOT NULL,
 output_redacted jsonb,
 idempotency_key varchar(160) NOT NULL,
 status varchar(20) NOT NULL DEFAULT 'pending'
   CHECK(status IN ('pending','executing','rejected','succeeded','failed','expired')),
 decision varchar(20) CHECK(decision IS NULL OR decision IN ('approve','reject')),
 error_code varchar(100),
 expires_at timestamptz NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 decided_at timestamptz,
 executed_at timestamptz,
 UNIQUE(tenant_id,id),
 UNIQUE(tenant_id,tool_name,idempotency_key),
 CHECK(approved_by_sub IS NULL OR requested_by_sub<>approved_by_sub)
);
CREATE TABLE agent_tool_audit_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
 actor_sub varchar(255) NOT NULL,
 action varchar(120) NOT NULL,
 tool_name varchar(80) NOT NULL,
 approval_id uuid,
 outcome varchar(20) NOT NULL CHECK(outcome IN ('requested','success','denied','failure')),
 metadata_redacted jsonb NOT NULL DEFAULT '{}'::jsonb,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(tenant_id,approval_id) REFERENCES agent_tool_approvals(tenant_id,id) ON DELETE RESTRICT
);
CREATE INDEX ix_agent_tool_approvals_tenant_status ON agent_tool_approvals(tenant_id,status,created_at DESC);
CREATE INDEX ix_agent_tool_audit_tenant_created ON agent_tool_audit_events(tenant_id,created_at DESC);
ALTER TABLE agent_tool_approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_tool_approvals FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON agent_tool_approvals USING(tenant_id=app.current_tenant_id()) WITH CHECK(tenant_id=app.current_tenant_id());
ALTER TABLE agent_tool_audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_tool_audit_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON agent_tool_audit_events USING(tenant_id=app.current_tenant_id()) WITH CHECK(tenant_id=app.current_tenant_id());
GRANT SELECT,INSERT,UPDATE ON agent_tool_approvals TO app_runtime;
GRANT SELECT,INSERT ON agent_tool_audit_events TO app_runtime;
GRANT EXECUTE ON FUNCTION app.current_tenant_id() TO app_runtime;
