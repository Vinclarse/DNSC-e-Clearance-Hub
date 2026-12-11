# G.1 Test Execution Record — fill values

| Field | Record |
|---|---|
| Test date(s) | 2026-12-11 |
| Tester(s) | *(your name)* — Hub group: Embodo, Gaan, Pamlian, Piamonte, Ramos |
| Application version / commit | Working tree after Accounting manifest re-sign (base `0af0075`); commit after you push the fix |
| Operating system / Python version | Windows 11 Pro / Python 3.12.13 |
| Database reset / test data | Fresh temp SQLite per probe/unittest; starter `sample_data` + `tamper_tests` |
| Overall result | PASS — T-01–T-16 passed after BUG-01 fix |
| Evidence location | `docs/evidence/g1-2026-12-11/` |

Artifacts in this folder:
- `unittest-output.txt` (before fix: 3 errors)
- `unittest-output-after-fix.txt` (36/36 OK)
- `t01-t16-results.json`
- `actual-results.md`
- `probe_t_cases.py`
