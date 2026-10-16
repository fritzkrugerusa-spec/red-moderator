"""Moderation use cases independent from Discord interaction plumbing."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from bot.database.models import PunishmentRecord, WarningRecord
from bot.database.protocols import ModerationRepository


class ModerationService:
    def __init__(self, repository: ModerationRepository) -> None:
        self.repository = repository

    def warn(self, guild_id: int, moderator_id: int, user_id: int, reason: str) -> WarningRecord:
        record = WarningRecord(str(uuid4()), guild_id, moderator_id, user_id, reason.strip(), datetime.now(timezone.utc))
        self.repository.add_warning(record)
        return record

    def create_punishment(self, guild_id: int, moderator_id: int, user_id: int, kind: str, reason: str, expires_at: datetime) -> PunishmentRecord:
        record = PunishmentRecord(str(uuid4()), guild_id, moderator_id, user_id, kind, reason.strip(), expires_at)
        self.repository.upsert_punishment(record)
        return record

    def user_history(self, guild_id: int, user_id: int, now: datetime):
        punishments = [item for item in self.repository.list_active_punishments(now) if item.guild_id == guild_id and item.user_id == user_id]
        return self.repository.list_warnings(guild_id, user_id), punishments
