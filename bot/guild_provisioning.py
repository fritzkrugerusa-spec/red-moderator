"""Create all guild roles and enforce punishment-role permissions."""

from __future__ import annotations

import discord

from bot.config.punishment_roles import PUNISHMENT_ROLE_IDS, PUNISHMENT_ROLE_LABELS
from bot.config.roles import DEFAULT_USER_ROLE_IDS, MODERATION_ROLE_IDS, MODERATION_ROLE_LABELS
from bot.config.verification import VERIFICATION_ROLE_IDS

VERIFICATION_LABELS = {
    "unverified": "Неверифицирован",
    "verified": "Верифицирован",
}
USER_ROLE_LABEL = "Пользователь"


async def _find_or_create_role(guild: discord.Guild, name: str) -> discord.Role:
    role = discord.utils.get(guild.roles, name=name)
    if role is not None:
        return role
    return await guild.create_role(name=name, reason="Automatic moderation bot setup")


async def ensure_server_roles(bot) -> None:
    """Provision every role required by moderation, verification and sync."""
    if getattr(bot, "_server_roles_setup_done", False):
        return
    bot._server_roles_setup_done = True
    for guild in bot.guilds:
        moderation: dict[str, int] = {}
        for key, label in MODERATION_ROLE_LABELS.items():
            moderation[key] = (await _find_or_create_role(guild, label)).id
        MODERATION_ROLE_IDS[guild.id] = moderation

        punishment: dict[str, int] = {}
        for key, label in PUNISHMENT_ROLE_LABELS.items():
            punishment[key] = (await _find_or_create_role(guild, label)).id
        PUNISHMENT_ROLE_IDS[guild.id] = punishment

        user_role = await _find_or_create_role(guild, USER_ROLE_LABEL)
        DEFAULT_USER_ROLE_IDS[guild.id] = user_role.id

        verification: dict[str, int] = {}
        for key, label in VERIFICATION_LABELS.items():
            verification[key] = (await _find_or_create_role(guild, label)).id
        VERIFICATION_ROLE_IDS[guild.id] = verification


async def ensure_punishment_permissions(bot) -> None:
    """Apply Muted/Banned restrictions to every current guild channel."""
    if getattr(bot, "_punishment_permissions_setup_done", False):
        return
    bot._punishment_permissions_setup_done = True
    for guild in bot.guilds:
        roles = PUNISHMENT_ROLE_IDS.get(guild.id, {})
        muted = guild.get_role(roles.get("muted", 0))
        banned = guild.get_role(roles.get("banned", 0))
        rmute = guild.get_role(roles.get("rmute", 0))
        mod_locked = guild.get_role(roles.get("mod_locked", 0))
        private_banned = guild.get_role(roles.get("private_banned", 0))
        for channel in guild.channels:
            overwrites = {}
            if muted is not None:
                overwrites[muted] = discord.PermissionOverwrite(send_messages=False, connect=False, speak=False)
            if banned is not None:
                overwrites[banned] = discord.PermissionOverwrite(view_channel=False, connect=False, speak=False)
            if rmute is not None:
                overwrites[rmute] = discord.PermissionOverwrite(send_messages=False, connect=False, speak=False)
            if mod_locked is not None:
                overwrites[mod_locked] = discord.PermissionOverwrite(view_channel=False, send_messages=False, connect=False, speak=False)
            if private_banned is not None:
                overwrites[private_banned] = discord.PermissionOverwrite(connect=False, speak=False)
            if overwrites:
                await channel.edit(overwrites={**channel.overwrites, **overwrites}, reason="Synchronize punishment role permissions")
