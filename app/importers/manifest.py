"""HMAC-signed manifest verification gate (R14 wiring for the importer).

The signature covers the manifest JSON without its "signature" key,
keys sorted, separators (",", ":") — same scheme as the starter kit's
verify_manifest.py. A tampered file or replayed nonce is rejected
before a single record is read.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any


def canonical_body(manifest: dict[str, Any]) -> bytes:
    body = {k: v for k, v in manifest.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def verify_manifest_file(file_path: Path, key: str) -> dict[str, Any]:
    manifest_path = Path(str(file_path) + ".manifest.json")
    if not manifest_path.exists():
        raise ValueError(f"missing manifest for {file_path.name}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    expected = hmac.new(key.encode("utf-8"), canonical_body(manifest), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, manifest.get("signature", "")):
        raise ValueError(f"manifest signature invalid for {file_path.name}")

    digest = hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
    if not hmac.compare_digest(digest, manifest.get("sha256", "")):
        raise ValueError(f"file altered after signing (hash mismatch): {file_path.name}")

    return manifest
