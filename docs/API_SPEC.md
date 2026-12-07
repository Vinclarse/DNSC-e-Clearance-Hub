# Hub REST API Specification (R5-R7)

Base path: `/api/v1`. The API serves local JSON over HTTP during development. Start the Hub on `127.0.0.1:8000`. Login uses bcrypt password hashes and expiring JWT bearer tokens backed by server-side SQLite sessions; role and office checks protect the routes.

## Hub endpoints

| Method | Path | Purpose | Request | Success | Errors |
|---|---|---|---|---|---|
| GET | `/health` | Liveness check | None | `200 {"status":"ok"}` | — |
| POST | `/auth/login` | Verify credentials and issue a bearer token | `{"username":"alex","password":"..."}` | `200 LoginResponse` | `401` invalid credentials; `503` signing key not configured |
| GET | `/auth/me` | Return the authenticated user's profile and role | Bearer token for any role | `200 {"id":1,"username":"alex","role":"student","firstname":"Alex","lastname":"Santos","student_id":"2026-12345","office":null}` | `401` missing/invalid token |
| POST | `/auth/logout` | Revoke the current session | Bearer token for any role | `200 {"status":"logged_out"}` | `401` missing/invalid, expired, or revoked session |
| GET | `/auth/sessions` | List the current user's active sessions (no tokens returned) | Bearer token for any role | `200 {"data":[{"id":1,"created_at":"...","last_seen":"...","expires_at":"...","current":true}]}` | `401` missing/invalid, expired, or revoked session |
| DELETE | `/auth/sessions/{session_id}` | Revoke one of the current user's sessions | Bearer token for any role; session ID | `200 {"status":"session_revoked","session_id":2}` | `401` missing/invalid, expired, or revoked session; `404` active session not owned by user or absent |
| GET | `/profile` | Read the authenticated account's profile, including linked Registrar student details when applicable | Bearer token for any role | `200 Profile` | `401` missing/invalid token; `404` account absent |
| PATCH | `/profile/password` | Change the authenticated account's password and revoke its other active sessions | Bearer token; `{"current_password":"old-passphrase","new_password":"new-passphrase"}` (10–72 characters; at most 72 UTF-8 bytes) | `200 {"status":"password_changed"}` | `400` current password incorrect; `401` missing/invalid token; `404` account absent; `422` invalid or unchanged new password |
| POST | `/admin/students` | Create a student login linked to the Registrar roster | Admin bearer token; student identity, contact, program/year, and status fields must match the synced Registrar row | `201 StudentAccount` | `401` missing/invalid token; `403` non-admin; `404` unknown student ID; `409` duplicate username; `422` mismatched/invalid fields |
| POST | `/admin/officers` | Create an office staff login | Admin bearer token; `{"username":"lib.staff","password":"long-passphrase","firstname":"Library","lastname":"Staff","office":"library"}` | `201 Officer` (`role` is set to `staff`) | `401` missing/invalid token; `403` non-admin; `409` duplicate username; `422` invalid fields |
| PATCH | `/admin/students/{student_id}` | Update a student login | Admin bearer token; optional `username` and/or `password` | `200 StudentAccount` | `401` missing/invalid token; `403` non-admin; `404` account absent; `409` duplicate username; `422` empty/invalid patch |
| PATCH | `/admin/officers/{officer_id}` | Update an officer login | Admin bearer token; optional `username`, `password`, `firstname`, `lastname`, and/or `office` | `200 Officer` | `401` missing/invalid token; `403` non-admin; `404` account absent; `409` duplicate username; `422` empty/invalid patch |
| DELETE | `/admin/students/{student_id}` | Delete the student's login account | Admin bearer token; Registrar student ID | `204` no content | `401` missing/invalid token; `403` non-admin; `404` account absent; `422` malformed ID |
| DELETE | `/admin/officers/{officer_id}` | Delete one officer login account | Admin bearer token; Hub user ID from officer list | `204` no content | `401` missing/invalid token; `403` non-admin; `404` account absent |
| GET | `/students?limit=50&offset=0` | List synced Registrar students | Staff/admin bearer token; `limit` 1–100, `offset` 0+ | `200 {"total":40,"limit":50,"offset":0,"data":[...]}` | `401` missing/invalid token; `403` student role; `422` invalid pagination |
| GET | `/officers?limit=50&offset=0` | List staff officer accounts | Admin bearer token; `limit` 1–100, `offset` 0+ | `200 {"total":2,"limit":50,"offset":0,"data":[...]}` | `401` missing/invalid token; `403` non-admin; `422` invalid pagination |
| GET | `/officers/{officer_id}` | Fetch one staff officer account | Admin bearer token; Hub user ID | `200 Officer` | `401` missing/invalid token; `403` non-admin; `404` officer absent |
| GET | `/students/me/clearance` | Student's own clearance | Bearer token for role `student` | `200 Clearance` | `401` missing/invalid token; `403` wrong role; `404` no clearance record |
| GET | `/students/{student_id}/clearance` | Clearance lookup | Path ID `YYYY-NNNNN`; bearer token for `staff` or `admin` | `200 Clearance` | `401` missing/invalid token; `403` wrong role; `404` student absent; `422` malformed ID |
| POST | `/offices/{office}/signoff` | Mark office CLEARED | `{"student_id":"2026-12345","reason":"Optional note"}`; bearer token for `staff` or `admin` | `200 Clearance` | `401` missing/invalid token; `403` wrong role/office; `404` student absent; `422` invalid office/body |
| POST | `/offices/{office}/hold` | Set office HOLD | `{"student_id":"2026-12345","reason":"Reason required"}`; bearer token for `staff` or `admin` | `200 Clearance` | `401` missing/invalid token; `403` wrong role/office; `404` student absent; `422` missing reason/invalid office/body |
| PUT | `/student-affairs/{student_id}` | Save Student Affairs checks | `{"org_ok":true,"equipment_ok":false,"notes":"Return lab key"}`; Student Affairs staff or admin bearer token | `200 Clearance` | `401` missing/invalid token; `403` wrong role/office; `404` student absent; `422` invalid body/ID |
| GET | `/reports/clearance?format=json` | Export masked clearance report | `format=json`, `csv`, or `xml`; bearer token for `staff` or `admin` | `200` selected media type | `401` missing/invalid token; `403` wrong role; `422` unsupported format |
| GET | `/deadline` | Calculate deadline from configured start and working-day count | Bearer token for any role | `200 Deadline` | `401` missing/invalid token; `502` holiday service failure; `422` invalid configuration |
| POST | `/slips/issue` | Issue a short-lived clearance QR/slip code for the logged-in student when clearance is CLEARED | Student bearer token; no body | `201 {"code":"...","student_id":"2026-12345","expires_at":"..."}` | `401` missing/invalid token; `403` account has no student ID; `404` student absent; `409` clearance is on HOLD |
| POST | `/slips/verify` | Verify an issued slip and return current clearance status | Any authenticated role; `{"code":"..."}` | `200 SlipVerification` with `valid`, student, office statuses, and expiry | `401` missing/invalid token; `422` invalid body; invalid/expired/revoked codes return `200 {"valid":false,...}` |
| POST | `/admin/sync-registrar` | Fetch and upsert Registrar masterlist | Admin bearer token | `200 {"status":"synced","students_synced":40}` | `401` missing/invalid token; `403` wrong role; `502` Registrar unavailable, HTTP error, invalid JSON, or invalid records |
| GET | `/admin/rejects?limit=50&offset=0` | List import rejects without exposing raw source rows | Admin bearer token; pagination | `200 {"total":1,"limit":50,"offset":0,"data":[...]}` | `401` missing/invalid token; `403` non-admin; `422` invalid pagination |
| GET | `/admin/audit?limit=50&offset=0` | List API audit events for account, clearance, slip, and Registrar sync actions | Admin bearer token; pagination | `200 {"total":1,"limit":50,"offset":0,"data":[...]}` | `401` missing/invalid token; `403` non-admin; `422` invalid pagination |

