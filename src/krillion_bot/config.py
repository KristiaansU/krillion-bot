"""Settings read from environment variables (and a local .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import find_dotenv, load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    debug: bool
    cooldown_seconds: float
    full_scan_on_startup: bool
    database_path: str
    sync_cooldown_hours: float = 24


def _flag(name: str) -> bool:
    return os.environ.get(name, "false").strip().lower() in ("1", "true", "yes")


def load_config() -> Config:
    # Read .env from the folder the bot is started in (systemd: WorkingDirectory).
    # Values already set in the real environment win.
    load_dotenv(find_dotenv(usecwd=True))

    token = os.environ.get("DISCORD_TOKEN", "").strip()
    if not token:
        raise SystemExit("DISCORD_TOKEN is missing; copy .env.example to .env")

    return Config(
        token=token,
        debug=_flag("DEBUG"),
        cooldown_seconds=float(os.environ.get("COMMAND_COOLDOWN_SECONDS", "5")),
        full_scan_on_startup=_flag("FULL_SCAN_ON_STARTUP"),
        database_path=os.environ.get("DATABASE_PATH", "krillion.sqlite3"),
        sync_cooldown_hours=float(os.environ.get("SYNC_COOLDOWN_HOURS", "24")),
    )
