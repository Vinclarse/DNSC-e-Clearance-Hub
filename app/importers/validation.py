"""Shared allow-list validation for imported records (supports R11)."""

from __future__ import annotations

import re

STUDENT_ID_RE = re.compile(r"^\d{4}-\d{5}$")


def require_student_id(value: str | None) -> str:
    text = (value or "").strip()
    if not STUDENT_ID_RE.fullmatch(text):
        raise ValueError(f"malformed student number: {value!r}")
    return text


def require_nonempty(value: str | None, field: str) -> str:
    text = (value or "").strip()
    if not text:
        raise ValueError(f"missing {field}")
    return text


def require_int(value: str | None, field: str) -> int:
    text = (value or "").strip()
    if not text:
        raise ValueError(f"missing {field}")
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"invalid {field}: {value!r}") from None


def parse_money(value: str | None, field: str) -> float:
    """Accounting amounts arrive quoted with thousands separators."""
    if value is None:
        raise ValueError(f"missing {field}")
    text = value.strip().replace(",", "").replace('"', "").strip()
    if not text:
        raise ValueError(f"empty {field}")
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"non-numeric {field}: {value!r}") from None
