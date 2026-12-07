"""Security-owned HMAC manifest gate (R14).

Thin re-export of the importer verifier so Security documentation and tests
have a stable import path. The canonical algorithm lives with the importer
so Data Integration can run without FastAPI.
"""

from __future__ import annotations

from app.importers.manifest import canonical_body, verify_manifest_file

__all__ = ["canonical_body", "verify_manifest_file"]
