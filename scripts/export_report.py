"""Registrar report export CLI (R10).

Usage:
    python scripts/export_report.py --format csv|json|xml [--no-mask] [--out FILE]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import get_db, init_db
from app.importers.reports import export_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the clearance report")
    parser.add_argument("--format", choices=["csv", "json", "xml"], default="json")
    parser.add_argument("--no-mask", action="store_true", help="Show full student IDs (internal use only)")
    parser.add_argument("--out", help="Write to this file instead of stdout")
    args = parser.parse_args()

    init_db()
    with get_db() as conn:
        _, body = export_report(conn, args.format, mask_ids=not args.no_mask)

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(body)


if __name__ == "__main__":
    main()
