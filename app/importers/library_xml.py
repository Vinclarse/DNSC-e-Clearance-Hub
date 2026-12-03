"""Library XML adapter (R9).

Reads <borrowers><borrower> records, maps them to library_status rows,
and returns (accepted, rejects). One bad row never kills the file:
it is rejected with a reason and the rest still import.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any

from app.importers.validation import require_int, require_nonempty, require_student_id

# "LAST, First M." — upper-case surname, comma, given name, optional initial.
NAME_RE = re.compile(r"^[A-Z][A-Z\s'\-]+,\s+[A-Za-z][A-Za-z\s'\-]*(\s+[A-Z]\.)?$")
DATE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def _parse_last_borrowed(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    match = DATE_RE.fullmatch(text)
    if not match:
        raise ValueError(f"invalid lastBorrowed date: {value!r}")
    month, day, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        datetime(year, month, day)  # rejects 31/09/2026 etc.
    except ValueError:
        raise ValueError(f"impossible lastBorrowed date: {value!r}") from None
    return f"{year:04d}-{month:02d}-{day:02d}"


def map_borrower(elem: ET.Element, known_students: set[str]) -> dict[str, Any]:
    name = require_nonempty(elem.findtext("name"), "name")
    if not NAME_RE.fullmatch(name):
        raise ValueError(f"name not in LAST, First M. format: {name!r}")

    student_id = require_student_id(elem.findtext("studentNo"))
    if student_id not in known_students:
        raise ValueError(f"borrower not in Registrar masterlist: {student_id}")

    require_nonempty(elem.findtext("program"), "program")  # library-local code, validated only
    require_int(elem.findtext("yearLevel"), "yearLevel")
    last_borrowed = _parse_last_borrowed(elem.findtext("lastBorrowed"))

    unreturned_books = require_int(elem.findtext("unreturnedBooks"), "unreturnedBooks")
    fines_text = (elem.findtext("unpaidFines") or "").strip()
    if not fines_text:
        raise ValueError("missing unpaidFines")
    try:
        unpaid_fines = float(fines_text)
    except ValueError:
        raise ValueError(f"non-numeric unpaidFines: {fines_text!r}") from None
    if unpaid_fines < 0:
        raise ValueError(f"negative fines: {unpaid_fines}")

    status = "CLEARED"
    reasons: list[str] = []
    if unreturned_books > 0:
        status = "HOLD"
        reasons.append(f"{unreturned_books} unreturned book(s)")
    if unpaid_fines > 0:
        status = "HOLD"
        reasons.append(f"unpaid fines {unpaid_fines:.2f}")

    return {
        "student_id": student_id,
        "card": (elem.attrib.get("card") or "").strip() or None,
        "unreturned_books": unreturned_books,
        "unpaid_fines": unpaid_fines,
        "last_borrowed": last_borrowed,
        "status": status,
        "hold_reason": "; ".join(reasons) if reasons else None,
    }


def parse_library_xml(path: Path, known_students: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    root = ET.parse(path).getroot()
    accepted: list[dict[str, Any]] = []
    rejects: list[dict[str, Any]] = []
    seen: set[str] = set()

    for idx, borrower in enumerate(root.findall("borrower"), start=1):
        raw = ET.tostring(borrower, encoding="unicode")
        try:
            mapped = map_borrower(borrower, known_students)
            if mapped["student_id"] in seen:
                raise ValueError(f"duplicate borrower for student: {mapped['student_id']}")
            seen.add(mapped["student_id"])
            accepted.append(mapped)
        except Exception as exc:  # reject this row, keep the rest
            rejects.append({"row_ref": f"borrower[{idx}]", "reason": str(exc), "raw_data": raw[:1000]})
    return accepted, rejects
