"""Registrar clearance report exports (R10): CSV, JSON, XML.

Student IDs are masked by default so reports are safe to post (R16).
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import xml.etree.ElementTree as ET

from app.database import fetchall
from app.security.masking import mask_student_id

FIELDS = ["student_id", "name", "program_code", "year_level",
          "library", "accounting", "student_affairs", "registrar", "overall"]


def build_report_rows(conn: sqlite3.Connection, mask_ids: bool = True) -> list[dict]:
    rows = fetchall(
        conn,
        """
        SELECT s.student_id, s.last_name, s.first_name, s.middle_initial,
               s.program_code, s.year_level, s.status AS registrar_status,
               COALESCE(lo.status, l.status) AS library_status,
               COALESCE(ao.status, a.status) AS accounting_status,
               COALESCE(sao.status, sa.status) AS sa_status
        FROM students s
        LEFT JOIN library_status l ON l.student_id = s.student_id
        LEFT JOIN accounting_status a ON a.student_id = s.student_id
        LEFT JOIN student_affairs_status sa ON sa.student_id = s.student_id
        LEFT JOIN office_status_overrides lo ON lo.student_id = s.student_id AND lo.office = 'library'
        LEFT JOIN office_status_overrides ao ON ao.student_id = s.student_id AND ao.office = 'accounting'
        LEFT JOIN office_status_overrides sao ON sao.student_id = s.student_id AND sao.office = 'student_affairs'
        ORDER BY s.student_id
        """,
    )
    report: list[dict] = []
    for r in rows:
        offices = {
            "library": r["library_status"] or "HOLD",
            "accounting": r["accounting_status"] or "HOLD",
            "student_affairs": r["sa_status"] or "HOLD",
            "registrar": "CLEARED" if r["registrar_status"] == "ENROLLED" else "HOLD",
        }
        name = f"{r['last_name']}, {r['first_name']} {r['middle_initial'] or ''}".strip()
        report.append({
            "student_id": mask_student_id(r["student_id"]) if mask_ids else r["student_id"],
            "name": name,
            "program_code": r["program_code"],
            "year_level": r["year_level"],
            **offices,
            "overall": "CLEARED" if all(v == "CLEARED" for v in offices.values()) else "HOLD",
        })
    return report


def render_report(rows: list[dict], fmt: str) -> tuple[str, str]:
    """Return (media_type, body)."""
    if fmt == "json":
        return "application/json", json.dumps(rows, indent=2)
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
        return "text/csv", buf.getvalue()
    if fmt == "xml":
        root = ET.Element("clearance_report")
        for rec in rows:
            student = ET.SubElement(root, "student")
            for key in FIELDS:
                child = ET.SubElement(student, key)
                child.text = str(rec[key])
        body = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")
        return "application/xml", body
    raise ValueError(f"unsupported report format: {fmt!r} (use csv, json, or xml)")


def export_report(conn: sqlite3.Connection, fmt: str, mask_ids: bool = True) -> tuple[str, str]:
    return render_report(build_report_rows(conn, mask_ids), fmt.lower())