## Role-based access

Every protected route requires `Authorization: Bearer <access_token>`. The API verifies the token, requires its server-side session to remain active, updates the session's last-seen time, reloads the user's current role from SQLite, and then checks route permissions. `/auth/me` lets the client read the current user's role for displaying the correct interface; backend route checks remain authoritative. Log in again after deploying session support because previously issued tokens have no session record. Logging out revokes only the current token; changing a password revokes all the account's other active sessions.

| Capability | Student | Staff | Admin |
|---|:---:|:---:|:---:|
| Read own profile and role (`GET /auth/me`) | Yes | Yes | Yes |
| Read complete own profile (`GET /profile`) | Yes | Yes | Yes |
| Change own password (`PATCH /profile/password`) | Yes | Yes | Yes |
| Read own clearance (`GET /students/me/clearance`) | Yes | — | — |
| List and look up students | — | Yes | Yes |
| Sign off or hold for assigned office | — | Assigned office only | Any office |
| Update Student Affairs checks | — | Student Affairs office only | Yes |
| Read clearance reports | — | Yes | Yes |
| Read deadline | Yes | Yes | Yes |
| Issue clearance slip | Own account, CLEARED only | — | — |
| Verify clearance slip | Yes | Yes | Yes |
| Create/delete student and officer accounts, sync Registrar, list officers | — | — | Yes |
| Read import rejects and API audit events | — | — | Yes |

