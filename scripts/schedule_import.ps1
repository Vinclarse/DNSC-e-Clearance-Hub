# R2 scheduling helper (Windows Task Scheduler).
#
# Register a daily 22:00 run (adjust path/time as needed):
#   schtasks /Create /SC DAILY /TN "DNSC-eClearance-Import" /ST 22:00 /TR "powershell -ExecutionPolicy Bypass -File C:\path\to\e-clearance-hub\scripts\schedule_import.ps1"
#
# Each run writes logs\import_<timestamp>.log and logs\holds_summary_<date>.json

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (Test-Path "$Root\.venv\Scripts\python.exe") {
    & "$Root\.venv\Scripts\python.exe" "$Root\scripts\run_import.py"
} else {
    python "$Root\scripts\run_import.py"
}
exit $LASTEXITCODE
