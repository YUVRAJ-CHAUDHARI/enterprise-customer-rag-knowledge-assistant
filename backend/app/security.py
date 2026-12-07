from __future__ import annotations

import os
import time
from functools import lru_cache

import jwt
from fastapi import Header, HTTPException
from jwt import PyJWKClient

from .config import settings


def issue_token(claims: dict) -> str:
    now = int(time.time())
    return jwt.encode({**claims, "iat": now, "exp": now + settings.access_token_minutes * 60},
                      settings.jwt_secret, algorithm="HS256")


def verify_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc


@lru_cache(maxsize=4)
def _jwks_client(uri: str) -> PyJWKClient:
    return PyJWKClient(uri, cache_keys=True, lifespan=300)


def _oidc_principal(token: str) -> dict:
    issuer = os.getenv("OIDC_ISSUER")
    audience = os.getenv("OIDC_AUDIENCE")
    jwks_uri = os.getenv("OIDC_JWKS_URI")
    provider_id = os.getenv("OIDC_PROVIDER_ID", issuer or "")
    if not all((issuer, audience, jwks_uri, provider_id)):
        raise HTTPException(status_code=503, detail="OIDC configuration is incomplete")
    try:
        key = _jwks_client(jwks_uri).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256", "ES256"],
                            issuer=issuer, audience=audience,
                            options={"require": ["exp", "iat", "sub", "iss", "aud"]})
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="OIDC token validation failed") from exc
    tenant_slug = claims.get(os.getenv("OIDC_TENANT_CLAIM", "tenant_slug"))
    if not isinstance(tenant_slug, str) or not tenant_slug:
        raise HTTPException(status_code=403, detail="A tenant_slug claim is required")
    from sqlalchemy import text
    from .database import engine
    if engine is None:
        raise HTTPException(status_code=503, detail="Database membership resolution is unavailable")
    with engine.connect() as connection:
        row = connection.execute(text("""
            SELECT tenant_id, membership_id, user_id, role_code
            FROM app.resolve_membership(:subject, :provider, :slug)
        """), {"subject": claims["sub"], "provider": provider_id, "slug": tenant_slug}).mappings().first()
    if not row:
        raise HTTPException(status_code=403, detail="No active membership for this tenant")
    return {"sub": str(row["user_id"]), "tenant_id": str(row["tenant_id"]),
            "membership_id": str(row["membership_id"]), "role": row["role_code"],
            "tenant_slug": tenant_slug, "identity_provider": provider_id}


def current_principal(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    token = authorization[7:]
    if os.getenv("OIDC_ISSUER"):
        return _oidc_principal(token)
    claims = verify_token(token)
    required = {"sub", "tenant_id", "role"}
    if not required.issubset(claims):
        raise HTTPException(status_code=401, detail="Incomplete identity claims")
    return claims
