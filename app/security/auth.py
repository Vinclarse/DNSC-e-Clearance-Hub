"""JWT creation, server-side sessions, and role dependencies (R12 / R13)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.database import fetchone, get_db
from app.security.passwords import verify_password

bearer_scheme = HTTPBearer(auto_error=False)

__all__ = ["verify_password", "create_access_token", "require_roles"]


def create_access_token(user: dict) -> tuple[str, int]:
    settings = get_settings()
    secret = settings.hub_secret_key
    if not secret or secret == "change-me-to-a-long-random-string" or len(secret) < 32:
        raise HTTPException(status_code=503, detail="Set a unique HUB_SECRET_KEY of at least 32 characters in .env")
    hours = settings.token_expire_hours
    if not 1 <= hours <= 168:
        raise HTTPException(status_code=503, detail="HUB_TOKEN_EXPIRE_HOURS must be between 1 and 168")
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user["id"]),
        "role": user["role"],
        "student_id": user["student_id"],
        "office": user["office"],
        "firstname": user["firstname"],
        "lastname": user["lastname"],
        "jti": secrets.token_hex(16),
        "iat": now,
        "exp": now + timedelta(hours=hours),
    }
    return jwt.encode(claims, secret, algorithm="HS256"), hours * 3600


def require_roles(*roles: str) -> Callable:
    def dependency(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="Bearer token required", headers={"WWW-Authenticate": "Bearer"})
        secret = get_settings().hub_secret_key
        if not secret or secret == "change-me-to-a-long-random-string" or len(secret) < 32:
            raise HTTPException(status_code=503, detail="Hub token signing key is not configured")
        try:
            claims = jwt.decode(credentials.credentials, secret, algorithms=["HS256"])
            user_id = int(claims["sub"])
        except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        token_hash = hashlib.sha256(credentials.credentials.encode("utf-8")).hexdigest()
        with get_db() as conn:
            user = fetchone(
                conn,
                "SELECT id, username, role, student_id, office, firstname, lastname FROM users WHERE id = ?",
                (user_id,),
            )
            session = fetchone(
                conn,
                """SELECT id FROM user_sessions
                   WHERE user_id = ? AND token_hash = ? AND revoked_at IS NULL
                     AND expires_at > datetime('now')""",
                (user_id, token_hash),
            )
            if session is not None:
                conn.execute("UPDATE user_sessions SET last_seen = datetime('now') WHERE id = ?", (session["id"],))
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Account no longer exists",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if session is None:
            raise HTTPException(
                status_code=401,
                detail="Session is expired or revoked; log in again",
                headers={"WWW-Authenticate": "Bearer"},
            )
        current = dict(user)
        current["_session_id"] = session["id"]
        current["_token_hash"] = token_hash
        if current["role"] not in roles:
            raise HTTPException(status_code=403, detail="Your role cannot access this endpoint")
        return current

    return dependency
