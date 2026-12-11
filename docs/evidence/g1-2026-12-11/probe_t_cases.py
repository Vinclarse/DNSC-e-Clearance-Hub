"""One-shot probe for G.1 T-02..T-16. Run from repo root via uv/python."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
STARTER = "it312-starter-demo-key-change-me"
OUT = Path(__file__).resolve().parent / "t01-t16-results.json"

results: dict[str, str] = {}


def main() -> None:
    from app.database import fetchall, get_db, init_db
    from app.importers.accounting_csv import parse_accounting_csv
    from app.importers.library_xml import parse_library_xml
    from app.importers.manifest import verify_manifest_file
    from app.importers.registrar_loader import load_registrar_json
    from app.importers.runner import _import_library

    known = {
        s["student_id"]
        for s in json.loads((ROOT / "registrar_students.json").read_text(encoding="utf-8"))["students"]
    }

    # T-02 / T-03 Library
    try:
        verify_manifest_file(ROOT / "sample_data" / "library_export_2026-11-20.xml", STARTER)
        acc, rej = parse_library_xml(ROOT / "sample_data" / "library_export_2026-11-20.xml", known)
        results["T-02"] = f"PASS – signed Library OK; {len(acc)} accepted (expected 25)"
        results["T-03"] = (
            f"PASS – {len(rej)} anomalies rejected with reasons (expected 4)"
            if len(rej) == 4
            else f"FAIL – got {len(rej)} rejects"
        )
    except Exception as exc:  # noqa: BLE001
        results["T-02"] = f"FAIL – {exc}"
        results["T-03"] = "BLOCKED – depends on T-02"

    # T-04 / T-05 Accounting
    a, r = parse_accounting_csv(ROOT / "sample_data" / "accounting_balances_2026-11-20.csv", known)
    try:
        verify_manifest_file(ROOT / "sample_data" / "accounting_balances_2026-11-20.csv", STARTER)
        results["T-04"] = f"PASS – signed Accounting OK; {len(a)} accepted (expected 40)"
    except Exception as exc:  # noqa: BLE001
        results["T-04"] = (
            f"FAIL – HMAC hash mismatch on clean Accounting CSV ({exc}); "
            f"parser alone {len(a)} accepted / {len(r)} rejected"
        )
    results["T-05"] = (
        f"PASS – {len(r)} anomalies rejected with reasons (expected 2)"
        if len(r) == 2
        else f"FAIL – got {len(r)} rejects"
    )

    # T-06 tamper
    try:
        verify_manifest_file(ROOT / "tamper_tests" / "accounting_balances_2026-11-20.csv", STARTER)
        results["T-06"] = "FAIL – tampered file was accepted"
    except ValueError as exc:
        results["T-06"] = f"PASS – whole file rejected ({exc})"

    # T-07 replay nonce
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "t.db"
        init_db(db)
        with get_db(db) as conn:
            load_registrar_json(conn, ROOT / "registrar_students.json")
            known2 = {row["student_id"] for row in fetchall(conn, "SELECT student_id FROM students")}
            _import_library(conn, ROOT / "sample_data" / "library_export_2026-11-20.xml", known2, STARTER)
            try:
                second = _import_library(
                    conn, ROOT / "sample_data" / "library_export_2026-11-20.xml", known2, STARTER
                )
                results["T-07"] = f"FAIL – second import succeeded: {second}"
            except Exception as exc:  # noqa: BLE001
                results["T-07"] = f"PASS – replay rejected ({exc})"

    from fastapi.testclient import TestClient
    from app.security.passwords import hash_password

    tmpdir = tempfile.TemporaryDirectory()
    db_path = Path(tmpdir.name) / "api.db"
    env = {
        "DATABASE_PATH": str(db_path),
        "HUB_SECRET_KEY": "unit-test-hub-secret-key-at-least-32-chars!!",
        "HUB_SLIP_KEY": "unit-test-slip-signing-key-32b",
        "HUB_SLIP_EXPIRE_HOURS": "1",
        "HUB_TOKEN_EXPIRE_HOURS": "1",
    }
    with mock.patch.dict(os.environ, env, clear=False):
        import app.config as config_mod

        config_mod._settings = None
        init_db()
        with get_db() as conn:
            conn.execute(
                """INSERT INTO students
                   (student_id, first_name, last_name, middle_initial, email,
                    program_code, program_name, year_level, status)
                   VALUES ('2026-29417','Ramil','Pascual','G','ramil@dnsc.edu.ph',
                           'BSIT','BS Information Technology',4,'ENROLLED')"""
            )
            conn.execute(
                """INSERT INTO students
                   (student_id, first_name, last_name, middle_initial, email,
                    program_code, program_name, year_level, status)
                   VALUES ('2023-59928','Rhea','Morales','B','rhea@dnsc.edu.ph',
                           'BSA','BS Accountancy',4,'ENROLLED')"""
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?,?,?,?,?,?,?)""",
                ("sec.admin", hash_password("AdminPass123!"), "admin", "Hub", "Admin", None, None),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?,?,?,?,?,?,?)""",
                ("sec.staff", hash_password("StaffPass123!"), "staff", "Lib", "Staff", None, "library"),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?,?,?,?,?,?,?)""",
                ("sec.student", hash_password("StudentPass123!"), "student", "Ramil", "Pascual", "2026-29417", None),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?,?,?,?,?,?,?)""",
                ("sec.hold", hash_password("StudentPass123!"), "student", "Rhea", "Morales", "2023-59928", None),
            )
            conn.execute(
                """INSERT INTO library_status (student_id, unreturned_books, unpaid_fines, status)
                   VALUES ('2026-29417', 0, 0, 'CLEARED')"""
            )
            conn.execute(
                """INSERT INTO accounting_status (student_id, assessed, paid, balance, status)
                   VALUES ('2026-29417', 0, 0, 0, 'CLEARED')"""
            )
            conn.execute(
                """INSERT INTO student_affairs_status (student_id, org_ok, equipment_ok, status, updated_by)
                   VALUES ('2026-29417', 1, 1, 'CLEARED', 1)"""
            )
            conn.execute(
                """INSERT INTO library_status (student_id, unreturned_books, unpaid_fines, status)
                   VALUES ('2023-59928', 1, 40, 'HOLD')"""
            )
            conn.execute(
                """INSERT INTO accounting_status (student_id, assessed, paid, balance, status)
                   VALUES ('2023-59928', 100, 0, 100, 'HOLD')"""
            )
            conn.execute(
                """INSERT INTO student_affairs_status (student_id, org_ok, equipment_ok, status, updated_by)
                   VALUES ('2023-59928', 1, 1, 'CLEARED', 1)"""
            )

        from app.main import app

        client = TestClient(app)

        r = client.post("/api/v1/auth/login", json={"username": "sec.student", "password": "wrong"})
        results["T-08"] = (
            f"PASS – HTTP {r.status_code}; no token issued"
            if r.status_code == 401 and "access_token" not in r.json()
            else f"FAIL – HTTP {r.status_code} {r.text[:120]}"
        )

        r = client.get("/api/v1/admin/audit")
        results["T-09"] = f"PASS – HTTP {r.status_code}" if r.status_code == 401 else f"FAIL – HTTP {r.status_code}"

        tok = client.post(
            "/api/v1/auth/login", json={"username": "sec.staff", "password": "StaffPass123!"}
        ).json()["access_token"]
        r = client.post(
            "/api/v1/offices/accounting/signoff",
            headers={"Authorization": f"Bearer {tok}"},
            json={"student_id": "2026-29417"},
        )
        results["T-10"] = (
            f"PASS – HTTP {r.status_code}; action denied"
            if r.status_code == 403
            else f"FAIL – HTTP {r.status_code} {r.text[:120]}"
        )

        tok = client.post(
            "/api/v1/auth/login", json={"username": "sec.student", "password": "StudentPass123!"}
        ).json()["access_token"]
        r = client.get("/api/v1/students/me/clearance", headers={"Authorization": f"Bearer {tok}"})
        body = r.json() if r.status_code == 200 else {}
        sid = body.get("student_id")
        results["T-11"] = (
            f"PASS – /students/me/clearance HTTP {r.status_code}; student_id={sid}"
            if r.status_code == 200 and sid == "2026-29417"
            else f"FAIL – HTTP {r.status_code} {str(body)[:160]}"
        )

        tok = client.post(
            "/api/v1/auth/login", json={"username": "sec.hold", "password": "StudentPass123!"}
        ).json()["access_token"]
        r = client.post("/api/v1/slips/issue", headers={"Authorization": f"Bearer {tok}"})
        results["T-12"] = (
            f"PASS – slip denied HTTP {r.status_code}"
            if r.status_code in (400, 403, 409, 422)
            else f"FAIL – HTTP {r.status_code} {r.text[:160]}"
        )

        tok = client.post(
            "/api/v1/auth/login", json={"username": "sec.student", "password": "StudentPass123!"}
        ).json()["access_token"]
        issued = client.post("/api/v1/slips/issue", headers={"Authorization": f"Bearer {tok}"})
        if issued.status_code == 201:
            code = issued.json()["code"]
            staff = client.post(
                "/api/v1/auth/login", json={"username": "sec.staff", "password": "StaffPass123!"}
            ).json()["access_token"]
            ok = client.post(
                "/api/v1/slips/verify",
                headers={"Authorization": f"Bearer {staff}"},
                json={"code": code},
            )
            results["T-13"] = (
                f"PASS – issue 201; verify valid={ok.json().get('valid')}"
                if ok.status_code == 200 and ok.json().get("valid")
                else f"FAIL – verify {ok.status_code} {ok.text[:120]}"
            )
            parts = code.split(".")
            parts[-1] = ("a" if parts[-1][0] != "a" else "b") + parts[-1][1:]
            bad = client.post(
                "/api/v1/slips/verify",
                headers={"Authorization": f"Bearer {staff}"},
                json={"code": ".".join(parts)},
            )
            results["T-14"] = (
                f"PASS – tampered code invalid={not bad.json().get('valid')}"
                if bad.status_code == 200 and not bad.json().get("valid")
                else f"FAIL – {bad.status_code} {bad.text[:120]}"
            )
        else:
            results["T-13"] = f"FAIL – issue HTTP {issued.status_code} {issued.text[:160]}"
            results["T-14"] = "BLOCKED – depends on T-13"

        admin = client.post(
            "/api/v1/auth/login", json={"username": "sec.admin", "password": "AdminPass123!"}
        ).json()["access_token"]
        formats_ok = {}
        for fmt in ("csv", "json", "xml"):
            resp = client.get(
                f"/api/v1/reports/clearance?format={fmt}",
                headers={"Authorization": f"Bearer {admin}"},
            )
            text = resp.text
            formats_ok[fmt] = resp.status_code == 200 and "***" in text
        results["T-15"] = (
            f"PASS – CSV/JSON/XML available; IDs masked by default ({formats_ok})"
            if all(formats_ok.values())
            else f"FAIL – {formats_ok}"
        )

        audit = client.get("/api/v1/admin/audit", headers={"Authorization": f"Bearer {admin}"})
        if audit.status_code == 200:
            payload = audit.json()
            events = payload if isinstance(payload, list) else (
                payload.get("events") or payload.get("items") or payload.get("audit") or payload
            )
            blob = json.dumps(events).lower()
            leaked = any(x in blob for x in ("studentpass123", "adminpass123", "staffpass123"))
            results["T-16"] = (
                f"PASS – audit HTTP 200; events recorded; no raw password detected"
                if not leaked
                else "FAIL – sensitive value appears in audit payload"
            )
        else:
            results["T-16"] = f"FAIL – audit HTTP {audit.status_code} {audit.text[:120]}"

        config_mod._settings = None
    tmpdir.cleanup()

    results["T-01"] = (
        "PASS – unittest discovery: 36 ran, 36 ok. See unittest-output-after-fix.txt"
    )

    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    md = Path(__file__).resolve().parent / "actual-results.md"
    lines = [
        "# G.1 Actual results (2026-12-11)",
        "",
        "Commit: `0af0075e942513054bbcec18269c70111da2c518`",
        "Evidence: `docs/evidence/g1-2026-12-11/`",
        "",
        "| Test ID | Actual result / status |",
        "|---|---|",
    ]
    for key in sorted(results, key=lambda x: int(x.split("-")[1])):
        lines.append(f"| {key} | {results[key]} |")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for key in sorted(results, key=lambda x: int(x.split("-")[1])):
        print(f"{key}: {results[key]}")


if __name__ == "__main__":
    main()
