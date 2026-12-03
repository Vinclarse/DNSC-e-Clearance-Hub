"""Automation entrypoint (R1): process the drop folder once.

Usage:
    python scripts/run_import.py              # starter-kit signed files
    python scripts/run_import.py --team-key   # files signed with HUB_HMAC_KEY
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.importers.runner import run_import


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the e-Clearance Hub drop-folder import")
    parser.add_argument("--team-key", action="store_true",
                        help="Verify manifests with HUB_HMAC_KEY instead of STARTER_HMAC_KEY")
    args = parser.parse_args()
    print(json.dumps(run_import(use_starter_key=not args.team_key), indent=2))


if __name__ == "__main__":
    main()
