from datetime import datetime,timedelta,timezone
import pytest
from app.agent_tools import AgentToolService,ToolRequest

class Customers:
 def lookup(self,p,c):
  if p["tenant_id"]=="northstar" and c=="customer-maya":return {"customer_id":c,"name":"Maya","plan":"Growth","billing_period_end":"2027-01-01"}
  return None
class Tickets:
 def __init__(self):self.calls={};self.count=0
 def create(self,p,data,key):
  scope=(p["tenant_id"],key)
  if scope not in self.calls:
   self.count+=1
   self.calls[scope]={"id":f"TCK-{self.count}","status":"open","subject":data["subject"]}
  return dict(self.calls[scope])
@pytest.fixture
def svc(monkeypatch):
 s=AgentToolService();monkeypatch.setattr(s.repository,"engine",lambda:None);s.customer=Customers();s.ticketing=Tickets();return s
def agent(sub="agent-1",tenant="northstar"):return {"sub":sub,"tenant_id":tenant,"role":"support_agent"}
def admin(sub="admin-1",tenant="northstar"):return {"sub":sub,"tenant_id":tenant,"role":"tenant_admin"}
def customer():return {"sub":"maya","tenant_id":"northstar","role":"customer","customer_ids":["customer-maya"]}
def req(key="phase6-idempotency-key",**over):
 d={"customer_id":"customer-maya","subject":"SSO outage","description":"Users cannot sign in to workspace.","priority":"high"};d.update(over)
 return ToolRequest(tool_name="ticket.create",arguments=d,idempotency_key=key)
def test_allowlist_and_role_scoping(svc):
 assert [x["name"] for x in svc.catalog(customer())]==["customer.lookup"]
 assert {x["name"] for x in svc.catalog(agent())}=={"customer.lookup","ticket.create"}
 assert svc.catalog({"role":"other"})==[]
def test_customer_lookup_is_minimized_and_link_scoped(svc):
 r=svc.execute(customer(),ToolRequest(tool_name="customer.lookup",arguments={"customer_id":"customer-maya"}))
 assert set(r["result"])=={"customer_id","name","plan","billing_period_end"}
 with pytest.raises(PermissionError):svc.execute(customer(),ToolRequest(tool_name="customer.lookup",arguments={"customer_id":"customer-arjun"}))
def test_unknown_tool_and_extra_fields_rejected(svc):
 with pytest.raises(LookupError):svc.execute(agent(),ToolRequest(tool_name="sql.execute",arguments={"sql":"drop"}))
 with pytest.raises(ValueError):svc.execute(agent(),ToolRequest(tool_name="customer.lookup",arguments={"customer_id":"customer-maya","secrets":True}))
def test_independent_approval_required(svc):
 p=svc.execute(agent(),req());assert p["status"]=="pending" and not svc.ticketing.calls
 with pytest.raises(PermissionError):svc.decide(admin(sub="agent-1"),p["approval"]["id"],"approve")
 assert svc.decide(admin(),p["approval"]["id"],"approve")["status"]=="succeeded"
 assert len(svc.ticketing.calls)==1
def test_idempotency_and_single_use(svc):
 a=svc.execute(agent(),req());b=svc.execute(agent(),req())
 assert a["approval"]["id"]==b["approval"]["id"] and b["duplicate"]
 svc.decide(admin(),a["approval"]["id"],"approve")
 with pytest.raises(RuntimeError):svc.decide(admin(sub="admin-2"),a["approval"]["id"],"approve")
 assert len(svc.ticketing.calls)==1
def test_reject_does_not_execute(svc):
 p=svc.execute(agent(),req());assert svc.decide(admin(),p["approval"]["id"],"reject")["status"]=="rejected"
 assert not svc.ticketing.calls
def test_tenant_scope_and_expiry(svc):
 p=svc.execute(agent(),req())
 with pytest.raises(LookupError):svc.decide(admin(tenant="bluepeak"),p["approval"]["id"],"approve")
 svc.repository.rows[p["approval"]["id"]]["expires_at"]=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
 with pytest.raises(RuntimeError):svc.decide(admin(),p["approval"]["id"],"approve")
 assert not svc.ticketing.calls
