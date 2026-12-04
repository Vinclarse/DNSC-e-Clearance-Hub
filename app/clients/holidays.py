"""Nager.Date client and Philippine working-day deadline calculation (R6)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import httpx


class HolidayAPIError(RuntimeError):
    """The public holiday service failed or returned malformed data."""


def fetch_ph_holidays(base_url: str, year: int, timeout: float = 5.0) -> list[dict[str, Any]]:
    url = f"{base_url.rstrip('/')}/{year}/PH"
    try:
        response = httpx.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise HolidayAPIError("Holiday service request timed out") from exc
    except httpx.HTTPStatusError as exc:
        raise HolidayAPIError(f"Holiday service returned HTTP {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        raise HolidayAPIError("Holiday service is unreachable") from exc
    except ValueError as exc:
        raise HolidayAPIError("Holiday service returned invalid JSON") from exc

    if not isinstance(payload, list):
        raise HolidayAPIError("Holiday service response must be a JSON list")
    holidays = []
    for item in payload:
        if not isinstance(item, dict) or not isinstance(item.get("date"), str):
            raise HolidayAPIError("Holiday service returned a malformed holiday")
        try:
            date.fromisoformat(item["date"])
        except ValueError as exc:
            raise HolidayAPIError("Holiday service returned an invalid holiday date") from exc
        holidays.append(item)
    return holidays


def calculate_deadline(start: date, working_days: int, holidays: list[dict[str, Any]]) -> tuple[date, list[dict[str, str]]]:
    if working_days < 1 or working_days > 366:
        raise ValueError("working_days must be between 1 and 366")
    holiday_by_date = {item["date"]: item.get("localName", item.get("name", "Public holiday")) for item in holidays}
    skipped: list[dict[str, str]] = []
    current = start
    counted = 0
    while counted < working_days:
        current += timedelta(days=1)
        if current.weekday() >= 5:
            skipped.append({"date": current.isoformat(), "reason": "Weekend"})
        elif current.isoformat() in holiday_by_date:
            skipped.append({"date": current.isoformat(), "reason": holiday_by_date[current.isoformat()]})
        else:
            counted += 1
    return current, skipped
