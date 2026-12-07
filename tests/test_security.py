"""Security Engineer tests (R11–R16).

Run:
    python -m unittest tests.test_security
    python -m unittest discover tests
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.security.hmac_manifest import verify_manifest_file
from app.security.masking import mask_student_id
from app.security.passwords import hash_password, verify_password
from app.security.validation import (
    require_office,
    require_report_format,
    require_role,
    require_student_id,
    require_username,
)


class PasswordTests(unittest.TestCase):
    def test_hash_and_verify_roundtrip(self):
        hashed = hash_password("StudentPass123!")
        self.assertTrue(hashed.startswith("$2"))
        self.assertTrue(verify_password("StudentPass123!", hashed))
        self.assertFalse(verify_password("wrong-password", hashed))

    def test_short_password_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("short")


class ValidationTests(unittest.TestCase):
    def test_student_id_allow_list(self):
        self.assertEqual(require_student_id("2026-29417"), "2026-29417")

    def test_sql_injection_shaped_id_rejected(self):
        for bad in ("2026-29417; DROP TABLE users--", "1 OR 1=1", "' OR '1'='1", "2026"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    require_student_id(bad)

    def test_username_office_role_format(self):
        self.assertEqual(require_username("hub.admin"), "hub.admin")
        self.assertEqual(require_office("library"), "library")
        self.assertEqual(require_role("admin"), "admin")
        self.assertEqual(require_report_format("CSV"), "csv")
        with self.assertRaises(ValueError):
            require_office("registrar")
        with self.assertRaises(ValueError):
            require_role("superuser")


class MaskingTests(unittest.TestCase):
    def test_mask_student_id(self):
        self.assertEqual(mask_student_id("2026-29417"), "2026-***17")
        self.assertEqual(mask_student_id("2023-59928"), "2023-***28")


class SlipHmacTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "HUB_SLIP_KEY": "unit-test-slip-signing-key-32b",
            "HUB_SLIP_EXPIRE_HOURS": "1",
        }
        patcher = mock.patch.dict(os.environ, self.env, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        import app.config as config_mod
        import app.security.slips as slips_mod

        config_mod._settings = None
        self.slips = slips_mod

    def tearDown(self):
        import app.config as config_mod

        config_mod._settings = None

    def test_issue_and_verify(self):
        issued = self.slips.issue_slip("2026-29417")
        verified = self.slips.verify_slip_code(issued["code"])
        self.assertEqual(verified["student_id"], "2026-29417")
        self.assertEqual(verified["token_hash"], issued["token_hash"])
        self.assertEqual(verified["token_hash"], hashlib.sha256(issued["code"].encode()).hexdigest())

    def test_tampered_signature_rejected(self):
        issued = self.slips.issue_slip("2026-29417")
        parts = issued["code"].split(".")
        parts[-1] = ("0" if parts[-1][0] != "0" else "1") + parts[-1][1:]
        with self.assertRaises(ValueError) as ctx:
            self.slips.verify_slip_code(".".join(parts))
        self.assertIn("signature", str(ctx.exception))

    def test_wrong_key_rejected(self):
        issued = self.slips.issue_slip("2026-29417")
        with mock.patch.dict(os.environ, {"HUB_SLIP_KEY": "completely-different-slip-key"}):
            import app.config as config_mod

            config_mod._settings = None
            with self.assertRaises(ValueError):
                self.slips.verify_slip_code(issued["code"])
            config_mod._settings = None


class ManifestHmacTests(unittest.TestCase):
    def test_starter_key_accepts_clean_signed_pair(self):
        clean = ROOT / "sample_data"
        candidates = list(clean.glob("*.csv")) + list(clean.glob("*.xml"))
        if not candidates:
            self.skipTest("no sample_data signed files present")
        # Prefer a file that still has a sibling manifest
        target = None
        for path in candidates:
            if Path(str(path) + ".manifest.json").exists():
                target = path
                break
        if target is None:
            # fall back to drop_folder / archive is flaky; build a tiny signed pair
            self._assert_roundtrip_manifest()
            return
        verify_manifest_file(target, "it312-starter-demo-key-change-me")

    def test_tampered_file_rejected(self):
        tampered = ROOT / "tamper_tests" / "accounting_balances_2026-11-20.csv"
        if not tampered.exists():
            self.skipTest("tamper_tests sample missing")
        with self.assertRaises(ValueError) as ctx:
            verify_manifest_file(tampered, "it312-starter-demo-key-change-me")
        self.assertTrue(
            "hash mismatch" in str(ctx.exception).lower()
            or "signature" in str(ctx.exception).lower()
            or "altered" in str(ctx.exception).lower()
        )

    def _assert_roundtrip_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "balances.csv"
            path.write_text("student_id,balance\n2026-29417,0.00\n", encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            body = {
                "file": path.name,
                "sha256": digest,
                "nonce": "test-nonce-1",
                "issued_at": "2026-12-01T00:00:00Z",
            }
            key = "it312-starter-demo-key-change-me"
            canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
            body["signature"] = hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()
            Path(str(path) + ".manifest.json").write_text(json.dumps(body), encoding="utf-8")
            verify_manifest_file(path, key)
            path.write_text("student_id,balance\n2026-29417,999.00\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_manifest_file(path, key)


class ApiSecurityTests(unittest.TestCase):
    """HTTP-level role and token checks against an isolated temp database."""

    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
        except ImportError as exc:  # pragma: no cover
            raise unittest.SkipTest(f"fastapi not installed: {exc}") from exc

        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmpdir.name) / "security.db"
        cls.env_patch = mock.patch.dict(
            os.environ,
            {
                "DATABASE_PATH": str(cls.db_path),
                "HUB_SECRET_KEY": "unit-test-hub-secret-key-at-least-32-chars!!",
                "HUB_SLIP_KEY": "unit-test-slip-signing-key-32b",
                "HUB_SLIP_EXPIRE_HOURS": "1",
                "HUB_TOKEN_EXPIRE_HOURS": "1",
            },
            clear=False,
        )
        cls.env_patch.start()
        import app.config as config_mod

        config_mod._settings = None
        from app.database import get_db, init_db
        from app.security.passwords import hash_password

        init_db()
        with get_db() as conn:
            conn.execute(
                """INSERT INTO students
                   (student_id, first_name, last_name, middle_initial, email,
                    program_code, program_name, year_level, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("2026-29417", "Ramil", "Pascual", "G", "ramil@dnsc.edu.ph",
                 "BSIT", "BS Information Technology", 4, "ENROLLED"),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?, ?, 'admin', 'Hub', 'Admin', NULL, NULL)""",
                ("sec.admin", hash_password("AdminPass123!")),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?, ?, 'staff', 'Lib', 'Staff', NULL, 'library')""",
                ("sec.staff", hash_password("StaffPass123!")),
            )
            conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?, ?, 'student', 'Ramil', 'Pascual', '2026-29417', NULL)""",
                ("sec.student", hash_password("StudentPass123!")),
            )
            conn.execute(
                """INSERT INTO library_status
                   (student_id, unreturned_books, unpaid_fines, status)
                   VALUES ('2026-29417', 0, 0, 'CLEARED')"""
            )
            conn.execute(
                """INSERT INTO accounting_status
                   (student_id, assessed, paid, balance, status)
                   VALUES ('2026-29417', 0, 0, 0, 'CLEARED')"""
            )
            conn.execute(
                """INSERT INTO student_affairs_status
                   (student_id, org_ok, equipment_ok, status, updated_by)
                   VALUES ('2026-29417', 1, 1, 'CLEARED', 1)"""
            )

        from app.main import app

        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        import app.config as config_mod

        config_mod._settings = None
        cls.env_patch.stop()
        cls._tmpdir.cleanup()

    def _login(self, username: str, password: str) -> str:
        response = self.client.post("/api/v1/auth/login", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["access_token"]

    def test_missing_token_is_401(self):
        response = self.client.get("/api/v1/admin/audit")
        self.assertEqual(response.status_code, 401)

    def test_student_cannot_access_admin_audit(self):
        token = self._login("sec.student", "StudentPass123!")
        response = self.client.get(
            "/api/v1/admin/audit",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 403)

    def test_staff_cannot_act_for_other_office(self):
        token = self._login("sec.staff", "StaffPass123!")
        response = self.client.post(
            "/api/v1/offices/accounting/signoff",
            headers={"Authorization": f"Bearer {token}"},
            json={"student_id": "2026-29417"},
        )
        self.assertEqual(response.status_code, 403)

    def test_garbage_token_is_401(self):
        response = self.client.get(
            "/api/v1/profile",
            headers={"Authorization": "Bearer not.a.real.jwt"},
        )
        self.assertEqual(response.status_code, 401)

    def test_hmac_slip_issue_and_verify_and_tamper(self):
        token = self._login("sec.student", "StudentPass123!")
        issued = self.client.post(
            "/api/v1/slips/issue",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(issued.status_code, 201, issued.text)
        code = issued.json()["code"]
        self.assertEqual(len(code.split(".")), 4)

        staff = self._login("sec.staff", "StaffPass123!")
        ok = self.client.post(
            "/api/v1/slips/verify",
            headers={"Authorization": f"Bearer {staff}"},
            json={"code": code},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertTrue(ok.json()["valid"])

        parts = code.split(".")
        parts[-1] = ("a" if parts[-1][0] != "a" else "b") + parts[-1][1:]
        bad = self.client.post(
            "/api/v1/slips/verify",
            headers={"Authorization": f"Bearer {staff}"},
            json={"code": ".".join(parts)},
        )
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(bad.json()["valid"])


if __name__ == "__main__":
    unittest.main()
