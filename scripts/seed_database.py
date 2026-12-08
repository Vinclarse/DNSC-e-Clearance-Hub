"""Seed the local demo database and its initial login accounts.

Run from the project root:
    .venv312\\Scripts\\python.exe scripts\\seed_database.py

The script prompts for one admin password, one shared staff password, and one
shared student password. Passwords are hashed before storage and are never
written to this file. Existing accounts are left unchanged.

On the first run, signed office exports in drop_folder are processed through
the normal importer and valid files are archived. Use --import-office-files
to explicitly process the drop folder again; replay protection still applies.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.database import fetchall, fetchone, get_db, init_db
from app.importers.registrar_loader import load_registrar_json
from app.importers.runner import run_import
from app.security.passwords import hash_password


def prompt_password(label: str) -> str:
    while True:
        password = getpass.getpass(f"{label} password (10-72 UTF-8 bytes): ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            print("Passwords do not match; try again.")
            continue
        if len(password) < 10 or len(password.encode("utf-8")) > 72:
            print("Password must be at least 10 characters and at most 72 UTF-8 bytes.")
            continue
        return password


def create_account(
    conn,
    username: str,
    password: str,
    role: str,
    firstname: str,
    lastname: str,
    student_id: str | None = None,
    office: str | None = None,
) -> bool:
    if fetchone(conn, "SELECT id FROM users WHERE username = ?", (username,)):
        return False

    conn.execute(
        """INSERT INTO users
               (username, password_hash, role, firstname, lastname, student_id, office)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (username, hash_password(password), role, firstname, lastname, student_id, office),
    )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--import-office-files",
        action="store_true",
        help="Run the signed office-file importer even if the database already has an import run.",
    )
    args = parser.parse_args()

    admin_password = prompt_password("Admin")
    staff_password = prompt_password("Shared staff")
    student_password = prompt_password("Shared student")

    init_db()
    settings = get_settings()
    with get_db() as conn:
        roster_count = load_registrar_json(conn, settings.registrar_json)
        prior_runs = fetchone(conn, "SELECT COUNT(*) AS total FROM import_runs")["total"]

    print(f"Loaded or refreshed {roster_count} Registrar student records.")
    if args.import_office_files or prior_runs == 0:
        result = run_import()
        print(
            "Office import finished: "
            f"{result['files_processed']} file(s) processed, "
            f"{result['rejects_count']} reject(s)."
        )
    else:
        print("Office import skipped; an import run already exists. Use --import-office-files to run it again.")

    created = {"admin": 0, "staff": 0, "student": 0}
    with get_db() as conn:
        students = fetchall(
            conn,
            "SELECT student_id, first_name, last_name FROM students ORDER BY student_id",
        )
        if not students:
            raise SystemExit("No student roster records found; cannot create student accounts.")

        if create_account(conn, "hub.admin", admin_password, "admin", "Hub", "Admin"):
            created["admin"] += 1
        for username, firstname, lastname, office in (
            ("lib.staff", "Library", "Staff", "library"),
            ("accounting.staff", "Accounting", "Staff", "accounting"),
            ("student_affairs.staff", "Student Affairs", "Staff", "student_affairs"),
        ):
            if create_account(conn, username, staff_password, "staff", firstname, lastname, office=office):
                created["staff"] += 1

        for student in students:
            if create_account(
                conn,
                student["student_id"],
                student_password,
                "student",
                student["first_name"],
                student["last_name"],
                student_id=student["student_id"],
            ):
                created["student"] += 1

    print(
        "Created accounts: "
        f"{created['admin']} admin, {created['staff']} staff, "
        f"{created['student']} student. Existing accounts were not changed."
    )


if __name__ == "__main__":
    main()
