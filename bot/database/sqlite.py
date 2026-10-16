"""SQLite fallback repository using parameterized SQL."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from bot.database.models import PunishmentRecord, WarningRecord


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


class SQLiteRepository:
    def __init__(self, path: str = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS warnings (
                action_id TEXT PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS punishments (
                action_id TEXT PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                reason TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            );
            """
        )
        self.connection.commit()

    def add_warning(self, record: WarningRecord) -> None:
        self.connection.execute(
            "INSERT INTO warnings (action_id, guild_id, moderator_id, user_id, reason, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (record.action_id, record.guild_id, record.moderator_id, record.user_id, record.reason, _iso(record.created_at)),
        )
        self.connection.commit()

    def list_warnings(self, guild_id: int, user_id: int) -> Sequence[WarningRecord]:
        rows = self.connection.execute(
            "SELECT action_id, guild_id, moderator_id, user_id, reason, created_at FROM warnings WHERE guild_id = ? AND user_id = ? ORDER BY created_at",
            (guild_id, user_id),
        ).fetchall()
        return [WarningRecord(row["action_id"], row["guild_id"], row["moderator_id"], row["user_id"], row["reason"], _datetime(row["created_at"])) for row in rows]

    def remove_warning(self, guild_id: int, user_id: int, action_id: str) -> bool:
        cursor = self.connection.execute("DELETE FROM warnings WHERE guild_id = ? AND user_id = ? AND action_id = ?", (guild_id, user_id, action_id))
        self.connection.commit()
        return cursor.rowcount > 0

    def upsert_punishment(self, record: PunishmentRecord) -> None:
        self.connection.execute(
            """
            INSERT INTO punishments (action_id, guild_id, moderator_id, user_id, kind, reason, expires_at, active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(action_id) DO UPDATE SET active = excluded.active, expires_at = excluded.expires_at
            """,
            (record.action_id, record.guild_id, record.moderator_id, record.user_id, record.kind, record.reason, _iso(record.expires_at), int(record.active)),
        )
        self.connection.commit()

    def list_active_punishments(self, now: datetime) -> Sequence[PunishmentRecord]:
        rows = self.connection.execute(
            "SELECT action_id, guild_id, moderator_id, user_id, kind, reason, expires_at, active FROM punishments WHERE active = 1 AND expires_at > ? ORDER BY expires_at",
            (_iso(now),),
        ).fetchall()
        return [PunishmentRecord(row["action_id"], row["guild_id"], row["moderator_id"], row["user_id"], row["kind"], row["reason"], _datetime(row["expires_at"]), bool(row["active"])) for row in rows]

    def close(self) -> None:
        self.connection.close()
