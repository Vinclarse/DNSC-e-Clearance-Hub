"""FastAPI entry point and Hub REST routes for R5-R7."""

from __future__ import annotations

import re
import sqlite3
from datetime import timedelta
from typing import Literal

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.clients.holidays import HolidayAPIError, calculate_deadline, fetch_ph_holidays
from app.clients.registrar import RegistrarAPIError, fetch_students
from app.config import get_settings
from app.database import execute, fetchone, get_db, init_db
from app.importers.registrar_loader import load_students
from app.importers.reports import export_report
from app.security.auth import create_access_token, require_roles, verify_password

Office = Literal["library", "accounting", "student_affairs"]
STUDENT_ID_PATTERN = re.compile(r"^\d{4}-\d{5}$")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")

app = FastAPI(
    title="DNSC e-Clearance Hub API",
    version="1.0.0",
    description="REST API for the locally hosted e-Clearance Hub.",
)


@app.on_event("startup")
def startup() -> None:
    init_db()


class OfficeAction(BaseModel):
    student_id: str
    reason: str | None = Field(default=None, max_length=500)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=72)


class AccountCreateBase(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=10, max_length=72)
    firstname: str = Field(min_length=1, max_length=60)
    lastname: str = Field(min_length=1, max_length=60)

    class Config:
        extra = "forbid"


class StudentAccountCreate(AccountCreateBase):
    student_id: str


class OfficerCreate(AccountCreateBase):
    office: Office


class StudentAffairsUpdate(BaseModel):
    org_ok: bool
    equipment_ok: bool
    notes: str | None = Field(default=None, max_length=1000)


def _require_student(student_id: str) -> None:
    if not STUDENT_ID_PATTERN.fullmatch(student_id):
        raise HTTPException(status_code=422, detail="student_id must use YYYY-NNNNN format")


def _check_office_access(user: dict, office: str) -> None:
    if user["role"] == "staff" and user["office"] != office:
        raise HTTPException(status_code=403, detail="Staff may only act for their assigned office")


def _clearance(conn, student_id: str) -> dict:
    student = fetchone(
        conn,
        """SELECT student_id, last_name, first_name, middle_initial, program_code,
                  program_name, year_level, email, status
           FROM students WHERE student_id = ?""",
        (student_id,),
    )
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found; sync the Registrar masterlist first")

    library = fetchone(conn, "SELECT status, hold_reason FROM library_status WHERE student_id = ?", (student_id,))
    accounting = fetchone(conn, "SELECT status, hold_reason FROM accounting_status WHERE student_id = ?", (student_id,))
    affairs = fetchone(conn, "SELECT status, hold_reason FROM student_affairs_status WHERE student_id = ?", (student_id,))

    office_status = {
        "library": (library["status"], library["hold_reason"]) if library else ("HOLD", "No Library record imported yet"),
        "accounting": (accounting["status"], accounting["hold_reason"]) if accounting else ("HOLD", "No Accounting record imported yet"),
        "student_affairs": (affairs["status"], affairs["hold_reason"]) if affairs else ("HOLD", "No Student Affairs record yet"),
        "registrar": ("CLEARED", None) if student["status"] == "ENROLLED" else ("HOLD", "Student is on Leave of Absence" if student["status"] == "LOA" else "Registrar status needs review"),
    }

    overrides = conn.execute(
        "SELECT office, status, reason FROM office_status_overrides WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    for override in overrides:
        office_status[override["office"]] = (override["status"], override["reason"])

    offices = {office: {"status": status, "reason": reason} for office, (status, reason) in office_status.items()}
    overall = "CLEARED" if all(item["status"] == "CLEARED" for item in offices.values()) else "HOLD"
    name = f"{student['last_name']}, {student['first_name']} {student['middle_initial'] or ''}".strip()
    return {
        "student_id": student["student_id"],
        "name": name,
        "program_code": student["program_code"],
        "program_name": student["program_name"],
        "year_level": student["year_level"],
        "overall": overall,
        "offices": offices,
    }


@app.get("/api/v1/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/auth/login", tags=["auth"])
def login(payload: LoginRequest) -> dict:
    with get_db() as conn:
        user = fetchone(
            conn,
            "SELECT id, username, password_hash, role, firstname, lastname, student_id, office FROM users WHERE username = ?",
            (payload.username.strip(),),
        )
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    user_data = dict(user)
    token, expires_in = create_access_token(user_data)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": {
            "role": user_data["role"],
            "office": user_data["office"],
            "student_id": user_data["student_id"],
            "firstname": user_data["firstname"],
            "lastname": user_data["lastname"],
        },
    }


