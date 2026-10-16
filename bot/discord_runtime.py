"""Discord.py application-command layer.

This module is intentionally imported only when the Discord dependency is
installed. Command registration is explicit and is not performed on startup.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os

import discord
from discord import app_commands

from bot.config.punishment_roles import PUNISHMENT_ROLE_IDS
from bot.config.channels import LOG_CHANNEL_IDS
from bot.config.roles import MODERATION_ROLE_IDS
from bot.database.sqlite import SQLiteRepository
from bot.database.factory import build_repository
from bot.domain import parse_duration
from bot.moderation.hierarchy import can_target, highest_moderation_level, can_use_command
from bot.services.moderation_service import ModerationService
from bot.ui.embeds import EmbedPayload, action_log, public_action

ACTION_LOG_KEYS = {
    "предупреждение": "warn",
    "мут": "mute",
    "снятие мута": "unmute",
    "бан": "ban",
    "разбан": "unban",
    "удаление сообщения": "clear",
    "массовое удаление": "clear",
}


def _discord_embed(payload: EmbedPayload):
    embed = discord.Embed(title=payload.title, description=payload.description, color=payload.color, timestamp=payload.timestamp)
    for name, value in payload.fields:
        embed.add_field(name=name, value=value, inline=False)
    return embed


def _role_ids(guild_id: int) -> dict[str, int]:
    return MODERATION_ROLE_IDS.get(guild_id, {})


def _assert_moderator(interaction, command_name: str) -> int:
    role_ids = _role_ids(interaction.guild.id)
    member_role_ids = {role.id for role in interaction.user.roles}
    if not can_use_command(command_name, member_role_ids, role_ids):
        raise PermissionError("Недостаточно прав для этой команды.")
    return highest_moderation_level(member_role_ids, role_ids)


def _assert_target(actor_level: int, target, guild_id: int) -> None:
    target_level = highest_moderation_level({role.id for role in target.roles}, _role_ids(guild_id))
    if not can_target(actor_level, target_level):
        raise PermissionError("Нельзя применить действие к модератору равного или более высокого уровня.")


async def _send_error(interaction, message: str) -> None:
    await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Ошибка", message)), ephemeral=True)


def register_commands(bot, repository=None) -> None:
    """Register application commands on a discord.py Bot tree."""
    repo = repository or build_repository()
    service = ModerationService(repo)

    @bot.tree.command(name="warn", description="Выдать бессрочное предупреждение")
    @app_commands.guild_only()
    async def warn(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            actor_level = _assert_moderator(interaction, "warn")
            _assert_target(actor_level, target, interaction.guild.id)
            record = service.warn(interaction.guild.id, interaction.user.id, target.id, reason)
            await interaction.response.send_message(embed=_discord_embed(public_action("предупреждение", interaction.user.mention, target.mention, reason)))
            await _log_action(interaction, action_log("предупреждение", interaction.user.id, target.id, reason, record.action_id))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="mute", description="Выдать временный мут ролью")
    @app_commands.guild_only()
    async def mute(interaction: discord.Interaction, target: discord.Member, duration: str, reason: str) -> None:
        try:
            actor_level = _assert_moderator(interaction, "mute")
            _assert_target(actor_level, target, interaction.guild.id)
            parsed = parse_duration(duration)
            role_id = PUNISHMENT_ROLE_IDS.get(interaction.guild.id, {}).get("muted")
            if not role_id:
                raise ValueError("Для сервера не настроен ID роли Muted.")
            role = interaction.guild.get_role(role_id)
            if role is None:
                raise ValueError("Роль Muted не найдена на сервере.")
            await target.add_roles(role, reason=reason)
            expires_at = datetime.now(timezone.utc) + parsed.delta
            record = service.create_punishment(interaction.guild.id, interaction.user.id, target.id, "mute", reason, expires_at)
            await interaction.response.send_message(embed=_discord_embed(public_action("мут", interaction.user.mention, target.mention, reason, duration)))
            await _log_action(interaction, action_log("мут", interaction.user.id, target.id, reason, record.action_id, duration))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unmute", description="Снять роль Muted")
    @app_commands.guild_only()
    async def unmute(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            actor_level = _assert_moderator(interaction, "unmute")
            _assert_target(actor_level, target, interaction.guild.id)
            role_id = PUNISHMENT_ROLE_IDS.get(interaction.guild.id, {}).get("muted")
            role = interaction.guild.get_role(role_id) if role_id else None
            if role is None:
                raise ValueError("Для сервера не настроен ID роли Muted.")
            await target.remove_roles(role, reason=f"Снято модератором {interaction.user}")
            await interaction.response.send_message(embed=_discord_embed(public_action("снятие мута", interaction.user.mention, target.mention, "Мут снят вручную")))
            await _log_action(interaction, action_log("снятие мута", interaction.user.id, target.id, "Мут снят вручную", "manual-unmute"))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="ban", description="Выдать временный бан в днях")
    @app_commands.guild_only()
    async def ban(interaction: discord.Interaction, target: discord.Member, days: app_commands.Range[int, 1, 3650], reason: str) -> None:
        try:
            actor_level = _assert_moderator(interaction, "ban")
            _assert_target(actor_level, target, interaction.guild.id)
            expires_at = datetime.now(timezone.utc) + timedelta(days=days)
            await interaction.guild.ban(target, reason=reason)
            record = service.create_punishment(interaction.guild.id, interaction.user.id, target.id, "ban", reason, expires_at)
            await interaction.response.send_message(embed=_discord_embed(public_action("бан", interaction.user.mention, str(target), reason, f"{days} дн.")))
            await _log_action(interaction, action_log("бан", interaction.user.id, target.id, reason, record.action_id, f"{days} дн."))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unban", description="Снять бан по Discord ID")
    @app_commands.guild_only()
    async def unban(interaction: discord.Interaction, user_id: str) -> None:
        try:
            _assert_moderator(interaction, "unban")
            parsed_id = int(user_id)
            await interaction.guild.unban(discord.Object(id=parsed_id), reason=f"Снято модератором {interaction.user}")
            await interaction.response.send_message(embed=_discord_embed(public_action("разбан", interaction.user.mention, f"`{parsed_id}`", "Бан снят вручную")))
            await _log_action(interaction, action_log("разбан", interaction.user.id, parsed_id, "Бан снят вручную", "manual-unban"))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, "Укажите корректный Discord ID пользователя." if isinstance(error, ValueError) else str(error))
        except discord.NotFound:
            await _send_error(interaction, "Пользователь с таким ID не найден среди заблокированных.")

    @bot.tree.command(name="user", description="Показать Discord- и модерационные данные")
    @app_commands.guild_only()
    async def user_info(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            _assert_moderator(interaction, "user")
            warnings, punishments = service.user_history(interaction.guild.id, target.id, datetime.now(timezone.utc))
            fields = (("ID", str(target.id)), ("На сервере с", str(target.joined_at or "неизвестно")), ("Предупреждений", str(len(warnings))), ("Активных наказаний", str(len(punishments))))
            payload = EmbedPayload("Информация о пользователе", target.mention, fields=fields)
            await interaction.response.send_message(embed=_discord_embed(payload), ephemeral=True)
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="clear_one", description="Удалить сообщение по ID")
    @app_commands.guild_only()
    async def clear_one(interaction: discord.Interaction, message_id: str) -> None:
        try:
            _assert_moderator(interaction, "clear_one")
            message = await interaction.channel.fetch_message(int(message_id))
            await message.delete(reason=f"Удалено модератором {interaction.user}")
            await interaction.response.send_message(embed=_discord_embed(public_action("удаление сообщения", interaction.user.mention, message.author.mention, "Сообщение удалено модератором")))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, "Укажите корректный ID сообщения." if isinstance(error, ValueError) else str(error))
        except discord.NotFound:
            await _send_error(interaction, "Сообщение не найдено.")

    @bot.tree.command(name="clear_massive", description="Удалить от 1 до 100 сообщений")
    @app_commands.guild_only()
    async def clear_massive(interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100], target: discord.Member | None = None) -> None:
        try:
            _assert_moderator(interaction, "clear_massive")
            deleted = await interaction.channel.purge(limit=amount, check=(lambda message: target is None or message.author.id == target.id))
            target_text = target.mention if target else "всех пользователей"
            await interaction.response.send_message(embed=_discord_embed(public_action("массовое удаление", interaction.user.mention, target_text, f"Удалено сообщений: {len(deleted)}")), ephemeral=True)
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="setnick", description="Изменить ник пользователя")
    @app_commands.guild_only()
    async def setnick(interaction: discord.Interaction, target: discord.Member, nickname: str | None = None) -> None:
        try:
            actor_level = _assert_moderator(interaction, "setnick")
            _assert_target(actor_level, target, interaction.guild.id)
            old_nickname = target.display_name
            await target.edit(nick=nickname, reason=f"Ник изменён модератором {interaction.user}")
            new_nickname = nickname or target.name
            await interaction.response.send_message(
                embed=_discord_embed(
                    public_action(
                        "изменение ника",
                        interaction.user.mention,
                        target.mention,
                        f"Старый ник: {old_nickname}\nНовый ник: {new_nickname}",
                    )
                )
            )
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, "У бота нет права менять ник этого пользователя." if isinstance(error, discord.Forbidden) else str(error))

    config_group = app_commands.Group(name="config", description="Настройка сервера модерации")

    @config_group.command(name="setup", description="Создать и обновить роли, каналы и права")
    @app_commands.guild_only()
    async def config_setup(interaction: discord.Interaction) -> None:
        if not interaction.user.guild_permissions.administrator:
            await _send_error(interaction, "Настройка доступна только владельцу или Administrator.")
            return
        await interaction.response.defer(ephemeral=True)
        from bot.guild_provisioning import ensure_punishment_permissions, ensure_server_roles
        from bot.guild_registry import save_registry_snapshot
        from bot.server_structure import ensure_log_permissions, ensure_server_structure
        from bot.setup_channels import ensure_log_channels
        from bot.verification import ensure_verification_setup

        for attribute in (
            "_server_roles_setup_done",
            "_punishment_permissions_setup_done",
            "_server_structure_setup_done",
            "_log_permissions_setup_done",
            "_verification_setup_started",
            "_verification_setup_done",
        ):
            setattr(interaction.client, attribute, False)
        await ensure_server_roles(interaction.client)
        await ensure_log_channels(interaction.client)
        await ensure_verification_setup(interaction.client)
        await ensure_server_structure(interaction.client)
        await ensure_log_permissions(interaction.client)
        await ensure_punishment_permissions(interaction.client)
        save_registry_snapshot()
        await interaction.followup.send(embed=_discord_embed(EmbedPayload("Настройка завершена", "Роли, категории, каналы и права доступа обновлены.")), ephemeral=True)

    @config_group.command(name="status", description="Показать состояние конфигурации сервера")
    @app_commands.guild_only()
    async def config_status(interaction: discord.Interaction) -> None:
        if not interaction.user.guild_permissions.administrator:
            await _send_error(interaction, "Просмотр конфигурации доступен только владельцу или Administrator.")
            return
        from bot.config.channels import LOG_CHANNEL_IDS
        from bot.config.punishment_roles import PUNISHMENT_ROLE_IDS
        from bot.config.roles import MODERATION_ROLE_IDS
        from bot.config.verification import VERIFICATION_CHANNEL_IDS, VERIFICATION_ROLE_IDS

        guild_id = interaction.guild.id
        fields = (
            ("Роли модерации", f"{len(MODERATION_ROLE_IDS.get(guild_id, {}))}/9"),
            ("Роли наказаний", f"{len(PUNISHMENT_ROLE_IDS.get(guild_id, {}))}/2"),
            ("Роли верификации", f"{len(VERIFICATION_ROLE_IDS.get(guild_id, {}))}/2"),
            ("Каналы логов", f"{len(LOG_CHANNEL_IDS.get(guild_id, {}))}/8"),
            ("Канал верификации", "настроен" if VERIFICATION_CHANNEL_IDS.get(guild_id) else "не настроен"),
        )
        await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Состояние конфигурации", "Текущая конфигурация сервера.", fields=fields)), ephemeral=True)

    bot.tree.add_command(config_group)

    async def _run_sync(interaction: discord.Interaction, all_servers: bool) -> None:
        if not interaction.user.guild_permissions.administrator:
            try:
                _assert_moderator(interaction, "sync_all" if all_servers else "sync")
            except PermissionError as error:
                await _send_error(interaction, str(error))
                return
        provisioner = getattr(interaction.client, "provision_all_guilds", None)
        resetter = getattr(interaction.client, "reset_provisioning_state", None)
        if provisioner is None or resetter is None:
            await _send_error(interaction, "Система синхронизации ещё не инициализирована.")
            return
        await interaction.response.defer(ephemeral=True)
        resetter()
        await provisioner()
        scope = "всех подключённых серверов" if all_servers else "текущей конфигурации серверов"
        await interaction.followup.send(embed=_discord_embed(EmbedPayload("Синхронизация завершена", f"Права, роли, категории и каналы обновлены для {scope}.")), ephemeral=True)

    @bot.tree.command(name="sync", description="Повторно применить права и структуру сервера")
    @app_commands.guild_only()
    async def sync(interaction: discord.Interaction) -> None:
        await _run_sync(interaction, all_servers=False)

    @bot.tree.command(name="sync_all", description="Синхронизировать структуру и права всех серверов")
    @app_commands.guild_only()
    async def sync_all(interaction: discord.Interaction) -> None:
        await _run_sync(interaction, all_servers=True)

    @bot.tree.command(name="delete_role", description="Удалить роль по Discord ID")
    @app_commands.guild_only()
    async def delete_role(interaction: discord.Interaction, role_id: str) -> None:
        try:
            _assert_moderator(interaction, "delete_role")
            role = interaction.guild.get_role(int(role_id))
            if role is None:
                raise ValueError("Роль с таким ID не найдена на сервере.")
            if role.managed:
                raise ValueError("Управляемую Discord-интеграцией роль удалить нельзя.")
            if role >= interaction.guild.me.top_role:
                raise PermissionError("Роль находится выше или на уровне роли бота.")
            role_name = role.name
            await role.delete(reason=f"Роль удалена модератором {interaction.user}")
            await interaction.response.send_message(embed=_discord_embed(public_action("удаление роли", interaction.user.mention, f"`{role_id}`", f"Удалена роль: {role_name}")))
        except (PermissionError, ValueError, discord.Forbidden) as error:
            message = "У бота нет права удалить эту роль." if isinstance(error, discord.Forbidden) else str(error)
            await _send_error(interaction, message)

    async def _get_or_create_punishment_role(guild: discord.Guild, key: str) -> discord.Role:
        role_id = PUNISHMENT_ROLE_IDS.get(guild.id, {}).get(key)
        role = guild.get_role(role_id) if role_id else None
        if role is None:
            from bot.config.punishment_roles import PUNISHMENT_ROLE_LABELS
            role = discord.utils.get(guild.roles, name=PUNISHMENT_ROLE_LABELS[key])
            if role is None:
                role = await guild.create_role(name=PUNISHMENT_ROLE_LABELS[key], reason="Moderation command")
            PUNISHMENT_ROLE_IDS.setdefault(guild.id, {})[key] = role.id
        return role

    async def _set_role(interaction: discord.Interaction, target: discord.Member, key: str, add: bool, title: str, reason: str) -> None:
        actor_level = _assert_moderator(interaction, key if key in {"rmute"} else "ban")
        _assert_target(actor_level, target, interaction.guild.id)
        role = await _get_or_create_punishment_role(interaction.guild, key)
        if add:
            await target.add_roles(role, reason=reason)
        else:
            await target.remove_roles(role, reason=reason)
        verb = "выдано" if add else "снято"
        await interaction.response.send_message(embed=_discord_embed(public_action(title, interaction.user.mention, target.mention, reason)))
        await _log_action(interaction, action_log(title, interaction.user.id, target.id, reason, f"manual-{key}"))

    @bot.tree.command(name="aban", description="Ограничить доступ пользователя ролью проекта")
    @app_commands.guild_only()
    async def aban(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            await _set_role(interaction, target, "banned", True, "глобальная блокировка", reason)
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unaban", description="Снять глобальную блокировку пользователя")
    @app_commands.guild_only()
    async def unaban(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _set_role(interaction, target, "banned", False, "снятие глобальной блокировки", "Блокировка снята модератором")
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="gban", description="Глобально выдать роль Banned на всех серверах")
    @app_commands.guild_only()
    async def gban(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            _assert_moderator(interaction, "gban")
            changed = 0
            for guild in interaction.client.guilds:
                member = guild.get_member(target.id)
                if member is not None:
                    await member.add_roles(await _get_or_create_punishment_role(guild, "banned"), reason=reason)
                    changed += 1
            await interaction.response.send_message(embed=_discord_embed(public_action("глобальная блокировка", interaction.user.mention, str(target), f"Серверов: {changed}. {reason}")))
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="gunban", description="Глобально снять роль Banned на всех серверах")
    @app_commands.guild_only()
    async def gunban(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            _assert_moderator(interaction, "gunban")
            changed = 0
            for guild in interaction.client.guilds:
                member = guild.get_member(target.id)
                if member is not None:
                    role = await _get_or_create_punishment_role(guild, "banned")
                    await member.remove_roles(role, reason=f"Глобальный разбан: {interaction.user}")
                    changed += 1
            await interaction.response.send_message(embed=_discord_embed(public_action("глобальное снятие блокировки", interaction.user.mention, str(target), f"Серверов: {changed}")))
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="clear_member", description="Удалить последние сообщения пользователя")
    @app_commands.guild_only()
    async def clear_member(interaction: discord.Interaction, target: discord.Member, amount: app_commands.Range[int, 1, 100]) -> None:
        try:
            _assert_moderator(interaction, "clear_member")
            deleted = await interaction.channel.purge(limit=amount, check=lambda message: message.author.id == target.id)
            await interaction.response.send_message(embed=_discord_embed(public_action("удаление сообщений пользователя", interaction.user.mention, target.mention, f"Удалено сообщений: {len(deleted)}")), ephemeral=True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="backfill_roles", description="Выдать недостающую роль Пользователь")
    @app_commands.guild_only()
    async def backfill_roles(interaction: discord.Interaction) -> None:
        try:
            _assert_moderator(interaction, "backfill_roles")
            from bot.config.roles import DEFAULT_USER_ROLE_IDS
            role = interaction.guild.get_role(DEFAULT_USER_ROLE_IDS.get(interaction.guild.id, 0))
            if role is None:
                raise ValueError("Роль Пользователь ещё не создана.")
            changed = 0
            for member in interaction.guild.members:
                if not member.bot and role not in member.roles:
                    await member.add_roles(role, reason="Backfill пользовательской роли")
                    changed += 1
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Роли восстановлены", f"Роль Пользователь выдана: **{changed}** пользователям.")), ephemeral=True)
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="changenorma", description="Изменить норматив модерации сервера")
    @app_commands.guild_only()
    async def changenorma(interaction: discord.Interaction, value: app_commands.Range[int, 1, 100000]) -> None:
        try:
            _assert_moderator(interaction, "changenorma")
            norms = getattr(interaction.client, "server_norms", {})
            norms[interaction.guild.id] = value
            interaction.client.server_norms = norms
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Норматив изменён", f"Новый норматив сервера: **{value}**.")), ephemeral=True)
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="editfaq", description="Опубликовать или обновить FAQ в текущем канале")
    @app_commands.guild_only()
    async def editfaq(interaction: discord.Interaction, text: str) -> None:
        try:
            _assert_moderator(interaction, "editfaq")
            await interaction.channel.send(embed=discord.Embed(title="FAQ", description=text, color=0xFF0000))
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("FAQ обновлён", "Сообщение FAQ опубликовано в текущем канале.")), ephemeral=True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="gender", description="Сохранить выбранный профиль обращения пользователя")
    @app_commands.guild_only()
    @app_commands.choices(value=[app_commands.Choice(name="Не указан", value="none"), app_commands.Choice(name="Мужской", value="male"), app_commands.Choice(name="Женский", value="female")])
    async def gender(interaction: discord.Interaction, target: discord.Member, value: app_commands.Choice[str]) -> None:
        _assert_moderator(interaction, "gender")
        profiles = getattr(interaction.client, "gender_profiles", {})
        profiles[(interaction.guild.id, target.id)] = value.value
        interaction.client.gender_profiles = profiles
        await interaction.response.send_message(embed=_discord_embed(public_action("изменение профиля", interaction.user.mention, target.mention, f"Профиль: {value.name}")))

    @bot.tree.command(name="modstats", description="Показать статистику модератора")
    @app_commands.guild_only()
    async def modstats(interaction: discord.Interaction, target: discord.Member | None = None) -> None:
        try:
            _assert_moderator(interaction, "modstats")
            target = target or interaction.user
            warnings, punishments = service.user_history(interaction.guild.id, target.id, datetime.now(timezone.utc))
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Статистика модератора", target.mention, fields=(("Предупреждений выдано", str(len(warnings))), ("Активных наказаний", str(len(punishments)))))))
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="punish", description="Универсальное наказание: warn или mute")
    @app_commands.guild_only()
    @app_commands.choices(kind=[app_commands.Choice(name="Предупреждение", value="warn"), app_commands.Choice(name="Мут", value="mute")])
    async def punish(interaction: discord.Interaction, target: discord.Member, kind: app_commands.Choice[str], reason: str, duration: str = "60m") -> None:
        if kind.value == "warn":
            await warn.callback(interaction, target, reason)
        else:
            await mute.callback(interaction, target, duration, reason)

    @bot.tree.command(name="rmute", description="Запретить пользователю отправлять жалобы")
    @app_commands.guild_only()
    async def rmute(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            await _set_role(interaction, target, "rmute", True, "блокировка жалоб", reason)
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unrmute", description="Снять запрет на отправку жалоб")
    @app_commands.guild_only()
    async def unrmute(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _set_role(interaction, target, "rmute", False, "разблокировка жалоб", "Запрет жалоб снят")
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unwarn", description="Удалить предупреждение по ID действия")
    @app_commands.guild_only()
    async def unwarn(interaction: discord.Interaction, target: discord.Member, action_id: str) -> None:
        try:
            _assert_moderator(interaction, "unwarn")
            if not service.repository.remove_warning(interaction.guild.id, target.id, action_id):
                raise ValueError("Предупреждение с таким ID не найдено.")
            await interaction.response.send_message(embed=_discord_embed(public_action("снятие предупреждения", interaction.user.mention, target.mention, f"ID действия: {action_id}")))
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="mod_lock", description="Заблокировать модератора служебной ролью")
    @app_commands.guild_only()
    async def mod_lock(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            await _set_role(interaction, target, "mod_locked", True, "блокировка модератора", reason)
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="mod_unlock", description="Снять блокировку модератора")
    @app_commands.guild_only()
    async def mod_unlock(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _set_role(interaction, target, "mod_locked", False, "разблокировка модератора", "Блокировка снята")
        except (PermissionError, ValueError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    async def _post_role(interaction: discord.Interaction, target: discord.Member, add: bool, global_scope: bool) -> None:
        _assert_moderator(interaction, "post_gset" if global_scope and add else "post_gremove" if global_scope else "post_set" if add else "post_remove")
        guilds = interaction.client.guilds if global_scope else [interaction.guild]
        changed = 0
        for guild in guilds:
            member = guild.get_member(target.id)
            if member is None:
                continue
            role = discord.utils.get(guild.roles, name="Модератор Discord")
            if role is None:
                role = await guild.create_role(name="Модератор Discord", reason="Discord moderator post")
            if add:
                await member.add_roles(role, reason="Назначение на должность Discord модератора")
            else:
                await member.remove_roles(role, reason="Снятие с должности Discord модератора")
            changed += 1
        action = "назначение Discord модератора" if add else "снятие Discord модератора"
        await interaction.response.send_message(embed=_discord_embed(public_action(action, interaction.user.mention, target.mention, f"Затронуто серверов: {changed}")))

    @bot.tree.command(name="post_set", description="Назначить Discord модератора на текущем сервере")
    @app_commands.guild_only()
    async def post_set(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _post_role(interaction, target, True, False)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="post_remove", description="Снять Discord модератора на текущем сервере")
    @app_commands.guild_only()
    async def post_remove(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _post_role(interaction, target, False, False)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="post_gset", description="Глобально назначить Discord модератора")
    @app_commands.guild_only()
    async def post_gset(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _post_role(interaction, target, True, True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="post_gremove", description="Глобально снять Discord модератора")
    @app_commands.guild_only()
    async def post_gremove(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _post_role(interaction, target, False, True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    async def _private_role(interaction: discord.Interaction, target: discord.Member, add: bool, global_scope: bool, reason: str = "") -> None:
        _assert_moderator(interaction, "private_gban" if global_scope and add else "private_gunban" if global_scope else "private_ban" if add else "private_unban")
        guilds = interaction.client.guilds if global_scope else [interaction.guild]
        changed = 0
        for guild in guilds:
            member = guild.get_member(target.id)
            if member is None:
                continue
            role = await _get_or_create_punishment_role(guild, "private_banned")
            if add:
                await member.add_roles(role, reason=reason)
            else:
                await member.remove_roles(role, reason=reason or "Снятие ограничения приватных комнат")
            changed += 1
        await interaction.response.send_message(embed=_discord_embed(public_action("ограничение приватных комнат" if add else "снятие ограничения приватных комнат", interaction.user.mention, target.mention, f"Затронуто серверов: {changed}. {reason}")))

    @bot.tree.command(name="private_ban", description="Запретить доступ к приватным комнатам")
    @app_commands.guild_only()
    async def private_ban(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            await _private_role(interaction, target, True, False, reason)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="private_unban", description="Разрешить доступ к приватным комнатам")
    @app_commands.guild_only()
    async def private_unban(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _private_role(interaction, target, False, False)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="private_gban", description="Глобально запретить приватные комнаты")
    @app_commands.guild_only()
    async def private_gban(interaction: discord.Interaction, target: discord.Member, reason: str) -> None:
        try:
            await _private_role(interaction, target, True, True, reason)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="private_gunban", description="Глобально разрешить приватные комнаты")
    @app_commands.guild_only()
    async def private_gunban(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            await _private_role(interaction, target, False, True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="private_change", description="Изменить имя текущего приватного канала")
    @app_commands.guild_only()
    async def private_change(interaction: discord.Interaction, name: str) -> None:
        try:
            _assert_moderator(interaction, "private_change")
            await interaction.channel.edit(name=name, reason="Изменение приватного канала")
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Приватный канал изменён", f"Новое имя: **{name}**.")), ephemeral=True)
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="private_owner", description="Показать владельца текущего приватного канала")
    @app_commands.guild_only()
    async def private_owner(interaction: discord.Interaction) -> None:
        try:
            _assert_moderator(interaction, "private_owner")
            owner = next((role for role in interaction.channel.overwrites if isinstance(role, discord.Role) and role.name != "@everyone"), None)
            text = owner.mention if owner else "Владелец не определён по правам канала."
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Владелец приватного канала", text)), ephemeral=True)
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="delprivate", description="Удалить текущую приватную комнату")
    @app_commands.guild_only()
    async def delprivate(interaction: discord.Interaction) -> None:
        try:
            _assert_moderator(interaction, "private_change")
            channel_name = interaction.channel.name
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Приватная комната удалена", f"Удаляется канал **{channel_name}**.")), ephemeral=True)
            await interaction.channel.delete(reason=f"Приватная комната удалена модератором {interaction.user}")
        except (PermissionError, discord.Forbidden) as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="givecoins", description="Зарегистрировать выдачу игровых монет")
    @app_commands.guild_only()
    async def givecoins(interaction: discord.Interaction, target: discord.Member, amount: app_commands.Range[int, 1, 100000000], reason: str) -> None:
        try:
            _assert_moderator(interaction, "givecoins")
            balances = getattr(interaction.client, "coin_balances", {})
            key = (interaction.guild.id, target.id)
            balances[key] = balances.get(key, 0) + amount
            interaction.client.coin_balances = balances
            await interaction.response.send_message(embed=_discord_embed(public_action("выдача монет", interaction.user.mention, target.mention, reason, f"{amount} монет")))
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="link", description="Привязать игровой аккаунт пользователя")
    @app_commands.guild_only()
    async def link(interaction: discord.Interaction, target: discord.Member, game_account: str) -> None:
        try:
            _assert_moderator(interaction, "link")
            links = getattr(interaction.client, "player_links", {})
            links[(interaction.guild.id, target.id)] = game_account
            interaction.client.player_links = links
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Игровой аккаунт привязан", f"Пользователь: {target.mention}\nАккаунт: `{game_account}`")))
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="unlink", description="Отвязать игровой аккаунт пользователя")
    @app_commands.guild_only()
    async def unlink(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            _assert_moderator(interaction, "unlink")
            links = getattr(interaction.client, "player_links", {})
            links.pop((interaction.guild.id, target.id), None)
            interaction.client.player_links = links
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Игровой аккаунт отвязан", f"Пользователь: {target.mention}")))
        except PermissionError as error:
            await _send_error(interaction, str(error))

    @bot.tree.command(name="sync_player", description="Синхронизировать игровой аккаунт пользователя")
    @app_commands.guild_only()
    async def sync_player(interaction: discord.Interaction, target: discord.Member) -> None:
        try:
            _assert_moderator(interaction, "sync_player")
            account = getattr(interaction.client, "player_links", {}).get((interaction.guild.id, target.id))
            if not account:
                raise ValueError("Сначала привяжите игровой аккаунт командой /link.")
            await interaction.response.send_message(embed=_discord_embed(EmbedPayload("Синхронизация игрока", f"Аккаунт `{account}` поставлен в очередь синхронизации.")), ephemeral=True)
        except (PermissionError, ValueError) as error:
            await _send_error(interaction, str(error))

    @bot.tree.context_menu(name="Информация о пользователе")
    async def user_context(interaction: discord.Interaction, target: discord.Member) -> None:
        await user_info.callback(interaction, target)

    @bot.tree.context_menu(name="Удалить сообщение")
    async def delete_message_context(interaction: discord.Interaction, message: discord.Message) -> None:
        try:
            _assert_moderator(interaction, "clear_one")
            await message.delete(reason=f"Удалено модератором {interaction.user}")
            await interaction.response.send_message(embed=_discord_embed(public_action("удаление сообщения", interaction.user.mention, message.author.mention, "Сообщение удалено модератором")))
        except PermissionError as error:
            await _send_error(interaction, str(error))


async def _log_action(interaction, payload: EmbedPayload) -> None:
    """Send a full action log when the guild configured a matching channel."""
    action_name = payload.title.removeprefix("Лог: ")
    channel_id = LOG_CHANNEL_IDS.get(interaction.guild.id, {}).get(ACTION_LOG_KEYS.get(action_name, "technical"))
    channel = interaction.guild.get_channel(channel_id) if channel_id else None
    if channel is not None:
        await channel.send(embed=_discord_embed(payload))
