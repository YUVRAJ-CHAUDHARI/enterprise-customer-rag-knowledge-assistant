import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from io import BytesIO

from app.main import app
from app.agent_tools import tool_service
from app.knowledge.pipeline import knowledge_pipeline

client = TestClient(app)


def login(email, password):
    response = client.post("/auth/demo-login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def make_pdf(text="Enable SSO from the security settings page."):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, text)
    pdf.save()
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def clear_demo_state(monkeypatch):
    monkeypatch.setattr(tool_service.repository, "engine", lambda: None)
    tool_service.repository.rows.clear()
    tool_service.repository.keys.clear()
    tool_service.repository.events.clear()
    tool_service.ticketing.rows.clear()
    knowledge_pipeline._documents.clear()
    knowledge_pipeline._chunks.clear()
    yield


def test_health_is_explicit_about_demo_mode():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["knowledge_storage"] in {"in-memory-demo", "postgresql"}


def test_login_rejects_bad_password():
    assert client.post("/auth/demo-login", json={"email": "maya@northstar.demo", "password": "wrong"}).status_code == 401


def test_chat_returns_grounded_citations():
    headers = login("agent@northstar.demo", "northstar-demo")
    response = client.post("/chat", headers=headers, json={"question": "How do I enable SSO?"})
    assert response.status_code == 200
    assert response.json()["citations"]
    assert response.json()["citations"][0]["title"] == "Northstar SSO Setup Guide"


def test_unsupported_question_abstains():
    headers = login("agent@northstar.demo", "northstar-demo")
    response = client.post("/chat", headers=headers, json={"question": "Will biometric login launch next quarter?"})
    assert response.status_code == 200
    assert response.json()["abstained"] is True


def test_customer_cannot_read_another_customer():
    headers = login("maya@northstar.demo", "maya-demo")
    assert client.get("/customers/customer-arjun", headers=headers).status_code == 403


def test_cross_tenant_customer_is_not_found():
    headers = login("agent@northstar.demo", "northstar-demo")
    assert client.get("/customers/customer-olivia", headers=headers).status_code == 404


def test_ticket_is_idempotent_and_requires_approval_before_creation():
    agent = login("agent@northstar.demo", "northstar-demo")
    admin = login("admin@northstar.demo", "northstar-admin")
    agent["Idempotency-Key"] = "northstar-case-0001"
    payload = {"customer_id": "customer-maya", "subject": "SSO login outage",
               "description": "All users are blocked from signing in."}
    first = client.post("/tickets", headers=agent, json=payload)
    second = client.post("/tickets", headers=agent, json=payload)
    assert first.status_code == 202 and second.status_code == 202
    assert first.json()["approval"]["id"] == second.json()["approval"]["id"]
    assert second.json()["duplicate"] is True
    assert client.get("/tickets", headers=agent).json()["tickets"] == []
    approval_id = first.json()["approval"]["id"]
    assert client.post(f"/agent/approvals/{approval_id}/decision", headers=admin,
                       json={"decision": "approve"}).status_code == 200
    queue = client.get("/tickets", headers=agent).json()["tickets"]
    assert len(queue) == 1 and queue[0]["subject"] == payload["subject"]


def test_customer_cannot_create_ticket():
    headers = login("maya@northstar.demo", "maya-demo")
    headers["Idempotency-Key"] = "customer-ticket-001"
    payload = {"customer_id": "customer-maya", "subject": "Please escalate", "description": "I need a support agent to help."}
    assert client.post("/tickets", headers=headers, json=payload).status_code == 403


def test_authenticated_agent_can_upload_and_search_pdf():
    headers = login("agent@northstar.demo", "northstar-demo")
    upload = client.post("/knowledge/documents", headers=headers,
                         files={"file": ("sso-guide.pdf", make_pdf(), "application/pdf")})
    assert upload.status_code == 201, upload.text
    assert upload.json()["chunk_count"] >= 1
    search = client.post("/knowledge/search", headers=headers, json={"query": "SSO security"})
    assert search.status_code == 200
    assert search.json()["results"][0]["filename"] == "sso-guide.pdf"


def test_knowledge_upload_requires_auth_and_rejects_unsupported_type():
    assert client.post("/knowledge/documents", files={"file": ("readme.txt", b"hello")}).status_code == 401
    headers = login("agent@northstar.demo", "northstar-demo")
    response = client.post("/knowledge/documents", headers=headers,
                           files={"file": ("readme.txt", b"hello", "text/plain")})
    assert response.status_code == 415


def test_knowledge_search_is_tenant_scoped():
    northstar = login("agent@northstar.demo", "northstar-demo")
    bluepeak = login("agent@bluepeak.demo", "bluepeak-demo")
    client.post("/knowledge/documents", headers=northstar,
                files={"file": ("private.pdf", make_pdf("Northstar private SSO procedure"), "application/pdf")})
    result = client.post("/knowledge/search", headers=bluepeak, json={"query": "Northstar SSO"})
    assert result.status_code == 200
    assert result.json()["results"] == []

def test_customer_chat_cannot_retrieve_support_only_knowledge():
    headers = login("maya@northstar.demo", "maya-demo")
    response = client.post(
        "/chat", headers=headers,
        json={"question": "How do I enable SSO in the admin security settings?"},
    )
    assert response.status_code == 200
    assert response.json()["abstained"] is True
    assert response.json()["citations"] == []
    assert response.json()["reason"] == "insufficient_evidence"



def test_demo_login_disabled_by_partial_oidc_configuration(monkeypatch):
    monkeypatch.setenv("OIDC_AUDIENCE", "partial")
    response = client.post("/auth/demo-login", json={
        "email": "agent@northstar.demo", "password": "northstar-demo"
    })
    assert response.status_code == 404


def test_demo_login_disabled_outside_development(monkeypatch):
    from app.security import settings
    monkeypatch.setattr(settings, "app_env", "production")
    for key in ("OIDC_ISSUER", "OIDC_AUDIENCE", "OIDC_JWKS_URI", "OIDC_PROVIDER_ID"):
        monkeypatch.delenv(key, raising=False)
    response = client.post("/auth/demo-login", json={
        "email": "agent@northstar.demo", "password": "northstar-demo"
    })
    assert response.status_code == 404

def test_operational_metrics_are_admin_only():
    customer_headers = login("maya@northstar.demo", "maya-demo")
    assert client.get("/ops/metrics", headers=customer_headers).status_code == 403
    admin_headers = login("admin@northstar.demo", "northstar-admin")
    response = client.get("/ops/metrics", headers=admin_headers)
    assert response.status_code == 200
    assert "app_http_requests_total" in response.text
    assert "customer-maya" not in response.text

def test_ticket_queue_is_tenant_scoped_and_support_only():
    northstar = login("agent@northstar.demo", "northstar-demo")
    northstar_admin = login("admin@northstar.demo", "northstar-admin")
    bluepeak = login("agent@bluepeak.demo", "bluepeak-demo")
    customer = login("maya@northstar.demo", "maya-demo")
    northstar["Idempotency-Key"] = "northstar-queue-case-01"
    payload = {"customer_id": "customer-maya", "subject": "SSO queue test",
               "description": "Please investigate the sign in issue."}
    created = client.post("/tickets", headers=northstar, json=payload)
    assert created.status_code == 202
    approval_id = created.json()["approval"]["id"]
    assert client.get("/tickets", headers=northstar).json()["tickets"] == []
    assert client.post(f"/agent/approvals/{approval_id}/decision", headers=northstar_admin,
                       json={"decision": "approve"}).status_code == 200
    assert len(client.get("/tickets", headers=northstar).json()["tickets"]) == 1
    assert client.get("/tickets", headers=bluepeak).json()["tickets"] == []
    assert client.get("/tickets", headers=customer).status_code == 403



def test_request_id_is_returned_and_untrusted_value_is_replaced():
    accepted = client.get("/health", headers={"X-Request-ID": "portfolio-smoke-123"})
    assert accepted.status_code == 200
    assert accepted.headers["X-Request-ID"] == "portfolio-smoke-123"
    rejected = client.get("/health", headers={"X-Request-ID": "contains spaces"})
    assert rejected.status_code == 200
    assert rejected.headers["X-Request-ID"] != "contains spaces"
    assert len(rejected.headers["X-Request-ID"]) <= 64


def test_authenticated_profile_returns_server_resolved_identity():
    headers = login("agent@northstar.demo", "northstar-demo")
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == "agent@northstar.demo"
    assert response.json()["role"] == "support_agent"
    assert response.json()["tenant_id"]


def test_internal_metrics_endpoint_has_no_customer_labels():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "app_http_requests_total" in response.text
    assert "customer-maya" not in response.text



def test_ticket_queue_provider_failure_returns_service_unavailable(monkeypatch):
    headers = login("agent@northstar.demo", "northstar-demo")

    def unavailable(_principal):
        raise RuntimeError("provider offline")

    monkeypatch.setattr(tool_service.ticketing, "list", unavailable)
    response = client.get("/tickets", headers=headers)
    assert response.status_code == 503
    assert response.json()["detail"] == "Ticket queue is temporarily unavailable"