`LoginResponse` example:

```json
{
  "access_token": "<signed JWT>",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": {"role": "student", "office": null, "student_id": "2026-12345", "firstname": "Alex", "lastname": "Santos"}
}
```

Student account creation requires a Registrar ID and has no office field. The submitted name, middle initial, email, program, year, and enrollment status are checked against that synced Registrar record; the Registrar remains the source of truth. Officer account creation requires an office and has no student ID or caller-supplied role:

```json
{
  "username": "rhea.morales",
  "password": "replace-with-a-strong-passphrase",
  "firstname": "Rhea",
  "lastname": "Morales",
  "student_id": "2023-59928",
  "middle_initial": "B",
  "email": "rhea.morales@dnsc.edu.ph",
  "program_code": "AGRI",
  "program_name": "Bachelor of Science in Agriculture",
  "year_level": 4,
  "enrollment_status": "ENROLLED"
}
```

The response includes the linked student profile. These Registrar fields are already stored in `students`; they are not duplicated into `users`. Student PATCH can change only the login username and password. Student names and academic fields remain Registrar-owned. Officer PATCH can change username, password, name, and office. Deleting an account removes only the login from `users`; it does not delete the Registrar record or office clearance data. Student accounts are limited to one per student ID.

Officer body example: `{"username":"lib.staff","password":"long-passphrase","firstname":"Library","lastname":"Staff","office":"library"}`. The API assigns `role: "staff"` automatically.

`Clearance` example:

```json
{
  "student_id": "2026-12345",
  "name": "Santos, Alex R.",
  "program_code": "IT",
  "program_name": "Information Technology",
  "year_level": 3,
  "overall": "HOLD",
  "offices": {
    "library": {"status": "CLEARED", "reason": null},
    "accounting": {"status": "HOLD", "reason": "Outstanding balance"},
    "student_affairs": {"status": "CLEARED", "reason": null},
    "registrar": {"status": "CLEARED", "reason": null}
  }
}
```

`Deadline` example:

```json
{
  "from_date": "2026-12-03",
  "working_days": 10,
  "deadline": "2026-12-17",
  "skipped_days": [{"date": "2026-12-05", "reason": "Weekend"}]
}
```

All API input is validated. SQLite queries use bound parameters. Reports are masked by default. Missing library/accounting imports count as HOLD. Office actions are stored as overrides so they do not rewrite the imported source values.

## External APIs consumed by the Hub

| API | Request | Hub behavior |
|---|---|---|
| Registrar mock | `GET {REGISTRAR_BASE_URL}/api/v1/students?page=N&size=20`, header `X-API-Key` | Follows pagination; maps timeout, HTTP errors, malformed JSON, and invalid student records to a Hub `502` response. |
| Nager.Date | `GET https://date.nager.at/api/v3/PublicHolidays/{year}/PH` | Fetches Philippine holidays for each calendar year in the calculation window, then skips those dates and weekends. |

## Local account setup

Set a unique `HUB_SECRET_KEY` (at least 32 characters) in `.env`. The first admin account must be bootstrapped locally because no admin token exists yet:

```powershell
python scripts\create_user.py --username hub.admin --role admin --firstname "Hub" --lastname "Admin"
```

The script prompts for the password and stores a bcrypt hash. Log in as that admin, then use `POST /api/v1/admin/students` or `POST /api/v1/admin/officers` to create accounts. Student accounts require a Registrar student ID, so sync the masterlist first. Officer creation sets the staff role and requires an office. The API stores only the bcrypt hash and never returns the password. Send the login response's `access_token` on later requests as `Authorization: Bearer <token>`. Staff accounts can only act for their assigned office; admins can act across offices. Slip issue/verify uses HMAC-SHA256 (`HUB_SLIP_KEY`); audit events are written for account, office, and slip actions. See [SECURITY.md](SECURITY.md) for the full R11–R16 map. Use HTTPS when deploying beyond local demo.
