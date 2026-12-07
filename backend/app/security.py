import base64, hashlib, hmac, json, secrets, time
from fastapi import Header, HTTPException
from .config import settings

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def issue_token(claims: dict) -> str:
    now = int(time.time())
    header = _b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    payload = _b64(json.dumps({**claims, "iat":now, "exp":now + settings.access_token_minutes*60}).encode())
    signing = f"{header}.{payload}".encode()
    signature = _b64(hmac.new(settings.jwt_secret.encode(), signing, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"

def verify_token(token: str) -> dict:
    try:
        head, body, signature = token.split(".")
        expected = _b64(hmac.new(settings.jwt_secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
        if not secrets.compare_digest(signature, expected):
            raise ValueError("signature")
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if int(claims["exp"]) < int(time.time()):
            raise ValueError("expired")
        return claims
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc

def current_principal(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    claims = verify_token(authorization[7:])
    required = {"sub", "tenant_id", "role"}
    if not required.issubset(claims):
        raise HTTPException(status_code=401, detail="Incomplete identity claims")
    return claims
