# Run the Hub API Locally (Windows)

This guide runs the Hub API and its Registrar mock on the same computer. Use PowerShell and run commands from the project root (the folder containing `requirements.txt`).

## 1. Create the Python environment

If `.venv` already exists, skip the first command.

```powershell
py -m venv .venv
```

Install the project dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Create and edit `.env`

Create `.env` from the template if it is missing or empty:

```powershell
if (-not (Test-Path .env) -or (Get-Item .env).Length -eq 0) {
    Copy-Item .env.example .env -Force
}
notepad .env
```

Set these values in `.env`:

| Setting | Value / purpose |
|---|---|
| `HUB_SECRET_KEY` | Required for login tokens. Replace the placeholder with a unique secret at least 32 characters long. |
| `HUB_SLIP_KEY` | Required for HMAC-signed clearance slips. Unique secret at least 16 characters long. |
| `HUB_SLIP_EXPIRE_HOURS` | Slip lifetime in hours (default 72). |
| `HUB_HMAC_KEY` | Used when the Hub signs import manifests. |
| `STARTER_HMAC_KEY` | Demo key for starter-kit signed files. |
| `REGISTRAR_BASE_URL` | Keep as `http://127.0.0.1:8001` (no `/docs`). |
| `REGISTRAR_API_KEY` | Set a local development key. The Hub and Registrar mock must use the same value. |
| `DATABASE_PATH` | Defaults to `data/clearance.db`; SQLite creates this file when the Hub starts. |
| `DEADLINE_WORKING_DAYS` | Number of working days used by the deadline endpoint. |
| `DEADLINE_FROM_DATE` | Leave blank to use today's date, or set an ISO date such as `2026-12-04`. |
| `NAGER_DATE_URL` | Keep as `https://date.nager.at/api/v3/PublicHolidays` (the Hub adds the year and `PH`). |

Generate a fresh signing key and place it on the clipboard:

```powershell
Set-Clipboard -Value (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))")
```

Paste the clipboard value after `HUB_SECRET_KEY=` in `.env`, replacing the placeholder. If `Set-Clipboard` is unavailable, run the Python command by itself and copy its output. Keep `.env` private; Git ignores it. Do not put real keys in `.env.example` or screenshots.

`HUB_HMAC_KEY` is used by the signed import workflow. `STARTER_HMAC_KEY` is the demo key for starter files. They are not used to sign login tokens.

## 3. Create the first admin account

Do this once. If an admin account already exists, skip this step. The script prompts for the password and stores a bcrypt hash.

```powershell
.\.venv\Scripts\python.exe scripts\create_user.py --username hub.admin --role admin --firstname Hub --lastname Admin
```

The password must be at least 10 characters and no more than 72 UTF-8 bytes.

## 4. Start the Registrar mock

Open a **second PowerShell window** and navigate to the project root (the folder containing `requirements.txt`). Then load the same Registrar key from `.env` and start the mock:

```powershell
$registrarKeyLine = Get-Content .env | Where-Object { $_ -match '^REGISTRAR_API_KEY=' } | Select-Object -First 1
$env:REGISTRAR_API_KEY = $registrarKeyLine.Split('=', 2)[1].Trim()
.\.venv\Scripts\python.exe registrar_mock_api.py
```

Leave this window open. The mock listens on `http://127.0.0.1:8001`. Its health URL is `http://127.0.0.1:8001/api/v1/health`.

## 5. Start the Hub API

In the first PowerShell window, from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Leave this window open. The Hub creates/updates the SQLite schema at startup. Open:

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/v1/health`

Whenever `.env` changes, stop Uvicorn with **Ctrl+C** and restart it so the new settings load. Restart the Registrar mock too if its API key changes.

## 6. Sync students and use the API

In Swagger:

1. Call `POST /api/v1/auth/login` with the admin username and password.
2. Click **Authorize** and paste the returned `access_token` (Swagger adds the Bearer scheme).
3. Call `POST /api/v1/admin/sync-registrar`. A successful starter sync reports 40 students.
4. Create student logins with `POST /api/v1/admin/students`; the student ID must exist in the synced Registrar list.
5. Create office staff logins with `POST /api/v1/admin/officers`; this route sets the `staff` role and requires an office.

Other useful routes include `GET /api/v1/students?limit=100&offset=0` (staff/admin), `GET /api/v1/officers` and `GET /api/v1/officers/{officer_id}` (admin), and `GET /api/v1/students/me/clearance` (student).

The deadline route calls Nager.Date, so `GET /api/v1/deadline` needs internet access.

## Troubleshooting

| Response / symptom | Check |
|---|---|
| `503` asking for `HUB_SECRET_KEY` | Replace the placeholder in `.env`, fully restart Uvicorn, and retry login. |
| Registrar sync `502: Registrar API is unreachable` | Make sure the mock is running in its second window on port `8001`; check `REGISTRAR_BASE_URL`. |
| Registrar mock returns `401` | Ensure `.env` `REGISTRAR_API_KEY` matches the environment key used to start the mock. Restart both processes after changing it. |
| Student creation returns `404` | Sync Registrar first, then confirm the ID appears in `registrar_students.json` and `GET /api/v1/students`. |
| Login returns `401` | Confirm the account exists and the username/password match. Create the first admin with `scripts/create_user.py`. |

For API methods, request/response formats, and role access, see [API_SPEC.md](API_SPEC.md).
