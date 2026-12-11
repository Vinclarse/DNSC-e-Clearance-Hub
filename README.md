# DNSC e-Clearance Hub (Track A)

**Status:** Data import (R1, R2, R9, R10 + R14), Hub API (R5–R7), and Security controls (R11–R16) are implemented. Front-end/QA polish continues under `client/` and `docs/FRONTEND_PLAN.md`.

Group project for IT312. Planned stack: **Python + FastAPI + SQLite** and a **plain HTML/CSS/JS** client (no Vite/React). The data-integration importer itself uses only the Python standard library.

Group Members:
Embodo, Erick Cyle
Gaan, Ivan Clark
Pamlian, Raihany
Piamonte, Norinne Gabrielle
Ramos, Angel Claire

## Folder map

| Path | Purpose |
|------|---------|
| `app/` | Future Hub backend package |
| `app/api/` | Reserved for route modules; current FastAPI entry point is `app/main.py` |
| `app/clients/` | Registrar + Nager.Date clients |
| `app/importers/` | Library XML + Accounting CSV adapters |
| `app/security/` | Auth, validation, HMAC, slips, masking, audit (R11–R16) |
| `app/services/` | Future clearance computation |
| `client/` | Plain HTML/CSS/JS Hub UI (no Vite) |
| `scripts/` | Import / seed / schedule helpers |
| `tests/` | Data-integration + security tests |
| `docs/` | API, data mapping, security specs |
| `data/` | SQLite database file location |
| `drop_folder/` | Incoming office export files |
| `archive/` | Processed import files |
| `logs/` | Automation logs and HOLD summaries |
| `sample_data/` | Backup copies of starter exports |
| `tamper_tests/` | Starter kit tampered file (must be rejected) |

## Starter kit files (at project root)

- `registrar_mock_api.py` — mock Registrar REST API
- `registrar_students.json` — synthetic student masterlist
- `verify_manifest.py` — reference HMAC manifest checker

## Data integration (implemented)

Detailed rules: `docs/DATA_MAPPING.md`.

```powershell
# 1. Import drop_folder exports (verifies HMAC manifests first)
python scripts\run_import.py

# 2. Export the Registrar clearance report (masked IDs by default)
python scripts\export_report.py --format csv
python scripts\export_report.py --format json
python scripts\export_report.py --format xml

# 3. Run the data-integration tests (no extra installs needed)
python -m unittest discover tests

# Restore starter exports into drop_folder for another demo run
python scripts\restore_drop_folder.py
```

Expected starter results: Library 25 accepted / 4 rejected, Accounting 40 accepted / 2 rejected. Rejects are logged in the DB (`import_rejects`) and the timestamped file under `logs/`; a daily HOLD summary is written to `logs/holds_summary_YYYYMMDD.json`. Processed files move to `archive/`. Daily scheduling on Windows: register `scripts\schedule_import.ps1` with Task Scheduler.

> Re-importing the same signed file into the same database is rejected as a replay (nonce already used). Restore with a fresh `data/clearance.db` for repeated demos.

## Run the Hub API locally

Windows PowerShell setup, `.env` configuration, first admin creation, Registrar mock, and Swagger instructions are in [docs/API_SETUP.md](docs/API_SETUP.md). The endpoint contract is in [docs/API_SPEC.md](docs/API_SPEC.md).

## Security (implemented)

Controls and demo checklist: [docs/SECURITY.md](docs/SECURITY.md).

```powershell
# Security + data-integration tests
.\.venv\Scripts\python.exe -m unittest discover tests
```

Required local secrets (see `.env.example`): `HUB_SECRET_KEY`, `HUB_SLIP_KEY`, `HUB_HMAC_KEY` / `STARTER_HMAC_KEY`.

## Remaining work

- Front-end/QA evidence and polish per `docs/FRONTEND_PLAN.md`.
