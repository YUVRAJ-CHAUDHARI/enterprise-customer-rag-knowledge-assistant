from __future__ import annotations

import time
from contextlib import contextmanager

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app import security


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeConnection:
    def __init__(self, membership, customers=(), fail=False):
        self.membership = membership
        self.customers = list(customers)
        self.fail = fail

    def execute(self, statement, params):
        if self.fail:
            raise SQLAlchemyError("database unavailable")
        if "resolve_membership" in str(statement):
            return FakeResult([self.membership] if self.membership else [])
        if "resolve_customer_access" in str(statement):
            return FakeResult(self.customers)
        raise AssertionError(f"Unexpected query: {statement}")


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def connect(self):
        yield self.connection


class FakeJwksClient:
    def __init__(self, key):
        self.key = key

    def get_signing_key_from_jwt(self, token):
        return type("SigningKey", (), {"key": self.key})()


@pytest.fixture
def oidc_environment(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    issuer = "https://identity.example.test/realms/customer-rag"
    audience = "customer-rag-api"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("OIDC_ISSUER", issuer)
    monkeypatch.setenv("OIDC_AUDIENCE", audience)
    monkeypatch.setenv("OIDC_JWKS_URI", issuer + "/protocol/openid-connect/certs")
    monkeypatch.setenv("OIDC_PROVIDER_ID", "test-idp")
    monkeypatch.setenv("OIDC_TENANT_CLAIM", "tenant_slug")
    monkeypatch.setattr(security, "_jwks_client",
                        lambda uri: FakeJwksClient(private_key.public_key()))

    def make_token(**overrides):
        now = int(time.time())
        claims = {
            "iss": issuer,
            "aud": audience,
            "sub": "provider-user-123",
            "tenant_slug": "northstar",
            "iat": now,
            "exp": now + 300,
            # These claims must not override database-backed authorization.
            "role": "tenant_admin",
            "tenant_id": "attacker-controlled-tenant",
        }
        claims.update(overrides)
        return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "test-key"})

    return make_token


def test_oidc_principal_uses_database_membership_not_token_roles(monkeypatch, oidc_environment):
    from app import database

    membership = {
        "tenant_id": "tenant-db-001",
        "membership_id": "membership-db-001",
        "user_id": "user-db-001",
        "role_code": "support_agent",
    }
    customers = [{"customer_ref": "customer-allowed", "access_level": "self"}]
    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(membership, customers)))

    principal = security.current_principal("Bearer " + oidc_environment())

    assert principal["sub"] == "user-db-001"
    assert principal["tenant_id"] == "tenant-db-001"
    assert principal["membership_id"] == "membership-db-001"
    assert principal["role"] == "support_agent"
    assert principal["tenant_slug"] == "northstar"
    assert principal["identity_provider"] == "test-idp"
    assert "customer_ids" not in principal


def test_oidc_customer_principal_contains_only_database_linked_customers(
    monkeypatch, oidc_environment
):
    from app import database

    membership = {
        "tenant_id": "tenant-db-001",
        "membership_id": "membership-db-002",
        "user_id": "user-db-002",
        "role_code": "customer",
    }
    customers = [
        {"customer_ref": "customer-a", "access_level": "self"},
        {"customer_ref": "customer-delegated", "access_level": "delegate"},
    ]
    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(membership, customers)))

    principal = security.current_principal("Bearer " + oidc_environment())

    assert principal["customer_ids"] == ["customer-a", "customer-delegated"]
    assert principal["customer_access"] == {
        "customer-a": "self",
        "customer-delegated": "delegate",
    }


def test_oidc_rejects_invalid_issuer(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment(iss="https://attacker.test"))
    assert error.value.status_code == 401


def test_oidc_rejects_expired_token(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment(exp=int(time.time()) - 60))
    assert error.value.status_code == 401


def test_oidc_requires_tenant_claim(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment(tenant_slug=None))
    assert error.value.status_code == 403


def test_oidc_rejects_user_without_active_membership(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment())
    assert error.value.status_code == 403


def test_oidc_database_failure_fails_closed(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None, fail=True)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment())
    assert error.value.status_code == 503


def test_partial_oidc_configuration_disables_demo_fallback(monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    monkeypatch.delenv("OIDC_JWKS_URI", raising=False)
    monkeypatch.setenv("OIDC_AUDIENCE", "partially-configured")
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer not-a-demo-token")
    assert error.value.status_code == 503


def test_production_without_oidc_fails_closed(monkeypatch):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    monkeypatch.delenv("OIDC_AUDIENCE", raising=False)
    monkeypatch.delenv("OIDC_JWKS_URI", raising=False)
    monkeypatch.delenv("OIDC_PROVIDER_ID", raising=False)
    monkeypatch.setattr(security.settings, "app_env", "production")
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer any-token")
    assert error.value.status_code == 503


@pytest.mark.parametrize("header", [None, "", "Basic abc", "Bearer", "Bearer "])
def test_bearer_header_is_required(header):
    with pytest.raises(HTTPException) as error:
        security.current_principal(header)
    assert error.value.status_code == 401



def test_oidc_rejects_wrong_audience(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment(aud="another-api"))
    assert error.value.status_code == 401


def test_oidc_rejects_invalid_signature(monkeypatch, oidc_environment):
    from app import database

    wrong_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(security, "_jwks_client",
                        lambda uri: FakeJwksClient(wrong_key.public_key()))
    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment())
    assert error.value.status_code == 401


def test_oidc_rejects_unsupported_algorithm(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(None)))
    token = jwt.encode(
        {
            "iss": "https://identity.example.test/realms/customer-rag",
            "aud": "customer-rag-api",
            "sub": "provider-user-123",
            "tenant_slug": "northstar",
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
        },
        "a-test-secret-that-is-long-enough-for-hs256",
        algorithm="HS256",
    )
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + token)
    assert error.value.status_code == 401


def test_oidc_rejects_membership_with_unrecognized_application_role(
    monkeypatch, oidc_environment
):
    from app import database

    membership = {
        "tenant_id": "tenant-db-001",
        "membership_id": "membership-db-001",
        "user_id": "user-db-001",
        "role_code": "billing_superuser",
    }
    monkeypatch.setattr(database, "engine", FakeEngine(FakeConnection(membership)))
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment())
    assert error.value.status_code == 403


def test_oidc_rejects_missing_database_engine(monkeypatch, oidc_environment):
    from app import database

    monkeypatch.setattr(database, "engine", None)
    with pytest.raises(HTTPException) as error:
        security.current_principal("Bearer " + oidc_environment())
    assert error.value.status_code == 503



def test_demo_access_token_expiry_requires_reauthentication(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    for key in (*security.OIDC_REQUIRED_ENV, *security.OIDC_OPTIONAL_ENV):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(security.settings, "access_token_minutes", -1)
    token = security.issue_token({
        "sub": "user-1", "tenant_id": "tenant-1", "role": "support_agent"
    })
    with pytest.raises(HTTPException) as error:
        security.verify_token(token)
    assert error.value.status_code == 401
