# DNSC e-Clearance Hub (Track A)

**Status:** Data import workflows, the Hub API, and a plain HTML/CSS/JavaScript frontend are in the project. FastAPI serves the frontend and API from the same local origin.

Group project for IT312. Planned stack: **Python + FastAPI + SQLite** and a **plain HTML/CSS/JS** client (no Vite/React). The data-integration importer itself uses only the Python standard library.

## Folder map

| Path | Purpose |
|------|---------|
| `app/` | Future Hub backend package |
| `app/api/` | Reserved for route modules; current FastAPI entry point is `app/main.py` |
| `app/clients/` | Registrar + Nager.Date clients |
| `app/importers/` | Library XML + Accounting CSV adapters |
| `app/security/` | Authentication, role checks, HMAC, slips, masking |
| `app/services/` | Future clearance computation |
| `client/` | Plain HTML/CSS/JS frontend served by FastAPI (no Vite) |
| `scripts/` | Future import / seed / schedule helpers |
| `tests/` | Future test cases (20+) |
| `docs/` | API + data mapping specs (Week 15) |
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

## Remaining work

- Complete slip, audit, and other security workflows assigned to the Security Engineer.
- Build the plain HTML/CSS/JS client and QA evidence per `docs/FRONTEND_PLAN.md`.
