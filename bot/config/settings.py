"""Environment-backed runtime settings."""

from __future__ import annotations

import os


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Required environment variable is missing: {name}")
    return value


def optional_int_env(name: str) -> int | None:
    value = os.getenv(name)
    return int(value) if value else None


def mysql_dsn() -> str:
    """Return the preferred explicit DSN without hiding fallback candidates."""
    return os.getenv("MYSQL_DSN") or os.getenv("MYSQL_URL") or ""


def mysql_dsn_candidates() -> list[str]:
    """Build usable candidates from local DSN and Railway variable styles."""
    candidates: list[str] = []
    for name in ("MYSQL_DSN", "MYSQL_URL"):
        value = os.getenv(name)
        if value and value not in candidates:
            candidates.append(value)
    host = os.getenv("MYSQLHOST")
    port = os.getenv("MYSQLPORT", "3306")
    user = os.getenv("MYSQLUSER")
    password = os.getenv("MYSQLPASSWORD")
    database = os.getenv("MYSQLDATABASE")
    if host and user and password and database:
        candidates.append(f"mysql://{user}:{password}@{host}:{port}/{database}")
    return candidates
