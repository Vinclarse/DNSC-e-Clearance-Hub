"""Copy sample_data exports back into drop_folder for another import run.

Note: a restored file keeps its original manifest nonce, so re-importing
it after a successful run is (correctly) rejected as a replay. Clear the
used_nonces table / use a fresh database when re-running demos.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, DST = ROOT / "sample_data", ROOT / "drop_folder"


def main() -> None:
    if not SRC.exists():
        sys.exit("sample_data/ is missing")
    DST.mkdir(parents=True, exist_ok=True)
    for path in sorted(SRC.iterdir()):
        if path.is_file() and path.name != ".gitkeep":
            shutil.copy2(path, DST / path.name)
            print("restored", path.name)


if __name__ == "__main__":
    main()
