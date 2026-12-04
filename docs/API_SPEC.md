# Hub REST API Specification (R5-R7)

Base path: `/api/v1`. The API serves local JSON over HTTP during development. Start the Hub on `127.0.0.1:8000`. Login uses bcrypt password hashes and expiring JWT bearer tokens; role and office checks protect the routes.

## Hub endpoints

| Method | Path | Purpose | Request | Success | Errors |
|---|---|---|---|---|---|
| GET | `/health` | Liveness check | None | `200 {"status":"ok"}` | — |
| POST | `/auth/login` | Verify credentials and issue a bearer token | `{"username":"alex","password":"..."}` | `200 LoginResponse` | `401` invalid credentials; `503` signing key not configured |
| POST | `/admin/students` | Create a student login linked to the Registrar roster | Admin bearer token; `{"username":"alex","password":"long-passphrase","firstname":"Alex","lastname":"Santos","student_id":"2026-12345"}` | `201 StudentAccount` | `401` missing/invalid token; `403` non-admin; `404` unknown student ID; `409` duplicate username; `422` invalid fields |
| POST | `/admin/officers` | Create an office staff login | Admin bearer token; `{"username":"lib.staff","password":"long-passphrase","firstname":"Library","lastname":"Staff","office":"library"}` | `201 Officer` (`role` is set to `staff`) | `401` missing/invalid token; `403` non-admin; `409` duplicate username; `422` invalid fields |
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
| POST | `/admin/sync-registrar` | Fetch and upsert Registrar masterlist | Admin bearer token | `200 {"status":"synced","students_synced":40}` | `401` missing/invalid token; `403` wrong role; `502` Registrar unavailable, HTTP error, invalid JSON, or invalid records |

`LoginResponse` example:

```json
{
  "access_token": "<signed JWT>",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": {"role": "student", "office": null, "student_id": "2026-12345", "firstname": "Alex", "lastname": "Santos"}
}
```

Student account creation requires a Registrar ID and has no office field. Officer account creation requires an office and has no student ID or caller-supplied role:

```json
{"username":"alex","password":"long-passphrase","firstname":"Alex","lastname":"Santos","student_id":"2026-12345"}
```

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

The script prompts for the password and stores a bcrypt hash. Log in as that admin, then use `POST /api/v1/admin/students` or `POST /api/v1/admin/officers` to create accounts. Student accounts require a Registrar student ID, so sync the masterlist first. Officer creation sets the staff role and requires an office. The API stores only the bcrypt hash and never returns the password. Send the login response's `access_token` on later requests as `Authorization: Bearer <token>`. Staff accounts can only act for their assigned office; admins can act across offices. Security work still required outside these routes includes audit logging, slip tokens, and HTTPS for deployment.