def test_redaction(svc):
 p=svc.execute(agent(),req(description="Email maya@example.com or call +1 415 555 0134 please."))
 d=p["approval"]["input_redacted"]["description"]
 assert "maya@example.com" not in d and "[redacted-email]" in d and "[redacted-phone]" in d
def test_ticket_idempotency_tenant_scoped(svc):
 p={"customer_id":"customer-maya","subject":"SSO"}
 a=svc.ticketing.create(agent(),p,"same-key");b=svc.ticketing.create(agent(),p,"same-key")
 c=svc.ticketing.create(agent(tenant="bluepeak"),p,"same-key")
 assert a["id"]==b["id"] and a["id"]!=c["id"]


def test_customer_adapter_retries_transient_read_only_failures(monkeypatch):
    import httpx
    from app.agent_tools import CustomerAdapter

    calls = {"count": 0}

    def fake_get(url, headers, timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            request = httpx.Request("GET", url)
            response = httpx.Response(503, request=request)
            raise httpx.HTTPStatusError("temporary", request=request, response=response)
        return httpx.Response(200, request=httpx.Request("GET", url),
                              json={"customer_id": "customer-maya", "name": "Maya",
                                    "plan": "Growth", "extra_sensitive_field": "do-not-return"})

    monkeypatch.setenv("CUSTOMER_API_BASE_URL", "https://customers.example.test")
    monkeypatch.setenv("CUSTOMER_API_TOKEN", "test-token")
    monkeypatch.setattr("app.agent_tools.httpx.get", fake_get)
    result = CustomerAdapter().lookup(agent(), "customer-maya")
    assert calls["count"] == 2
    assert result == {"customer_id": "customer-maya", "name": "Maya",
                      "plan": "Growth", "billing_period_end": None}


def test_customer_adapter_does_not_retry_not_found(monkeypatch):
    import httpx
    from app.agent_tools import CustomerAdapter

    calls = {"count": 0}

    def fake_get(url, headers, timeout):
        calls["count"] += 1
        return httpx.Response(404, request=httpx.Request("GET", url))

    monkeypatch.setenv("CUSTOMER_API_BASE_URL", "https://customers.example.test")
    monkeypatch.setenv("CUSTOMER_API_TOKEN", "test-token")
    monkeypatch.setattr("app.agent_tools.httpx.get", fake_get)
    assert CustomerAdapter().lookup(agent(), "missing-customer") is None
    assert calls["count"] == 1



def test_ticket_provider_list_is_tenant_scoped_and_minimizes_fields(monkeypatch):
    import httpx
    from app.agent_tools import TicketingAdapter

    captured = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"tickets": [{
                "id": "remote-1", "subject": "SSO outage", "description": "Investigate",
                "status": "open", "priority": "high", "internal_secret": "must-not-leak",
            }]}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return Response()

    monkeypatch.setenv("TICKETING_API_BASE_URL", "https://tickets.example.test")
    monkeypatch.setenv("TICKETING_API_TOKEN", "test-token")
    monkeypatch.setattr(httpx, "get", fake_get)
    result = TicketingAdapter().list({"tenant_id": "tenant-northstar"})

    assert captured["url"] == "https://tickets.example.test/v1/tickets"
    assert captured["headers"]["X-Tenant-ID"] == "tenant-northstar"
    assert result == [{
        "id": "remote-1", "subject": "SSO outage", "description": "Investigate",
        "status": "open", "priority": "high",
    }]


def test_ticket_provider_list_fails_closed_without_credentials(monkeypatch):
    from app.agent_tools import TicketingAdapter

    monkeypatch.setenv("TICKETING_API_BASE_URL", "https://tickets.example.test")
    monkeypatch.delenv("TICKETING_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="credential is missing"):
        TicketingAdapter().list({"tenant_id": "tenant-northstar"})
