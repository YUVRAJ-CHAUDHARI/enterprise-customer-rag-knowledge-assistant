from fastapi.testclient import TestClient

from app.demo_data import TENANTS
from app.main import app
from app.security import current_principal

client = TestClient(app)


def test_customer_endpoint_enforces_database_resolved_customer_links():
    app.dependency_overrides[current_principal] = lambda: {
        "sub": "database-user",
        "tenant_id": TENANTS["northstar"],
        "role": "customer",
        "customer_ids": ["customer-maya"],
    }
    try:
        allowed = client.get("/customers/customer-maya")
        denied = client.get("/customers/customer-arjun")
        cross_tenant = client.get("/customers/customer-olivia")
        assert allowed.status_code == 200
        assert denied.status_code == 403
        assert cross_tenant.status_code == 403
    finally:
        app.dependency_overrides.pop(current_principal, None)


def test_customer_with_no_database_resource_links_is_denied():
    app.dependency_overrides[current_principal] = lambda: {
        "sub": "database-user",
        "tenant_id": TENANTS["northstar"],
        "role": "customer",
        "customer_ids": [],
    }
    try:
        assert client.get("/customers/customer-maya").status_code == 403
    finally:
        app.dependency_overrides.pop(current_principal, None)



def test_support_agent_can_access_only_customers_in_own_tenant():
    app.dependency_overrides[current_principal] = lambda: {
        "sub": "database-agent",
        "tenant_id": TENANTS["northstar"],
        "role": "support_agent",
    }
    try:
        assert client.get("/customers/customer-arjun").status_code == 200
        assert client.get("/customers/customer-olivia").status_code == 404
    finally:
        app.dependency_overrides.pop(current_principal, None)


def test_tenant_admin_can_access_tenant_customer_context():
    app.dependency_overrides[current_principal] = lambda: {
        "sub": "database-admin",
        "tenant_id": TENANTS["northstar"],
        "role": "tenant_admin",
    }
    try:
        assert client.get("/customers/customer-maya").status_code == 200
        assert client.get("/customers/customer-olivia").status_code == 404
    finally:
        app.dependency_overrides.pop(current_principal, None)


def test_customer_resource_access_does_not_fall_back_to_unlinked_claim():
    app.dependency_overrides[current_principal] = lambda: {
        "sub": "database-user",
        "tenant_id": TENANTS["northstar"],
        "role": "customer",
        "identity_provider": "keycloak-local",
        "customer_id": "customer-maya",
        "customer_ids": [],
    }
    try:
        assert client.get("/customers/customer-maya").status_code == 403
    finally:
        app.dependency_overrides.pop(current_principal, None)
