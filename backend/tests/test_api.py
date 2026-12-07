import pytest
from fastapi.testclient import TestClient
from app.main import app, tickets, idempotency

client = TestClient(app)

def login(email, password):
    response = client.post("/auth/demo-login", json={"email":email,"password":password})
    assert response.status_code == 200
    return {"Authorization":"Bearer " + response.json()["access_token"]}

@pytest.fixture(autouse=True)
def clear_tickets():
    tickets.clear(); idempotency.clear()
    yield

def test_health_is_explicit_about_demo_mode():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["persistence"] == "in-memory"

def test_login_rejects_bad_password():
    assert client.post("/auth/demo-login", json={"email":"maya@northstar.demo","password":"wrong"}).status_code == 401

def test_chat_returns_grounded_citations():
    headers = login("agent@northstar.demo","northstar-demo")
    r = client.post("/chat", headers=headers, json={"question":"How do I enable SSO?"})
    assert r.status_code == 200
    assert r.json()["citations"]
    assert r.json()["citations"][0]["title"] == "Northstar SSO Setup Guide"

def test_unsupported_question_abstains():
    headers = login("agent@northstar.demo","northstar-demo")
    r = client.post("/chat", headers=headers, json={"question":"Will biometric login launch next quarter?"})
    assert r.status_code == 200
    assert r.json()["abstained"] is True

def test_customer_cannot_read_another_customer():
    headers = login("maya@northstar.demo","maya-demo")
    assert client.get("/customers/customer-arjun",headers=headers).status_code == 403

def test_cross_tenant_customer_is_not_found():
    headers = login("agent@northstar.demo","northstar-demo")
    assert client.get("/customers/customer-olivia",headers=headers).status_code == 404

def test_ticket_is_idempotent():
    headers = login("agent@northstar.demo","northstar-demo")
    headers["Idempotency-Key"] = "northstar-case-0001"
    payload = {"subject":"SSO login outage","description":"All users are blocked from signing in."}
    first = client.post("/tickets",headers=headers,json=payload)
    second = client.post("/tickets",headers=headers,json=payload)
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["ticket"]["id"] == second.json()["ticket"]["id"]
    assert second.json()["duplicate"] is True

def test_customer_cannot_create_ticket():
    headers = login("maya@northstar.demo","maya-demo")
    headers["Idempotency-Key"] = "customer-ticket-001"
    payload = {"subject":"Please escalate","description":"I need a support agent to help."}
    assert client.post("/tickets",headers=headers,json=payload).status_code == 403
