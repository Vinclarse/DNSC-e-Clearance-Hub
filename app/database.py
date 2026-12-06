"""SQLite storage for the Hub.

Standard library only. All queries in the project must be parameterized;
no SQL string concatenation with user or file input is allowed (R13).
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    student_id     TEXT PRIMARY KEY,
    last_name      TEXT NOT NULL,
    first_name     TEXT NOT NULL,
    middle_initial TEXT,
    program_code   TEXT NOT NULL,
    program_name   TEXT NOT NULL,
    year_level     INTEGER NOT NULL,
    email          TEXT NOT NULL,
    status         TEXT NOT NULL,
    synced_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS library_status (
    student_id       TEXT PRIMARY KEY REFERENCES students(student_id),
    card             TEXT,
    unreturned_books INTEGER NOT NULL DEFAULT 0,
    unpaid_fines     REAL NOT NULL DEFAULT 0,
    last_borrowed    TEXT,
    status           TEXT NOT NULL CHECK(status IN ('CLEARED','HOLD')),
    hold_reason      TEXT,
    imported_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS accounting_status (
    student_id        TEXT PRIMARY KEY REFERENCES students(student_id),
    term              TEXT,
    assessed          REAL NOT NULL DEFAULT 0,
    paid              REAL NOT NULL DEFAULT 0,
    balance           REAL NOT NULL DEFAULT 0,
    last_payment_date TEXT,
    status            TEXT NOT NULL CHECK(status IN ('CLEARED','HOLD')),
    hold_reason       TEXT,
    imported_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS student_affairs_status (
    student_id  TEXT PRIMARY KEY REFERENCES students(student_id),
    org_ok      INTEGER NOT NULL DEFAULT 1,
    equipment_ok INTEGER NOT NULL DEFAULT 1,
    notes       TEXT,
    status      TEXT NOT NULL CHECK(status IN ('CLEARED','HOLD')),
    hold_reason TEXT,
    updated_by  INTEGER,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS office_status_overrides (
    student_id TEXT NOT NULL REFERENCES students(student_id),
    office TEXT NOT NULL CHECK(office IN ('library','accounting','student_affairs')),
    status TEXT NOT NULL CHECK(status IN ('CLEARED','HOLD')),
    reason TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (student_id, office)
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK(role IN ('student','staff','admin')),
    firstname     TEXT NOT NULL,
    lastname      TEXT NOT NULL,
    student_id    TEXT REFERENCES students(student_id),
    office        TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS import_rejects (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source     TEXT NOT NULL,
    file_name  TEXT NOT NULL,
    row_ref    TEXT,
    reason     TEXT NOT NULL,
    raw_data   TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS import_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at      TEXT NOT NULL,
    finished_at     TEXT,
    files_processed INTEGER NOT NULL DEFAULT 0,
    rejects_count   INTEGER NOT NULL DEFAULT 0,
    holds_summary   TEXT
);

CREATE TABLE IF NOT EXISTS used_nonces (
    nonce     TEXT PRIMARY KEY,
    file_name TEXT NOT NULL,
    used_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS clearance_slips (
    token_hash  TEXT PRIMARY KEY,
    student_id  TEXT NOT NULL REFERENCES students(student_id),
    issued_by   INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at  TEXT NOT NULL,
    revoked_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_clearance_slips_student
    ON clearance_slips(student_id, expires_at);

CREATE TABLE IF NOT EXISTS audit_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id  INTEGER NOT NULL,
    actor_username TEXT NOT NULL,
    action         TEXT NOT NULL,
    target_type    TEXT NOT NULL,
    target_id      TEXT,
    details        TEXT,
    created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS user_sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL,
    last_seen  TEXT NOT NULL DEFAULT (datetime('now')),
    revoked_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_user_sessions_user
    ON user_sessions(user_id, revoked_at, expires_at);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_settings().db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrate_legacy_user_names(conn)
        conn.commit()
    finally:
        conn.close()


def _migrate_legacy_user_names(conn: sqlite3.Connection) -> None:
    """Convert the earlier display_name user column to firstname/lastname."""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if "display_name" not in columns:
        return

    rows = conn.execute(
        "SELECT id, username, password_hash, role, display_name, student_id, office, created_at FROM users"
    ).fetchall()
    conn.execute(
        """CREATE TABLE users_new (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               username TEXT NOT NULL UNIQUE,
               password_hash TEXT NOT NULL,
               role TEXT NOT NULL CHECK(role IN ('student','staff','admin')),
               firstname TEXT NOT NULL,
               lastname TEXT NOT NULL,
               student_id TEXT REFERENCES students(student_id),
               office TEXT,
               created_at TEXT NOT NULL DEFAULT (datetime('now'))
           )"""
    )
    for row in rows:
        parts = (row["display_name"] or "").strip().split(maxsplit=1)
        firstname = parts[0] if parts else ""
        lastname = parts[1] if len(parts) > 1 else ""
        conn.execute(
            """INSERT INTO users_new
                   (id, username, password_hash, role, firstname, lastname, student_id, office, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (row["id"], row["username"], row["password_hash"], row["role"], firstname,
             lastname, row["student_id"], row["office"], row["created_at"]),
        )
    conn.execute("DROP TABLE users")
    conn.execute("ALTER TABLE users_new RENAME TO users")


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetchone(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
    return conn.execute(sql, params).fetchone()


def fetchall(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    return list(conn.execute(sql, params).fetchall())


def execute(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
    return conn.execute(sql, params)
