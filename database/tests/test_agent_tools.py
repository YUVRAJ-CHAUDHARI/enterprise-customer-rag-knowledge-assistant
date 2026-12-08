import os,uuid
import psycopg,pytest
ADMIN=os.getenv("DATABASE_ADMIN_URL");RUNTIME=os.getenv("DATABASE_URL")
pytestmark=pytest.mark.skipif(not ADMIN or not RUNTIME,reason="PostgreSQL integration credentials required")
def test_agent_tables_rls_and_idempotency():
 a,b=str(uuid.uuid4()),str(uuid.uuid4());aid=str(uuid.uuid4());key="phase6-"+uuid.uuid4().hex
 with psycopg.connect(ADMIN) as c:
  c.execute("INSERT INTO tenants(id,name,slug,status) VALUES (%s,'P6A',%s,'active'),(%s,'P6B',%s,'active')",(a,"p6a-"+a,b,"p6b-"+b));c.commit()
 try:
  with psycopg.connect(RUNTIME) as c:
   with c.transaction():
    c.execute("SELECT set_config('app.tenant_id',%s,true)",(a,))
    c.execute("""INSERT INTO agent_tool_approvals(id,tenant_id,requested_by_sub,tool_name,input_redacted,idempotency_key,status,expires_at)
      VALUES (%s,%s,'agent','ticket.create','{}'::jsonb,%s,'pending',now()+interval '15 minutes')""",(aid,a,key))
    c.execute("""INSERT INTO agent_tool_audit_events(tenant_id,actor_sub,action,tool_name,approval_id,outcome)
      VALUES (%s,'agent','approval.requested','ticket.create',%s,'requested')""",(a,aid))
  with psycopg.connect(RUNTIME) as c:
   with c.transaction():
    c.execute("SELECT set_config('app.tenant_id',%s,true)",(a,))
    with pytest.raises(psycopg.errors.UniqueViolation):
     with c.transaction():
      c.execute("""INSERT INTO agent_tool_approvals(tenant_id,requested_by_sub,tool_name,input_redacted,idempotency_key,status,expires_at)
      VALUES (%s,'agent','ticket.create','{}'::jsonb,%s,'pending',now()+interval '15 minutes')""",(a,key))
  with psycopg.connect(RUNTIME) as c:
   with c.transaction():
    c.execute("SELECT set_config('app.tenant_id',%s,true)",(b,))
    assert c.execute("SELECT count(*) FROM agent_tool_approvals WHERE id=%s",(aid,)).fetchone()[0]==0
    assert c.execute("SELECT count(*) FROM agent_tool_audit_events WHERE approval_id=%s",(aid,)).fetchone()[0]==0
 finally:
  with psycopg.connect(ADMIN) as c:
   c.execute("DELETE FROM agent_tool_audit_events WHERE tenant_id IN (%s,%s)",(a,b))
   c.execute("DELETE FROM agent_tool_approvals WHERE tenant_id IN (%s,%s)",(a,b))
   c.execute("DELETE FROM tenants WHERE id IN (%s,%s)",(a,b));c.commit()
