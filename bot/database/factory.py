"""Primary MySQL / fallback SQLite repository construction."""

from __future__ import annotations

import logging
import os
import re

from bot.config.settings import mysql_dsn_candidates
from bot.database.mysql import MySQLRepository
from bot.database.sqlite import SQLiteRepository

LOGGER = logging.getLogger(__name__)
_RAILWAY_VAR = re.compile(r"\$\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")


def resolve_dsn_template(value: str) -> str:
    return _RAILWAY_VAR.sub(lambda match: os.getenv(match.group(1), match.group(0)), value)


def build_repository():
    fallback = SQLiteRepository(os.getenv("SQLITE_PATH", "./data/fallback.sqlite3"))
    configured_candidates = mysql_dsn_candidates()
    if not configured_candidates:
        LOGGER.warning("MYSQL_DSN/MYSQL_URL is missing; using SQLite fallback")
        return fallback
    for configured in configured_candidates:
        resolved = resolve_dsn_template(configured)
        if "${{" in resolved or "}}" in resolved:
            LOGGER.warning("Skipping unresolved MySQL candidate")
            continue
        try:
            primary = MySQLRepository(resolved)
            LOGGER.info("MySQL primary repository connected")
            return primary
        except ValueError as error:
            LOGGER.warning("Skipping invalid MySQL candidate: %s", error)
        except Exception:
            LOGGER.warning("MySQL candidate unavailable; trying the next candidate")
    LOGGER.warning("No MySQL candidate connected; using SQLite fallback")
    return fallback