def _create_account(username: str, password: str, firstname: str, lastname: str,
                    role: Literal["student", "staff"], student_id: str | None, office: str | None) -> dict:
    username = username.strip()
    firstname = firstname.strip()
    lastname = lastname.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise HTTPException(status_code=422, detail="Username may contain letters, numbers, dot, underscore, and hyphen")
    if not firstname or not lastname:
        raise HTTPException(status_code=422, detail="firstname and lastname cannot be empty")
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Password cannot exceed 72 UTF-8 bytes")
    if role == "student":
        _require_student(student_id)

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    with get_db() as conn:
        if fetchone(conn, "SELECT id FROM users WHERE username = ?", (username,)):
            raise HTTPException(status_code=409, detail="Username already exists")
        if student_id and fetchone(conn, "SELECT student_id FROM students WHERE student_id = ?", (student_id,)) is None:
            raise HTTPException(status_code=404, detail="Student ID is not in the Registrar masterlist")
        try:
            cursor = conn.execute(
                """INSERT INTO users (username, password_hash, role, firstname, lastname, student_id, office)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (username, password_hash, role, firstname, lastname, student_id, office),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Username already exists or account data is invalid") from exc
    return {
        "id": cursor.lastrowid,
        "username": username,
        "role": role,
        "firstname": firstname,
        "lastname": lastname,
        "student_id": student_id,
        "office": office,
    }


@app.post("/api/v1/admin/students", status_code=201, tags=["admin", "students"])
def create_student_account(payload: StudentAccountCreate, current_user: dict = Depends(require_roles("admin"))) -> dict:
    return _create_account(
        payload.username, payload.password, payload.firstname, payload.lastname,
        "student", payload.student_id, None,
    )


@app.post("/api/v1/admin/officers", status_code=201, tags=["admin", "officers"])
def create_officer_account(payload: OfficerCreate, current_user: dict = Depends(require_roles("admin"))) -> dict:
    return _create_account(
        payload.username, payload.password, payload.firstname, payload.lastname,
        "staff", None, payload.office,
    )


@app.get("/api/v1/students/me/clearance", tags=["students"])
def my_clearance(current_user: dict = Depends(require_roles("student"))) -> dict:
    student_id = current_user["student_id"]
    if not student_id:
        raise HTTPException(status_code=403, detail="Student account has no linked student ID")
    with get_db() as conn:
        return _clearance(conn, student_id)


@app.get("/api/v1/students", tags=["students"])
def list_students(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(require_roles("staff", "admin")),
) -> dict:
    """List synced Registrar student records; student IDs are unmasked for staff use."""
    with get_db() as conn:
        total = fetchone(conn, "SELECT COUNT(*) AS total FROM students")["total"]
        rows = conn.execute(
            """SELECT student_id, first_name, last_name, middle_initial,
                      program_code, program_name, year_level, email, status
               FROM students ORDER BY last_name, first_name, student_id LIMIT ? OFFSET ?""",
            (limit, offset),
        ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "data": [dict(row) for row in rows]}


@app.get("/api/v1/officers", tags=["officers"])
def list_officers(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(require_roles("admin")),
) -> dict:
    """List staff accounts without credential fields."""
    with get_db() as conn:
        total = fetchone(conn, "SELECT COUNT(*) AS total FROM users WHERE role = 'staff'")["total"]
        rows = conn.execute(
            """SELECT id, username, firstname, lastname, office
               FROM users WHERE role = 'staff'
               ORDER BY office, lastname, firstname, id LIMIT ? OFFSET ?""",
            (limit, offset),
        ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "data": [dict(row) for row in rows]}


@app.get("/api/v1/officers/{officer_id}", tags=["officers"])
def get_officer(officer_id: int, current_user: dict = Depends(require_roles("admin"))) -> dict:
    """Fetch one staff account by its Hub user ID."""
    with get_db() as conn:
        officer = fetchone(
            conn,
            """SELECT id, username, firstname, lastname, office
               FROM users WHERE id = ? AND role = 'staff'""",
            (officer_id,),
        )
    if officer is None:
        raise HTTPException(status_code=404, detail="Officer not found")
    return dict(officer)


@app.get("/api/v1/students/{student_id}/clearance", tags=["students"])
def student_clearance(student_id: str, current_user: dict = Depends(require_roles("staff", "admin"))) -> dict:
    _require_student(student_id)
    with get_db() as conn:
        return _clearance(conn, student_id)


@app.post("/api/v1/offices/{office}/signoff", tags=["offices"])
def sign_off(office: Office, payload: OfficeAction, current_user: dict = Depends(require_roles("staff", "admin"))) -> dict:
    student_id = payload.student_id
    _require_student(student_id)
    _check_office_access(current_user, office)
    with get_db() as conn:
        if fetchone(conn, "SELECT student_id FROM students WHERE student_id = ?", (student_id,)) is None:
            raise HTTPException(status_code=404, detail="Student not found")
        execute(
            conn,
            """INSERT INTO office_status_overrides (student_id, office, status, reason, updated_at)
               VALUES (?, ?, 'CLEARED', NULL, datetime('now'))
               ON CONFLICT(student_id, office) DO UPDATE SET
                   status='CLEARED', reason=NULL, updated_at=datetime('now')""",
            (student_id, office),
        )
        return _clearance(conn, student_id)


@app.post("/api/v1/offices/{office}/hold", tags=["offices"])
def put_hold(office: Office, payload: OfficeAction, current_user: dict = Depends(require_roles("staff", "admin"))) -> dict:
    student_id = payload.student_id
    _require_student(student_id)
    _check_office_access(current_user, office)
    reason = (payload.reason or "").strip()
    if not reason:
        raise HTTPException(status_code=422, detail="A reason is required to put a student on HOLD")
    with get_db() as conn:
        if fetchone(conn, "SELECT student_id FROM students WHERE student_id = ?", (student_id,)) is None:
            raise HTTPException(status_code=404, detail="Student not found")
        execute(
            conn,
            """INSERT INTO office_status_overrides (student_id, office, status, reason, updated_at)
               VALUES (?, ?, 'HOLD', ?, datetime('now'))
               ON CONFLICT(student_id, office) DO UPDATE SET
                   status='HOLD', reason=excluded.reason, updated_at=datetime('now')""",
            (student_id, office, reason),
        )
        return _clearance(conn, student_id)


@app.put("/api/v1/student-affairs/{student_id}", tags=["student-affairs"])
def update_student_affairs(student_id: str, payload: StudentAffairsUpdate, current_user: dict = Depends(require_roles("staff", "admin"))) -> dict:
    _require_student(student_id)
    _check_office_access(current_user, "student_affairs")
    with get_db() as conn:
        if fetchone(conn, "SELECT student_id FROM students WHERE student_id = ?", (student_id,)) is None:
            raise HTTPException(status_code=404, detail="Student not found")
        reasons = []
        if not payload.org_ok:
            reasons.append("Organization membership not cleared")
        if not payload.equipment_ok:
            reasons.append("Equipment not returned")
        status = "HOLD" if reasons else "CLEARED"
        execute(
            conn,
            """INSERT INTO student_affairs_status
                   (student_id, org_ok, equipment_ok, notes, status, hold_reason, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
               ON CONFLICT(student_id) DO UPDATE SET
                   org_ok=excluded.org_ok, equipment_ok=excluded.equipment_ok,
                   notes=excluded.notes, status=excluded.status,
                   hold_reason=excluded.hold_reason, updated_at=datetime('now')""",
            (student_id, payload.org_ok, payload.equipment_ok, payload.notes, status, "; ".join(reasons) or None),
        )
        execute(conn, "DELETE FROM office_status_overrides WHERE student_id = ? AND office = 'student_affairs'", (student_id,))
        return _clearance(conn, student_id)


@app.get("/api/v1/reports/clearance", tags=["reports"])
def clearance_report(format: Literal["json", "csv", "xml"] = "json", current_user: dict = Depends(require_roles("staff", "admin"))) -> Response:
    with get_db() as conn:
        media_type, body = export_report(conn, format, mask_ids=True)
    return Response(content=body, media_type=media_type)


@app.get("/api/v1/deadline", tags=["deadline"])
def clearance_deadline(current_user: dict = Depends(require_roles("student", "staff", "admin"))) -> dict:
    settings = get_settings()
    start = settings.deadline_from_date
    try:
        last_possible_date = start + timedelta(days=settings.deadline_working_days * 3)
        holidays = []
        for year in range(start.year, last_possible_date.year + 1):
            holidays.extend(fetch_ph_holidays(settings.nager_date_url, year))
        deadline, skipped = calculate_deadline(start, settings.deadline_working_days, holidays)
    except HolidayAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "from_date": start.isoformat(),
        "working_days": settings.deadline_working_days,
        "deadline": deadline.isoformat(),
        "skipped_days": skipped,
    }


@app.post("/api/v1/admin/sync-registrar", tags=["admin"])
def sync_registrar(current_user: dict = Depends(require_roles("admin"))) -> dict[str, int | str]:
    settings = get_settings()
    try:
        students = fetch_students(settings.registrar_base_url, settings.registrar_api_key)
        with get_db() as conn:
            count = load_students(conn, students)
    except RegistrarAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Registrar returned invalid student data: {exc}") from exc
    return {"status": "synced", "students_synced": count}
