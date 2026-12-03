"""Mask student IDs for public/posted reports (R16).

Kept tiny on purpose — the Security Engineer owns and extends this module.
Format: 2026-29417 -> 2026-***17
"""

from __future__ import annotations


def mask_student_id(student_id: str) -> str:
    if not student_id or "-" not in student_id:
        if len(student_id or "") <= 4:
            return "****"
        return student_id[:2] + "*" * (len(student_id) - 4) + student_id[-2:]
    year, number = student_id.split("-", 1)
    if len(number) <= 2:
        return f"{year}-**"
    return f"{year}-{'*' * (len(number) - 2)}{number[-2:]}"
