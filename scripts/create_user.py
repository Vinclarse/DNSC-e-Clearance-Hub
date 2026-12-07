"""Create a local Hub account with a bcrypt password hash."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import fetchone, get_db, init_db
from app.security.passwords import hash_password

OFFICES = ("library", "accounting", "student_affairs")
ROLES = ("student", "staff", "admin")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument("--firstname", required=True)
    parser.add_argument("--lastname", required=True)
    parser.add_argument("--student-id")
    parser.add_argument("--office", choices=OFFICES)
    args = parser.parse_args()

    username = args.username.strip()
    if not 3 <= len(username) <= 50:
        parser.error("username must be 3-50 characters")
    if not args.firstname.strip() or not args.lastname.strip():
        parser.error("firstname and lastname cannot be empty")
    if args.role == "student" and (not args.student_id or args.office):
        parser.error("student accounts require --student-id and must not set --office")
    if args.role == "staff" and (not args.office or args.student_id):
        parser.error("staff accounts require --office and must not set --student-id")
    if args.role == "admin" and (args.office or args.student_id):
        parser.error("admin accounts must not set --office or --student-id")

    password = getpass.getpass("Password (10-72 UTF-8 bytes): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        parser.error("passwords do not match")
    if len(password) < 10 or len(password.encode("utf-8")) > 72:
        parser.error("password must be at least 10 characters and at most 72 UTF-8 bytes")

    init_db()
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        parser.error(str(exc))
    with get_db() as conn:
        if fetchone(conn, "SELECT id FROM users WHERE username = ?", (username,)):
            parser.error("username already exists")
        if args.student_id and fetchone(conn, "SELECT student_id FROM students WHERE student_id = ?", (args.student_id,)) is None:
            parser.error("student ID is not in the Registrar masterlist; sync Registrar first")
        conn.execute(
            """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (username, password_hash, args.role, args.firstname.strip(), args.lastname.strip(), args.student_id, args.office),
        )
    print(f"Created {args.role} account: {username}")


if __name__ == "__main__":
    main()
