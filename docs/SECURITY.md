# Security Engineer deliverable (R11–R16)

This document is the Security role hand-off for Track A. Implementation lives under `app/security/` and is wired into the Hub API and importer.

## Ownership map

| Req | Control | Module / wiring |
|-----|---------|-----------------|
| R11 | Allow-list validation; parameterized SQL | `app/security/validation.py`; importer `require_student_id`; FastAPI/Pydantic models; all DB access uses `?` placeholders |
| R12 | Salted passwords (bcrypt) + expiring JWT + server sessions | `passwords.py`, `auth.py`; `HUB_SECRET_KEY`, `HUB_TOKEN_EXPIRE_HOURS` |
| R13 | Role + office checks | `require_roles(...)`; staff may only act for their assigned office |
| R14 | HMAC-signed import manifests | `hmac_manifest.py` → `importers/manifest.py`; `HUB_HMAC_KEY` / `STARTER_HMAC_KEY` |
| R15 | Signed clearance slips | `slips.py` — HMAC-SHA256 with `HUB_SLIP_KEY`; only `sha256(code)` stored |
| R16 | Masked IDs + audit trail | `masking.py` in reports; `audit.py` / `audit_events` table |

## Secrets (local `.env` only)

| Variable | Purpose |
|----------|---------|
| `HUB_SECRET_KEY` | JWT signing (≥ 32 chars, unique) |
| `HUB_SLIP_KEY` | Slip HMAC signing (≥ 16 chars, unique) |
| `HUB_HMAC_KEY` | Import manifests produced by the Hub |
| `STARTER_HMAC_KEY` | Demo key for starter-kit signed files |
| `HUB_TOKEN_EXPIRE_HOURS` | Access-token lifetime (default 12) |
| `HUB_SLIP_EXPIRE_HOURS` | Slip lifetime (default 72) |
| `REGISTRAR_API_KEY` | Shared with the Registrar mock |

Never commit `.env`. Placeholders only belong in `.env.example`.

## Slip format (R15)

```
student_id.expires_unix.nonce.signature
```

`signature = HMAC-SHA256(HUB_SLIP_KEY, "student_id.expires_unix.nonce")` as hex.

Issue returns the full code once (for QR / display). Verify checks HMAC, embedded expiry, DB revocation row, and that clearance is still `CLEARED`. Raw codes are never written to SQLite or audit details.

## Password rules (R12)

- Minimum 10 characters, maximum 72 UTF-8 bytes (bcrypt limit).
- Stored only as bcrypt hashes (`gensalt` rounds=12).
- Password change revokes other active sessions for that user.

## Role matrix (R13)

| Role | Typical access |
|------|----------------|
| `student` | Own clearance, own slip issue, profile |
| `staff` | Own office clear/hold only |
| `admin` | Accounts, sync, rejects, audit, reports, all offices |

Missing/invalid/revoked bearer → **401**. Wrong role or wrong office → **403**.

## Import gate (R14)

Before any Library/Accounting row is read:

1. Manifest must exist beside the file.
2. Manifest HMAC must match.
3. File SHA-256 must match the manifest.
4. Manifest nonce must not have been used (replay rejected).

Tampered samples under `tamper_tests/` must fail this gate.

## Masking + audit (R16)

- Posted/exported Registrar reports mask IDs as `YYYY-***NN` by default (`mask_student_id`).
- Sensitive Hub actions write to `audit_events` (login, account changes, office actions, slip issue). Audit rows never include raw passwords or slip codes.

## How to test

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```

Security-focused cases live in `tests/test_security.py` (passwords, validation/SQLi-shaped IDs, HMAC slips, tampered manifests, masking, role/token API checks).

## Demo checklist for the Security member

1. Show `.env` keys present (blur values in screenshots).
2. Login as student / staff / admin; show 403 when staff hits another office or admin-only route.
3. Import a clean signed file, then the tampered file — only the clean file loads.
4. Issue a slip for a CLEARED student; verify; flip one bit of the code and show reject.
5. Export a report and show masked student IDs.
6. Open `/api/v1/admin/audit` (admin) and show recent actions.
