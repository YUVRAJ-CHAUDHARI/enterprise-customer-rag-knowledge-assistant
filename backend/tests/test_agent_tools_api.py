import pytest
from fastapi.testclient import TestClient
from app.agent_tools import tool_service
from app.main import app
client=TestClient(app)
def auth(email,password):
 r=client.post("/auth/demo-login",json={"email":email,"password":password});assert r.status_code==200
 return {"Authorization":"Bearer "+r.json()["access_token"]}
@pytest.fixture(autouse=True)
def reset(monkeypatch):
 monkeypatch.setattr(tool_service.repository,"engine",lambda:None)
 tool_service.repository.rows.clear();tool_service.repository.keys.clear();tool_service.repository.events.clear();tool_service.ticketing.rows.clear()
def test_customer_tool_link_access():
 h=auth("maya@northstar.demo","maya-demo")
 ok=client.post("/agent/tools/execute",headers=h,json={"tool_name":"customer.lookup","arguments":{"customer_id":"customer-maya"}})
 no=client.post("/agent/tools/execute",headers=h,json={"tool_name":"customer.lookup","arguments":{"customer_id":"customer-arjun"}})
 assert ok.status_code==200 and no.status_code==403
def test_ticket_approval_and_audit_permissions():
 agent=auth("agent@northstar.demo","northstar-demo");admin=auth("admin@northstar.demo","northstar-admin")
 p={"tool_name":"ticket.create","arguments":{"customer_id":"customer-maya","subject":"SSO outage","description":"Users cannot sign in."},"idempotency_key":"phase6-api-key-001"}
 pending=client.post("/agent/tools/execute",headers=agent,json=p);assert pending.status_code==202
 i=pending.json()["approval"]["id"]
 assert client.get("/agent/audit",headers=agent).status_code==403
 approved=client.post(f"/agent/approvals/{i}/decision",headers=admin,json={"decision":"approve"})
 assert approved.status_code==200 and approved.json()["status"]=="succeeded"
 assert client.get("/agent/audit",headers=admin).status_code==200
def test_customer_cannot_approve():
 h=auth("maya@northstar.demo","maya-demo")
 assert client.get("/agent/approvals",headers=h).status_code==403
def test_unknown_tool_not_found():
 h=auth("agent@northstar.demo","northstar-demo")
 r=client.post("/agent/tools/execute",headers=h,json={"tool_name":"sql.run","arguments":{"query":"select 1"}})
 assert r.status_code==404
