# Data Mapping Specification (R9)

**Owner:** Data Integration Engineer  
**Sources:** Registrar JSON (masterlist), Library XML, Accounting CSV  
**Target:** One common clearance schema in SQLite  
**Rule:** Registrar is the master record. Library and Accounting records that cannot be matched to a Registrar `student_id` are rejected and logged.

Reject logging: every rejected row is saved to `import_rejects` with `source`, `file_name`, `row_ref`, `reason`, and `raw_data`, and also appears in the automation log.

---

## 1. Common clearance schema

| Table | Meaning |
|-------|---------|
| `students` | Registrar masterlist loaded from JSON |
| `library_status` | One mapped Library record per student |
| `accounting_status` | One mapped Accounting record per student |
| `student_affairs_status` | Default/manual Student Affairs status (owned by staff workflow later) |
| `import_rejects` | Reject log for XML/CSV/file-level failures |
| `import_runs` | Automation run metadata |
| `used_nonces` | Manifest replay protection |

Per-office clearance rule:

| Office | CLEARED when | HOLD when |
|--------|--------------|-----------|
| Library | `unreturned_books = 0` and `unpaid_fines <= 0` | Books > 0 or fines > 0, or no record imported yet |
| Accounting | `balance <= 0` | Balance > 0, or no record imported yet |
| Student Affairs | Staff marks OK (default CLEARED on first load) | Staff hold later in Hub workflow |
| Registrar (derived) | Registrar `status != LOA` | Student is on LOA (documented policy) |
| **Overall** | All offices CLEARED | Any office HOLD |

---

## 2. Registrar JSON -> `students`

Loaded from `registrar_students.json` locally now; API Developer will later feed the same loader from the Registrar REST API (R5).

| Source field | Target field | Transformation | Reject condition |
|--------------|--------------|----------------|------------------|
| `student_id` | `student_id` | Trim; must match `YYYY-NNNNN` | Missing or malformed ID |
| `last_name` | `last_name` | Trim | Missing/empty |
| `first_name` | `first_name` | Trim | Missing/empty |
| `middle_initial` | `middle_initial` | Trim or NULL | — |
| `program_code` | `program_code` | Trim (Registrar codes: AGRI, CRIM, EDMATH, IS, IT) | Missing/empty |
| `program_name` | `program_name` | Trim | Missing/empty |
| `year_level` | `year_level` | Integer | Non-integer or < 1 |
| `email` | `email` | Trim, lower-case | Missing/empty |
| `status` | `status` | Trim, upper-case (`ENROLLED`, `LOA`) | Missing/empty or value outside the allowed set |

**LOA policy:** A student with `status = LOA` receives Registrar-office HOLD (“Student on Leave of Absence”) until re-enrollment. This must also be stated in the solution design document.

---

## 3. Library XML -> `library_status`

File: `library_export_YYYY-MM-DD.xml` inside `drop_folder/`, with matching signed manifest.

| Source field | Target field | Transformation | Reject condition |
|--------------|--------------|----------------|------------------|
| `@card` | `card` | Trim | — (may be empty) |
| `name` | *(validated only)* | Must match `LAST, First M.` (upper-case surname, comma, given name, optional middle initial) | Not in format, e.g. `PASCUAL Ramil` |
| `studentNo` | `student_id` | Trim | Not `YYYY-NNNNN`; not in Registrar masterlist |
| `program` | *(validated only)* | Trim. Library-local codes (BSA, BSED-MATH, BSCRIM, BSIT, BSIS, BSHM) are **not** matched against Registrar program codes | Empty |
| `yearLevel` | *(validated only)* | Integer | Non-integer |
| `email` | *(validated only)* | Trim | — |
| `lastBorrowed` | `last_borrowed` | `MM/DD/YYYY` -> ISO `YYYY-MM-DD`; empty -> NULL | Impossible calendar date, e.g. `31/09/2026` |
| `unreturnedBooks` | `unreturned_books` | Integer | Missing or non-integer |
| `unpaidFines` | `unpaid_fines` | Decimal | Missing, non-numeric, or negative |
| *(duplicate check)* | — | One accepted record per `student_id` per file | Second record for same student in same file |
| *(derived)* | `status` / `hold_reason` | HOLD if books > 0 or fines > 0, else CLEARED | — |

