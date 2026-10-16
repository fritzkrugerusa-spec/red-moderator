"""Red embed payloads used by public responses and action logs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

RED = 0xFF0000


@dataclass(frozen=True)
class EmbedPayload:
    title: str
    description: str
    color: int = RED
    fields: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    timestamp: datetime | None = None


def public_action(action: str, moderator: str, target: str, reason: str, duration: str | None = None) -> EmbedPayload:
    details = f"Модератор {moderator} выполнил действие **{action}** для пользователя {target}."
    if duration:
        details += f"\nСрок: **{duration}**"
    details += f"\nПричина: {reason}"
    return EmbedPayload(title=f"{action.capitalize()} выполнен", description=details)


def action_log(action: str, moderator_id: int, target_id: int, reason: str, action_id: str, duration: str | None = None) -> EmbedPayload:
    fields = [("Модератор ID", str(moderator_id)), ("Пользователь ID", str(target_id)), ("Причина", reason), ("ID действия", action_id)]
    if duration:
        fields.insert(2, ("Срок", duration))
    return EmbedPayload(title=f"Лог: {action}", description="Полная запись действия модератора.", fields=tuple(fields))
