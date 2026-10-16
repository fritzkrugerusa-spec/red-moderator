"""Repository contracts; Discord commands depend on these, not SQL details."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from bot.database.models import PunishmentRecord, WarningRecord


class ModerationRepository(Protocol):
    def add_warning(self, record: WarningRecord) -> None: ...

    def list_warnings(self, guild_id: int, user_id: int) -> Sequence[WarningRecord]: ...

    def remove_warning(self, guild_id: int, user_id: int, action_id: str) -> bool: ...

    def upsert_punishment(self, record: PunishmentRecord) -> None: ...

    def list_active_punishments(self, now: datetime) -> Sequence[PunishmentRecord]: ...
