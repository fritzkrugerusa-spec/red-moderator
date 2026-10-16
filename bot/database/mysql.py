"""Synchronous MySQL adapter used behind the repository boundary."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from urllib.parse import unquote, urlparse

import pymysql

from bot.database.models import PunishmentRecord, WarningRecord


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _datetime(value: str | datetime) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


class MySQLRepository:
    def __init__(self, dsn: str) -> None:
        parsed = urlparse(dsn)
        if parsed.scheme != "mysql" or not parsed.hostname or not parsed.username or not parsed.path:
            raise ValueError("MYSQL_DSN must be a mysql:// URL")
        self.connection = pymysql.connect(
            host=parsed.hostname,
            port=parsed.port or 3306,
            user=unquote(parsed.username),
            password=unquote(parsed.password or ""),
            database=parsed.path.lstrip("/"),
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=5,
        )
        self._create_schema()

    def _create_schema(self) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS moderation_warnings (
                    action_id VARCHAR(64) PRIMARY KEY,
                    guild_id BIGINT NOT NULL,
                    moderator_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at VARCHAR(64) NOT NULL,
                    INDEX idx_warning_user (guild_id, user_id, created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS moderation_punishments (
                    action_id VARCHAR(64) PRIMARY KEY,
                    guild_id BIGINT NOT NULL,
                    moderator_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    kind VARCHAR(32) NOT NULL,
                    reason TEXT NOT NULL,
                    expires_at VARCHAR(64) NOT NULL,
                    active BOOLEAN NOT NULL DEFAULT TRUE,
                    INDEX idx_punishment_active (guild_id, user_id, active, expires_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

    def add_warning(self, record: WarningRecord) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute("INSERT INTO moderation_warnings (action_id, guild_id, moderator_id, user_id, reason, created_at) VALUES (%s, %s, %s, %s, %s, %s)", (record.action_id, record.guild_id, record.moderator_id, record.user_id, record.reason, _iso(record.created_at)))

    def list_warnings(self, guild_id: int, user_id: int) -> Sequence[WarningRecord]:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT action_id, guild_id, moderator_id, user_id, reason, created_at FROM moderation_warnings WHERE guild_id = %s AND user_id = %s ORDER BY created_at", (guild_id, user_id))
            rows = cursor.fetchall()
        return [WarningRecord(row[0], row[1], row[2], row[3], row[4], _datetime(row[5])) for row in rows]

    def remove_warning(self, guild_id: int, user_id: int, action_id: str) -> bool:
        with self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM moderation_warnings WHERE guild_id = %s AND user_id = %s AND action_id = %s", (guild_id, user_id, action_id))
            return cursor.rowcount > 0

    def upsert_punishment(self, record: PunishmentRecord) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO moderation_punishments (action_id, guild_id, moderator_id, user_id, kind, reason, expires_at, active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE active = VALUES(active), expires_at = VALUES(expires_at)
            """, (record.action_id, record.guild_id, record.moderator_id, record.user_id, record.kind, record.reason, _iso(record.expires_at), record.active))

    def list_active_punishments(self, now: datetime) -> Sequence[PunishmentRecord]:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT action_id, guild_id, moderator_id, user_id, kind, reason, expires_at, active FROM moderation_punishments WHERE active = TRUE AND expires_at > %s ORDER BY expires_at", (_iso(now),))
            rows = cursor.fetchall()
        return [PunishmentRecord(row[0], row[1], row[2], row[3], row[4], row[5], _datetime(row[6]), bool(row[7])) for row in rows]

    def close(self) -> None:
        self.connection.close()
