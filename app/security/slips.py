"""HMAC-signed clearance slip codes (R15).

Code format: student_id.expires_unix.nonce.signature
signature = HMAC-SHA256(HUB_SLIP_KEY, "student_id.expires_unix.nonce") hex digest.

The Hub also stores sha256(code) so slips can be revoked / looked up without
keeping the raw code in the database.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import get_settings


def _slip_key() -> str:
    settings = get_settings()
    key = settings.hub_slip_key
    if not key or len(key) < 16:
        raise ValueError("Set HUB_SLIP_KEY of at least 16 characters in .env")

    # Demo convenience:
    # If the user left the placeholder value, fall back to the starter kit key
    # so the UI can still issue/verify slips without immediate .env edits.
    #
    # For real deployment, set a unique HUB_SLIP_KEY.
    if key == "change-me-slip-signing-key":
        starter = settings.starter_hmac_key
        if starter and len(starter) >= 16:
            return starter

    return key


def _sign(message: str, key: str) -> str:
    return hmac.new(key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def code_hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def issue_slip(student_id: str, *, expire_minutes: int | None = None) -> dict[str, Any]:
    settings = get_settings()
    key = _slip_key()
    minutes = expire_minutes if expire_minutes is not None else settings.slip_expire_minutes
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=minutes)
    expires_unix = int(expires.timestamp())
    nonce = secrets.token_urlsafe(12)
    message = f"{student_id}.{expires_unix}.{nonce}"
    signature = _sign(message, key)
    code = f"{message}.{signature}"
    return {
        "code": code,
        "token_hash": code_hash(code),
        "student_id": student_id,
        "signature": signature,
        "expires_at": expires.strftime("%Y-%m-%d %H:%M:%S"),
        "expires_unix": expires_unix,
        "issued_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def verify_slip_code(code: str) -> dict[str, Any]:
    """Validate HMAC and expiry encoded in the code. Raises ValueError on failure."""
    key = _slip_key()
    parts = (code or "").strip().split(".")
    if len(parts) != 4:
        raise ValueError("invalid slip format")
    student_id, expires_unix_s, nonce, signature = parts
    message = f"{student_id}.{expires_unix_s}.{nonce}"
    expected = _sign(message, key)
    if not hmac.compare_digest(expected, signature):
        raise ValueError("invalid slip signature")
    try:
        expires_unix = int(expires_unix_s)
    except ValueError as exc:
        raise ValueError("invalid slip expiry") from exc
    if time.time() > expires_unix:
        raise ValueError("slip expired")
    return {
        "student_id": student_id,
        "expires_unix": expires_unix,
        "nonce": nonce,
        "signature": signature,
        "token_hash": code_hash(code),
    }
