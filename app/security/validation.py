"""Allow-list validation for API and import inputs (R11)."""

from __future__ import annotations

import re
from typing import Any

STUDENT_ID_RE = re.compile(r"^\d{4}-\d{5}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
OFFICES = frozenset({"library", "accounting", "student_affairs", "registrar"})
ROLES = frozenset({"student", "staff", "admin"})
REPORT_FORMATS = frozenset({"csv", "json", "xml"})


def require_student_id(value: Any) -> str:
    if not isinstance(value, str) or not STUDENT_ID_RE.fullmatch(value.strip()):
        raise ValueError("student_id must match YYYY-NNNNN")
    return value.strip()


def require_username(value: Any) -> str:
    if not isinstance(value, str) or not USERNAME_RE.fullmatch(value.strip()):
        raise ValueError("username must be 3–50 letters, digits, ., _, or -")
    return value.strip()


def require_office(value: Any, *, allow_registrar: bool = False) -> str:
    allowed = OFFICES if allow_registrar else OFFICES - {"registrar"}
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"office must be one of {sorted(allowed)}")
    return value


def require_role(value: Any) -> str:
    if not isinstance(value, str) or value not in ROLES:
        raise ValueError(f"role must be one of {sorted(ROLES)}")
    return value


def require_report_format(value: Any) -> str:
    if not isinstance(value, str) or value.lower() not in REPORT_FORMATS:
        raise ValueError("format must be csv, json, or xml")
    return value.lower()


def require_nonempty_str(value: Any, field: str, max_len: int = 200) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    text = value.strip()
    if not text or len(text) > max_len:
        raise ValueError(f"{field} must be 1–{max_len} characters")
    return text
