"""Registrar masterlist loader.

For now this reads the starter kit's registrar_students.json.
Later the API Developer swaps the source for the Registrar REST API
(R5) — the DB rows it produces stay identical.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from app.database import execute
from app.importers.validation import require_int, require_nonempty, require_student_id


def map_student(raw: dict[str, Any]) -> dict[str, Any]:
    year_level = require_int(str(raw.get("year_level", "")), "year_level")
    if year_level < 1:
        raise ValueError("year_level must be at least 1")

    program_code = require_nonempty(raw.get("program_code"), "program_code")
    if program_code not in {"AGRI", "CRIM", "EDMATH", "IS", "IT"}:
        raise ValueError(f"unknown Registrar program_code: {program_code!r}")

    status = require_nonempty(raw.get("status"), "status").upper()
    if status not in {"ENROLLED", "LOA"}:
        raise ValueError(f"unknown Registrar status: {status!r}")

    return {
        "student_id": require_student_id(str(raw.get("student_id", ""))),
        "last_name": require_nonempty(raw.get("last_name"), "last_name"),
        "first_name": require_nonempty(raw.get("first_name"), "first_name"),
        "middle_initial": (raw.get("middle_initial") or "").strip() or None,
        "program_code": program_code,
        "program_name": require_nonempty(raw.get("program_name"), "program_name"),
        "year_level": year_level,
        "email": require_nonempty(raw.get("email"), "email").lower(),
        "status": status,
    }


def load_students(conn: sqlite3.Connection, students: list[dict[str, Any]]) -> int:
    count = 0
    for raw in students:
        s = map_student(raw)
        execute(
            conn,
            """
            INSERT INTO students (student_id, last_name, first_name, middle_initial,
                                  program_code, program_name, year_level, email, status, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(student_id) DO UPDATE SET
                last_name=excluded.last_name, first_name=excluded.first_name,
                middle_initial=excluded.middle_initial, program_code=excluded.program_code,
                program_name=excluded.program_name, year_level=excluded.year_level,
                email=excluded.email, status=excluded.status, synced_at=datetime('now')
            """,
            (s["student_id"], s["last_name"], s["first_name"], s["middle_initial"],
             s["program_code"], s["program_name"], s["year_level"], s["email"], s["status"]),
        )
        execute(
            conn,
            """
            INSERT OR IGNORE INTO student_affairs_status (student_id, org_ok, equipment_ok, status)
            VALUES (?, 1, 1, 'CLEARED')
            """,
            (s["student_id"],),
        )
        count += 1
    return count


def load_registrar_json(conn: sqlite3.Connection, json_path: Path) -> int:
    payload = json.loads(Path(json_path).read_text(encoding="utf-8"))
    return load_students(conn, payload["students"])
