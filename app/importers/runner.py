"""Automation runner (R1/R2).

One run:
  1. loads the Registrar masterlist into SQLite,
  2. verifies each drop-folder file against its signed manifest,
  3. imports Library XML and Accounting CSV, logging every reject,
  4. archives processed files,
  5. writes a timestamped log and a daily HOLD summary.

Office files enter the Hub only through this runner and the adapters.
"""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.database import execute, fetchall, fetchone, get_db, init_db
from app.importers.accounting_csv import parse_accounting_csv
from app.importers.library_xml import parse_library_xml
from app.importers.manifest import verify_manifest_file
from app.importers.registrar_loader import load_registrar_json

logger = logging.getLogger("hub.importer")


def _save_rejects(conn: sqlite3.Connection, source: str, file_name: str, rejects: list[dict[str, Any]]) -> None:
    for r in rejects:
        execute(
            conn,
            "INSERT INTO import_rejects (source, file_name, row_ref, reason, raw_data) VALUES (?, ?, ?, ?, ?)",
            (source, file_name, r.get("row_ref"), r["reason"], r.get("raw_data")),
        )


def _check_replay(conn: sqlite3.Connection, manifest: dict[str, Any], file_name: str) -> None:
    nonce = manifest.get("nonce", "")
    if fetchone(conn, "SELECT nonce FROM used_nonces WHERE nonce = ?", (nonce,)):
        raise ValueError(f"replay detected: nonce already used ({file_name})")
    execute(conn, "INSERT INTO used_nonces (nonce, file_name) VALUES (?, ?)", (nonce, file_name))


def _import_library(conn: sqlite3.Connection, path: Path, known: set[str], key: str) -> dict[str, Any]:
    manifest = verify_manifest_file(path, key)  # whole-file gate, before reading records
    _check_replay(conn, manifest, path.name)
    accepted, rejects = parse_library_xml(path, known)
    _save_rejects(conn, "library", path.name, rejects)
    for row in accepted:
        execute(
            conn,
            """
            INSERT INTO library_status (student_id, card, unreturned_books, unpaid_fines,
                                        last_borrowed, status, hold_reason, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(student_id) DO UPDATE SET
                card=excluded.card, unreturned_books=excluded.unreturned_books,
                unpaid_fines=excluded.unpaid_fines, last_borrowed=excluded.last_borrowed,
                status=excluded.status, hold_reason=excluded.hold_reason, imported_at=datetime('now')
            """,
            (row["student_id"], row["card"], row["unreturned_books"], row["unpaid_fines"],
             row["last_borrowed"], row["status"], row["hold_reason"]),
        )
    return {"file": path.name, "source": "library", "accepted": len(accepted), "rejects": len(rejects)}


def _import_accounting(conn: sqlite3.Connection, path: Path, known: set[str], key: str) -> dict[str, Any]:
    manifest = verify_manifest_file(path, key)
    _check_replay(conn, manifest, path.name)
    accepted, rejects = parse_accounting_csv(path, known)
    _save_rejects(conn, "accounting", path.name, rejects)
    for row in accepted:
        execute(
            conn,
            """
            INSERT INTO accounting_status (student_id, term, assessed, paid, balance,
                                           last_payment_date, status, hold_reason, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(student_id) DO UPDATE SET
                term=excluded.term, assessed=excluded.assessed, paid=excluded.paid,
                balance=excluded.balance, last_payment_date=excluded.last_payment_date,
                status=excluded.status, hold_reason=excluded.hold_reason, imported_at=datetime('now')
            """,
            (row["student_id"], row["term"], row["assessed"], row["paid"], row["balance"],
             row["last_payment_date"], row["status"], row["hold_reason"]),
        )
    return {"file": path.name, "source": "accounting", "accepted": len(accepted), "rejects": len(rejects)}


def holds_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    def holds(table: str) -> list[dict]:
        return [dict(r) for r in fetchall(conn, f"SELECT student_id, hold_reason FROM {table} WHERE status = 'HOLD' ORDER BY student_id")]

    library = holds("library_status")
    accounting = holds("accounting_status")
    affairs = holds("student_affairs_status")
    loa = [r["student_id"] for r in fetchall(conn, "SELECT student_id FROM students WHERE status = 'LOA' ORDER BY student_id")]
    return {
        "library": library,
        "accounting": accounting,
        "student_affairs": affairs,
        "registrar_loa": loa,
        "counts": {"library": len(library), "accounting": len(accounting),
                   "student_affairs": len(affairs), "registrar_loa": len(loa)},
    }


def _archive(path: Path, archive_dir: Path) -> None:
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.move(str(path), str(archive_dir / f"{stamp}_{path.name}"))
    manifest = Path(str(path) + ".manifest.json")
    if manifest.exists():
        shutil.move(str(manifest), str(archive_dir / f"{stamp}_{manifest.name}"))


def run_import(use_starter_key: bool = True, db_path: Path | None = None) -> dict[str, Any]:
    settings = get_settings()
    init_db(db_path)
    settings.log_path.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = settings.log_path / f"import_{stamp}.log"
    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.handlers = [handler, logging.StreamHandler()]
    logger.setLevel(logging.INFO)
    logger.propagate = False

    key = settings.starter_hmac_key if use_starter_key else settings.hub_hmac_key
    if not key:
        raise ValueError("No HMAC key configured (set STARTER_HMAC_KEY or HUB_HMAC_KEY)")

    started = datetime.now().isoformat(timespec="seconds")
    results: list[dict[str, Any]] = []
    rejects_total = 0
    files_processed = 0

    with get_db(db_path) as conn:
        run_id = execute(conn, "INSERT INTO import_runs (started_at) VALUES (?)", (started,)).lastrowid

        synced = load_registrar_json(conn, settings.registrar_json)
        logger.info("Registrar masterlist loaded: %s students", synced)
        known = {r["student_id"] for r in fetchall(conn, "SELECT student_id FROM students")}

        settings.drop_path.mkdir(parents=True, exist_ok=True)
        jobs = [(p, _import_library) for p in sorted(settings.drop_path.glob("*.xml"))]
        jobs += [(p, _import_accounting) for p in sorted(settings.drop_path.glob("*.csv"))]

        for path, importer in jobs:
            source = "library" if path.suffix == ".xml" else "accounting"
            try:
                result = importer(conn, path, known, key)
                results.append(result)
                rejects_total += result["rejects"]
                files_processed += 1
                logger.info("%s: accepted=%s rejects=%s", path.name, result["accepted"], result["rejects"])
                _archive(path, settings.archive_path)
            except Exception as exc:  # whole-file reject: bad signature, hash, replay, missing manifest
                logger.error("REJECTED file %s: %s", path.name, exc)
                _save_rejects(conn, source, path.name, [{"row_ref": "file", "reason": str(exc), "raw_data": ""}])
                rejects_total += 1

        summary = holds_summary(conn)
        finished = datetime.now().isoformat(timespec="seconds")
        execute(
            conn,
            "UPDATE import_runs SET finished_at=?, files_processed=?, rejects_count=?, holds_summary=? WHERE id=?",
            (finished, files_processed, rejects_total, json.dumps(summary), run_id),
        )

    summary_file = settings.log_path / f"holds_summary_{datetime.now().strftime('%Y%m%d')}.json"
    summary_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("HOLD summary written to %s", summary_file)
    handler.close()

    return {
        "run_id": run_id, "started_at": started, "finished_at": finished,
        "files_processed": files_processed, "rejects_count": rejects_total,
        "results": results, "holds_summary": summary, "log_file": str(log_file),
    }
