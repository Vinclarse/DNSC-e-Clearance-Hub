"""Accounting CSV adapter (R9).

Maps daily Accounting export rows to accounting_status rows and
returns (accepted, rejects). Amounts may be quoted and carry
thousands separators ("10,450.50").
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path
from typing import Any

from app.importers.validation import parse_money, require_nonempty, require_student_id

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_payment_date(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if not ISO_DATE_RE.fullmatch(text):
        raise ValueError(f"invalid LastPaymentDate: {value!r}")
    try:
        date.fromisoformat(text)  # rejects 2026-13-01 etc.
    except ValueError:
        raise ValueError(f"impossible LastPaymentDate: {value!r}") from None
    return text


def map_accounting_row(row: dict[str, str], known_students: set[str]) -> dict[str, Any]:
    student_id = require_student_id(row.get("StudentNo"))
    if student_id not in known_students:
        raise ValueError(f"student not in Registrar masterlist: {student_id}")

    require_nonempty(row.get("Name"), "Name")
    term = require_nonempty(row.get("Term"), "Term")

    assessed = parse_money(row.get("Assessed"), "Assessed")
    paid = parse_money(row.get("Paid"), "Paid")
    balance = parse_money(row.get("Balance"), "Balance")
    last_payment_date = _parse_payment_date(row.get("LastPaymentDate"))

    status = "HOLD" if balance > 0 else "CLEARED"
    return {
        "student_id": student_id,
        "term": term,
        "assessed": assessed,
        "paid": paid,
        "balance": balance,
        "last_payment_date": last_payment_date,
        "status": status,
        "hold_reason": f"Outstanding balance {balance:.2f}" if status == "HOLD" else None,
    }


def parse_accounting_csv(path: Path, known_students: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    accepted: list[dict[str, Any]] = []
    rejects: list[dict[str, Any]] = []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        for line_no, row in enumerate(csv.DictReader(handle), start=2):
            raw = ",".join(f"{k}={v}" for k, v in row.items())
            try:
                accepted.append(map_accounting_row(row, known_students))
            except Exception as exc:  # reject this row, keep the rest
                rejects.append({"row_ref": f"line {line_no}", "reason": str(exc), "raw_data": raw[:1000]})
    return accepted, rejects
