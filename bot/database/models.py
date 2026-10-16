"""Persistence models shared by database adapters."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class WarningRecord:
    action_id: str
    guild_id: int
    moderator_id: int
    user_id: int
    reason: str
    created_at: datetime


@dataclass(frozen=True)
class PunishmentRecord:
    action_id: str
    guild_id: int
    moderator_id: int
    user_id: int
    kind: str
    reason: str
    expires_at: datetime
    active: bool = True
