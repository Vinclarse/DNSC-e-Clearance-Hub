"""Data-integration tests (R9/R10/R14 + automation helpers).

Standard-library unittest so they run with a bare Python:
    python -m pytest tests/            (if pytest is installed)
    python -m unittest discover tests  (no dependencies)
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import fetchall, get_db, init_db
from app.importers.accounting_csv import map_accounting_row, parse_accounting_csv
from app.importers.library_xml import map_borrower, parse_library_xml
from app.importers.manifest import verify_manifest_file
from app.importers.registrar_loader import load_registrar_json
from app.importers.reports import build_report_rows, export_report
from app.importers.runner import holds_summary
from app.importers.validation import require_student_id
from app.security.masking import mask_student_id

KNOWN = {"2026-29417", "2023-59928"}
STARTER_KEY = "it312-starter-demo-key-change-me"


def borrower_xml(**overrides: str) -> ET.Element:
    fields = {
        "name": "MORALES, Rhea B.", "studentNo": "2023-59928", "program": "BSA",
        "yearLevel": "4", "email": "rhea@dnsc.edu.ph", "lastBorrowed": "10/27/2026",
        "unreturnedBooks": "0", "unpaidFines": "0.00",
    }
    fields.update(overrides)
    body = "".join(f"<{k}>{v}</{k}>" for k, v in fields.items())
    return ET.fromstring(f'<borrower card="LIB-TEST">{body}</borrower>')


class ValidationTests(unittest.TestCase):
    def test_valid_student_id(self):
        self.assertEqual(require_student_id("2026-29417"), "2026-29417")

    def test_short_student_id_rejected(self):
        with self.assertRaises(ValueError):
            require_student_id("2026-1234")

    def test_masking(self):
        self.assertEqual(mask_student_id("2026-29417"), "2026-***17")


class LibraryMapperTests(unittest.TestCase):
    def test_cleared_borrower(self):
        row = map_borrower(borrower_xml(), KNOWN)
        self.assertEqual(row["status"], "CLEARED")

    def test_hold_for_books_and_fines(self):
        row = map_borrower(borrower_xml(unreturnedBooks="1", unpaidFines="40.50"), KNOWN)
        self.assertEqual(row["status"], "HOLD")
        self.assertIn("unreturned", row["hold_reason"])

    def test_bad_name_format_rejected(self):
        with self.assertRaises(ValueError):
            map_borrower(borrower_xml(name="PASCUAL Ramil"), KNOWN)

    def test_impossible_date_rejected(self):
        with self.assertRaises(ValueError):
            map_borrower(borrower_xml(lastBorrowed="31/09/2026"), KNOWN)

    def test_negative_fines_rejected(self):
        with self.assertRaises(ValueError):
            map_borrower(borrower_xml(unpaidFines="-5.00"), KNOWN)

    def test_unknown_student_rejected(self):
        with self.assertRaises(ValueError):
            map_borrower(borrower_xml(studentNo="2025-77777"), KNOWN)

    def test_starter_file_counts(self):
        known = {s["student_id"] for s in json.loads((ROOT / "registrar_students.json").read_text(encoding="utf-8"))["students"]}
        accepted, rejects = parse_library_xml(ROOT / "sample_data" / "library_export_2026-11-20.xml", known)
        self.assertEqual((len(accepted), len(rejects)), (25, 4))


class AccountingMapperTests(unittest.TestCase):
    BASE = {"StudentNo": "2026-29417", "Name": "Navarro, Mark", "Term": "1S 2026-2027",
            "Assessed": "10,450.50", "Paid": "0.00", "Balance": "10,450.50", "LastPaymentDate": ""}

    def test_thousands_separators_and_hold(self):
        row = map_accounting_row(dict(self.BASE), KNOWN)
        self.assertEqual(row["balance"], 10450.50)
        self.assertEqual(row["status"], "HOLD")
        self.assertIsNone(row["last_payment_date"])

    def test_zero_balance_cleared(self):
        row = map_accounting_row({**self.BASE, "Paid": "10,450.50", "Balance": "0.00"}, KNOWN)
        self.assertEqual(row["status"], "CLEARED")

    def test_ghost_student_rejected(self):
        with self.assertRaises(ValueError):
            map_accounting_row({**self.BASE, "StudentNo": "2023-55555"}, KNOWN)

    def test_corrupted_amounts_rejected(self):
        with self.assertRaises(ValueError):
            map_accounting_row({**self.BASE, "Paid": "abc", "Balance": "x"}, KNOWN)

    def test_impossible_date_rejected(self):
        with self.assertRaises(ValueError):
            map_accounting_row({**self.BASE, "LastPaymentDate": "2026-13-01"}, KNOWN)

    def test_starter_file_counts(self):
        known = {s["student_id"] for s in json.loads((ROOT / "registrar_students.json").read_text(encoding="utf-8"))["students"]}
        accepted, rejects = parse_accounting_csv(ROOT / "sample_data" / "accounting_balances_2026-11-20.csv", known)
        self.assertEqual((len(accepted), len(rejects)), (40, 2))


class ManifestTests(unittest.TestCase):
    def test_starter_manifest_verifies(self):
        manifest = verify_manifest_file(ROOT / "sample_data" / "accounting_balances_2026-11-20.csv", STARTER_KEY)
        self.assertEqual(manifest["source"], "accounting")

    def test_tampered_file_rejected(self):
        with self.assertRaises(ValueError):
            verify_manifest_file(ROOT / "tamper_tests" / "accounting_balances_2026-11-20.csv", STARTER_KEY)

    def test_wrong_key_rejected(self):
        with self.assertRaises(ValueError):
            verify_manifest_file(ROOT / "sample_data" / "library_export_2026-11-20.xml", "wrong-key")


class EndToEndImportTests(unittest.TestCase):
    def test_import_reports_and_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            init_db(db)
            with get_db(db) as conn:
                self.assertEqual(load_registrar_json(conn, ROOT / "registrar_students.json"), 40)
            # Exercise parsers through the DB the same way the runner stores them
            from app.importers.runner import _import_accounting, _import_library
            with get_db(db) as conn:
                known = {r["student_id"] for r in fetchall(conn, "SELECT student_id FROM students")}
                lib = _import_library(conn, ROOT / "sample_data" / "library_export_2026-11-20.xml", known, STARTER_KEY)
                acct = _import_accounting(conn, ROOT / "sample_data" / "accounting_balances_2026-11-20.csv", known, STARTER_KEY)
                self.assertEqual((lib["accepted"], lib["rejects"]), (25, 4))
                self.assertEqual((acct["accepted"], acct["rejects"]), (40, 2))

                rejects = fetchall(conn, "SELECT COUNT(*) AS n FROM import_rejects")
                self.assertEqual(rejects[0]["n"], 6)

                summary = holds_summary(conn)
                self.assertGreater(summary["counts"]["library"], 0)
                self.assertGreater(summary["counts"]["accounting"], 0)
                self.assertEqual(summary["counts"]["registrar_loa"], 1)

                rows = build_report_rows(conn, mask_ids=True)
                self.assertEqual(len(rows), 40)
                self.assertTrue(all("***" in r["student_id"] for r in rows))

                for fmt in ("csv", "json", "xml"):
                    _, body = export_report(conn, fmt)
                    self.assertTrue(body)
                _, xml_body = export_report(conn, "xml")
                self.assertIn("<clearance_report>", xml_body)

                # Replay of the same signed file must be rejected
                with self.assertRaises(ValueError):
                    _import_library(conn, ROOT / "sample_data" / "library_export_2026-11-20.xml", known, STARTER_KEY)


if __name__ == "__main__":
    unittest.main()
