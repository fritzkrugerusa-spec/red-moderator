"""Stable contracts for the first moderation command set."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandContract:
    name: str
    description: str
    minimum_role: str
    requires_reason: bool = False


COMMANDS = (
    CommandContract("warn", "Выдать бессрочное предупреждение", "junior_moderator", True),
    CommandContract("mute", "Выдать временную роль Muted", "junior_moderator", True),
    CommandContract("unmute", "Снять активную роль Muted", "junior_moderator"),
    CommandContract("ban", "Выдать временный бан в днях", "moderator", True),
    CommandContract("unban", "Снять бан по ID или username", "moderator"),
    CommandContract("user", "Показать Discord- и модерационные данные", "junior_moderator"),
    CommandContract("clear_one", "Удалить выбранное сообщение пользователя", "junior_moderator"),
    CommandContract("clear_massive", "Удалить до 100 сообщений", "senior_moderator"),
    CommandContract("setnick", "Изменить ник пользователя", "junior_moderator"),
    CommandContract("sync", "Синхронизировать текущий сервер", "chief_moderators_curator"),
    CommandContract("sync_all", "Синхронизировать все серверы", "chief_moderators_curator"),
    CommandContract("delete_role", "Удалить роль по Discord ID", "chief_moderators_curator"),
    CommandContract("aban", "Выдать глобальную роль блокировки", "deputy_chief_moderator"),
    CommandContract("unaban", "Снять глобальную роль блокировки", "deputy_chief_moderator"),
    CommandContract("gban", "Глобально выдать блокировку", "chief_moderators_curator"),
    CommandContract("gunban", "Глобально снять блокировку", "chief_moderators_curator"),
    CommandContract("clear_member", "Удалить сообщения пользователя", "senior_moderator"),
    CommandContract("backfill_roles", "Восстановить пользовательские роли", "deputy_head_moderators"),
    CommandContract("changenorma", "Изменить норматив", "chief_moderators_curator"),
    CommandContract("editfaq", "Опубликовать FAQ", "chief_moderators_curator"),
    CommandContract("givecoins", "Выдать игровые монеты", "moderation_curator"),
    CommandContract("gender", "Изменить профиль обращения", "junior_moderator"),
    CommandContract("mod_lock", "Заблокировать модератора", "chief_moderator"),
    CommandContract("mod_unlock", "Разблокировать модератора", "chief_moderator"),
    CommandContract("modstats", "Статистика модератора", "senior_moderator"),
    CommandContract("post_set", "Назначить Discord модератора", "chief_moderators_curator"),
    CommandContract("post_remove", "Снять Discord модератора", "chief_moderators_curator"),
    CommandContract("post_gset", "Глобально назначить Discord модератора", "deputy_head_moderators"),
    CommandContract("post_gremove", "Глобально снять Discord модератора", "deputy_head_moderators"),
    CommandContract("private_ban", "Ограничить приватные комнаты", "moderation_curator"),
    CommandContract("private_unban", "Разрешить приватные комнаты", "moderation_curator"),
    CommandContract("private_gban", "Глобально ограничить приватные комнаты", "chief_moderators_curator"),
    CommandContract("private_gunban", "Глобально разрешить приватные комнаты", "chief_moderators_curator"),
    CommandContract("private_change", "Изменить приватный канал", "moderation_curator"),
    CommandContract("private_owner", "Показать владельца приватного канала", "moderation_curator"),
    CommandContract("punish", "Универсальное наказание", "moderator"),
    CommandContract("rmute", "Заблокировать жалобы", "senior_moderator"),
    CommandContract("unrmute", "Разблокировать жалобы", "senior_moderator"),
    CommandContract("unwarn", "Удалить предупреждение", "moderation_curator"),
    CommandContract("sync_player", "Синхронизировать игрока", "deputy_head_moderators"),
    CommandContract("link", "Привязать игровой аккаунт", "deputy_head_moderators"),
    CommandContract("unlink", "Отвязать игровой аккаунт", "deputy_head_moderators"),
)
