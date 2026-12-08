from __future__ import annotations

import os
import time
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Header, HTTPException
from jwt import PyJWKClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .config import settings


OIDC_REQUIRED_ENV = ("OIDC_ISSUER", "OIDC_AUDIENCE", "OIDC_JWKS_URI")
OIDC_OPTIONAL_ENV = ("OIDC_PROVIDER_ID",)


def oidc_configured() -> bool:
    """Return true when any OIDC setting is supplied, including partial configuration."""
    return any(os.getenv(name, "").strip() for name in (*OIDC_REQUIRED_ENV, *OIDC_OPTIONAL_ENV))


def demo_auth_enabled() -> bool:
    """Synthetic credentials are allowed only in explicit local/test environments."""
    return settings.app_env.lower() in {"development", "test"} and not oidc_configured()


def issue_token(claims: dict[str, Any]) -> str:
    if not demo_auth_enabled():
        raise HTTPException(status_code=404, detail="Demo login is disabled")
    if len(settings.jwt_secret.encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="Demo signing secret must be at least 32 bytes")
    now = int(time.time())
    payload = {**claims, "iat": now, "exp": now + settings.access_token_minutes * 60}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def verify_token(token: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "iat", "sub", "tenant_id", "role"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc
    if (
        not isinstance(claims.get("sub"), str)
        or not claims["sub"]
        or not isinstance(claims.get("tenant_id"), str)
        or not claims["tenant_id"]
        or claims.get("role") not in {"tenant_admin", "support_agent", "customer"}
    ):
        raise HTTPException(status_code=401, detail="Incomplete or invalid identity claims")
    return claims


@lru_cache(maxsize=4)
def _jwks_client(uri: str) -> PyJWKClient:
    return PyJWKClient(uri, cache_keys=True, lifespan=300)


def _oidc_principal(token: str) -> dict[str, Any]:
    issuer = os.getenv("OIDC_ISSUER", "").strip()
    audience = os.getenv("OIDC_AUDIENCE", "").strip()
    jwks_uri = os.getenv("OIDC_JWKS_URI", "").strip()
    provider_id = os.getenv("OIDC_PROVIDER_ID", "").strip() or issuer
    if not all((issuer, audience, jwks_uri, provider_id)):
        raise HTTPException(status_code=503, detail="OIDC configuration is incomplete")

    try:
        signing_key = _jwks_client(jwks_uri).get_signing_key_from_jwt(token).key
    except Exception as exc:
        raise HTTPException(status_code=401, detail="OIDC signing key could not be resolved") from exc

    try:
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256", "ES256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="OIDC token validation failed") from exc

    subject = claims.get("sub")
    tenant_claim = os.getenv("OIDC_TENANT_CLAIM", "tenant_slug").strip() or "tenant_slug"
    tenant_slug = claims.get(tenant_claim)
    if not isinstance(subject, str) or not subject:
        raise HTTPException(status_code=401, detail="OIDC subject is invalid")
    if not isinstance(tenant_slug, str) or not tenant_slug.strip():
        raise HTTPException(status_code=403, detail=f"A {tenant_claim} claim is required")

    from .database import engine

    if engine is None:
        raise HTTPException(status_code=503, detail="Database membership resolution is unavailable")

    try:
        with engine.connect() as connection:
            membership = connection.execute(
                text("""
                    SELECT tenant_id, membership_id, user_id, role_code
                    FROM app.resolve_membership(:subject, :provider, :slug)
                """),
                {"subject": subject, "provider": provider_id, "slug": tenant_slug},
            ).mappings().first()
            if not membership:
                raise HTTPException(status_code=403, detail="No active membership for this tenant")
            role_code = membership["role_code"]
            if role_code not in {"tenant_admin", "support_agent", "customer"}:
                raise HTTPException(status_code=403, detail="Membership has no permitted application role")
            customer_rows = connection.execute(
                text("""
                    SELECT customer_ref, access_level
                    FROM app.resolve_customer_access(:subject, :provider, :slug)
                """),
                {"subject": subject, "provider": provider_id, "slug": tenant_slug},
            ).mappings().all()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database membership resolution failed") from exc

    principal = {
        "sub": str(membership["user_id"]),
        "tenant_id": str(membership["tenant_id"]),
        "membership_id": str(membership["membership_id"]),
        "role": role_code,
        "tenant_slug": tenant_slug,
        "identity_provider": provider_id,
        "email": claims.get("email") if isinstance(claims.get("email"), str) else subject,
    }
    if role_code == "customer":
        principal["customer_ids"] = [row["customer_ref"] for row in customer_rows]
        principal["customer_access"] = {
            row["customer_ref"]: row["access_level"] for row in customer_rows
        }
    return principal


def current_principal(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization:
        raise HTTPException(status_code=401, detail="Bearer token required")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer token required")

    # Any partial OIDC configuration disables demo auth. Production also fails closed
    # unless a complete OIDC configuration is present.
    if oidc_configured() or settings.app_env.lower() not in {"development", "test"}:
        return _oidc_principal(token.strip())
    return verify_token(token.strip())
