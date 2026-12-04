"""HTTP client for the read-only Registrar mock API (R5)."""

from __future__ import annotations

from typing import Any

import httpx


class RegistrarAPIError(RuntimeError):
    """A timeout, HTTP failure, or invalid response from the Registrar."""


def fetch_students(base_url: str, api_key: str, timeout: float = 5.0) -> list[dict[str, Any]]:
    if not api_key:
        raise RegistrarAPIError("REGISTRAR_API_KEY is not configured")

    headers = {"X-API-Key": api_key}
    students: list[dict[str, Any]] = []
    page = 1
    try:
        with httpx.Client(timeout=timeout) as client:
            while True:
                response = client.get(
                    f"{base_url.rstrip('/')}/api/v1/students",
                    params={"page": page, "size": 20},
                    headers=headers,
                )
                response.raise_for_status()
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise RegistrarAPIError("Registrar returned invalid JSON") from exc
                if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
                    raise RegistrarAPIError("Registrar response is missing the student data list")
                if not all(isinstance(item, dict) for item in payload["data"]):
                    raise RegistrarAPIError("Registrar returned a malformed student record")
                students.extend(payload["data"])
                if not payload.get("has_next", False):
                    return students
                page += 1
    except httpx.TimeoutException as exc:
        raise RegistrarAPIError("Registrar request timed out") from exc
    except httpx.HTTPStatusError as exc:
        raise RegistrarAPIError(f"Registrar returned HTTP {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        raise RegistrarAPIError("Registrar API is unreachable") from exc
