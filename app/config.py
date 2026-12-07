"""Minimal settings for the data-integration importer.

Standard library only — the importer must run without any web stack.
Reads a local .env file when present; real environment variables win.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _path_setting(name: str, default: str) -> Path:
    raw = os.environ.get(name, default)
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


class Settings:
    @property
    def db_path(self) -> Path:
        return _path_setting("DATABASE_PATH", "data/clearance.db")

    @property
    def drop_path(self) -> Path:
        return _path_setting("DROP_FOLDER", "drop_folder")

    @property
    def archive_path(self) -> Path:
        return _path_setting("ARCHIVE_FOLDER", "archive")

    @property
    def log_path(self) -> Path:
        return _path_setting("LOG_FOLDER", "logs")

    @property
    def registrar_json(self) -> Path:
        return ROOT / "registrar_students.json"

    @property
    def starter_hmac_key(self) -> str:
        return os.environ.get("STARTER_HMAC_KEY", "it312-starter-demo-key-change-me")

    @property
    def hub_hmac_key(self) -> str:
        return os.environ.get("HUB_HMAC_KEY", "")

    @property
    def hub_secret_key(self) -> str:
        return os.environ.get("HUB_SECRET_KEY", "")

    @property
    def hub_slip_key(self) -> str:
        return os.environ.get("HUB_SLIP_KEY", "")

    @property
    def token_expire_hours(self) -> int:
        return int(os.environ.get("HUB_TOKEN_EXPIRE_HOURS", "12"))

    @property
    def slip_expire_minutes(self) -> int:
        hours = int(os.environ.get("HUB_SLIP_EXPIRE_HOURS", "72"))
        if hours < 1:
            raise ValueError("HUB_SLIP_EXPIRE_HOURS must be at least 1")
        return hours * 60

    @property
    def registrar_base_url(self) -> str:
        return os.environ.get("REGISTRAR_BASE_URL", "http://127.0.0.1:8001").rstrip("/")

    @property
    def registrar_api_key(self) -> str:
        return os.environ.get("REGISTRAR_API_KEY", "")

    @property
    def nager_date_url(self) -> str:
        return os.environ.get("NAGER_DATE_URL", "https://date.nager.at/api/v3/PublicHolidays")

    @property
    def deadline_working_days(self) -> int:
        return int(os.environ.get("DEADLINE_WORKING_DAYS", "10"))

    @property
    def deadline_from_date(self) -> date:
        raw = os.environ.get("DEADLINE_FROM_DATE", "").strip()
        return date.fromisoformat(raw) if raw else date.today()


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
