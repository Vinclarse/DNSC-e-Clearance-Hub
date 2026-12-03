"""Minimal settings for the data-integration importer.

Standard library only — the importer must run without any web stack.
Reads a local .env file when present; real environment variables win.
"""

from __future__ import annotations

import os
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


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
