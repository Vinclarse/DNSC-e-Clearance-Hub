"""Append-only audit event helper (R16)."""

from __future__ import annotations

import json
from typing import Any


def write_audit_event(
    conn,
    *,
    actor: dict,
    action: str,
    target_type: str,
    target_id: str | int | None,
    details: dict[str, Any] | None = None,
) -> None:
    """Record who did what. Never stores raw passwords or slip codes."""
    conn.execute(
        """INSERT INTO audit_events
           (actor_user_id, actor_username, action, target_type, target_id, details)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            actor["id"],
            actor["username"],
            action,
            target_type,
            None if target_id is None else str(target_id),
            json.dumps(details, separators=(",", ":")) if details else None,
        ),
    )
