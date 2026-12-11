# G.1 Actual results (2026-12-11)

Commit: `0af0075e942513054bbcec18269c70111da2c518`
Evidence: `docs/evidence/g1-2026-12-11/`

| Test ID | Actual result / status |
|---|---|
| T-01 | PASS – unittest discovery: 36 ran, 36 ok. See unittest-output-after-fix.txt |
| T-02 | PASS – signed Library OK; 25 accepted (expected 25) |
| T-03 | PASS – 4 anomalies rejected with reasons (expected 4) |
| T-04 | PASS – signed Accounting OK; 40 accepted (expected 40) |
| T-05 | PASS – 2 anomalies rejected with reasons (expected 2) |
| T-06 | PASS – whole file rejected (file altered after signing (hash mismatch): accounting_balances_2026-11-20.csv) |
| T-07 | PASS – replay rejected (replay detected: nonce already used (library_export_2026-11-20.xml)) |
| T-08 | PASS – HTTP 401; no token issued |
| T-09 | PASS – HTTP 401 |
| T-10 | PASS – HTTP 403; action denied |
| T-11 | PASS – /students/me/clearance HTTP 200; student_id=2026-29417 |
| T-12 | PASS – slip denied HTTP 409 |
| T-13 | PASS – issue 201; verify valid=True |
| T-14 | PASS – tampered code invalid=True |
| T-15 | PASS – CSV/JSON/XML available; IDs masked by default ({'csv': True, 'json': True, 'xml': True}) |
| T-16 | PASS – audit HTTP 200; events recorded; no raw password detected |
