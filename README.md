# DNSC e-Clearance Hub (Track A)

**Status:** folder structure only — no application code yet.

Group project for IT312. Planned stack: **Python + FastAPI + SQLite** and a **plain HTML/CSS/JS** client (no Vite/React).

## Folder map

| Path | Purpose |
|------|---------|
| `app/` | Future Hub backend package |
| `app/api/` | Future Hub REST routes |
| `app/clients/` | Future Registrar + Nager.Date clients |
| `app/importers/` | Future Library XML + Accounting CSV adapters |
| `app/security/` | Future auth, HMAC, slips, masking |
| `app/services/` | Future clearance computation |
| `client/` | Future plain web/PWA UI (no Vite) |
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

## Next steps (when the team starts building)

1. Create a Python 3.12 venv and install from `requirements.txt`
2. Copy `.env.example` → `.env` and set team keys
3. Assign roles and implement per the Track A plan document