### Deliberate starter anomalies (expected results)

| Card | Problem | Expected |
|------|---------|----------|
| LIB-0026 | Name not in format; student not in masterlist | REJECT |
| LIB-0027 | `2026-1234` malformed student number | REJECT |
| LIB-0028 | `31/09/2026` impossible date; BSHM; not in masterlist | REJECT |
| LIB-0029 | Negative fines `-5.00`; duplicate of LIB-0001 student | REJECT |
| All others | — | ACCEPT (25 accepted, 4 rejected of 29) |

---

## 4. Accounting CSV -> `accounting_status`

File: `accounting_balances_YYYY-MM-DD.csv` inside `drop_folder/`, with matching signed manifest.

| Source field | Target field | Transformation | Reject condition |
|--------------|--------------|----------------|------------------|
| `StudentNo` | `student_id` | Trim | Not `YYYY-NNNNN`; not in Registrar masterlist |
| `Name` | *(validated only)* | Trim | Empty |
| `Term` | `term` | Trim | Empty |
| `Assessed` | `assessed` | Remove thousands separators/quotes -> decimal | Empty or non-numeric |
| `Paid` | `paid` | Remove thousands separators/quotes -> decimal | Empty or non-numeric, e.g. `abc` |
| `Balance` | `balance` | Remove thousands separators/quotes -> decimal | Empty or non-numeric, e.g. `x` |
| `LastPaymentDate` | `last_payment_date` | ISO date kept as-is; empty -> NULL | Non-empty invalid date, e.g. `2026-13-01` |
| *(derived)* | `status` / `hold_reason` | HOLD if balance > 0, else CLEARED | — |

### Deliberate starter anomalies (expected results)

| Row | Problem | Expected |
|-----|---------|----------|
| Ghost student `2023-55555` | Not in Registrar masterlist | REJECT |
| Corrupted duplicate row (`Paid=abc`, `Balance=x`, `2026-13-01`) | Non-numeric amounts and invalid date | REJECT |
| Amounts like `"10,450.50"` | Thousands separators | ACCEPT after stripping commas |
| Empty `LastPaymentDate` with balance > 0 | No payment yet | ACCEPT, date NULL, HOLD |
| All others | — | ACCEPT (40 accepted, 2 rejected of 42) |

---

## 5. Signed file gate (before any record is read)

Implemented in `app/importers/manifest.py`; Security Engineer owns keys and threat model (R14), Data Integration wires the check into the importer.

1. Require `<file>.manifest.json` next to the export.
2. Recompute HMAC-SHA256 signature over manifest JSON without `signature` (keys sorted, separators `,` and `:`) and compare in constant time.
3. Recompute SHA-256 of file bytes and compare with `manifest.sha256`.
4. Reject replay: manifest `nonce` may be used only once (`used_nonces`).
5. If any check fails, reject the **whole file** — do not import partial records. The tamper-test file must fail here.

Starter files verify with `STARTER_HMAC_KEY` from `.env`. Team-signed files later use `HUB_HMAC_KEY`.

---

## 6. Report export mapping (R10)

`app/importers/reports.py` joins `students + library_status + accounting_status + student_affairs_status` and exports one row per student.

| Report field | Source |
|--------------|--------|
| `student_id` | Masked by default, e.g. `2026-***17` |
| `name` | `last_name, first_name middle_initial` |
| `program_code`, `year_level` | Registrar |
| `library`, `accounting`, `student_affairs`, `registrar` | Per-office status |
| `overall` | CLEARED only if all offices CLEARED |

Formats: **CSV, JSON, XML**. Masking can be disabled only for internal debugging (`--no-mask`), never for posted/public reports.

---

## 7. HOLD summary (R2)

After each automation run, `holds_summary_YYYYMMDD.json` is written under `logs/`:

- `library`: students on Library HOLD with reasons
- `accounting`: students on Accounting HOLD with reasons
- `student_affairs`: students on SA HOLD with reasons
- `registrar_loa`: students on LOA
- `counts`: totals per office
