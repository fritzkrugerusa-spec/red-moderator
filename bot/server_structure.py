"""Idempotent Discord server layout and permission provisioning."""

from __future__ import annotations

from dataclasses import dataclass

import discord

from bot.config.roles import DEFAULT_USER_ROLE_IDS, MODERATION_ROLE_IDS
from bot.config.verification import VERIFICATION_ROLE_IDS


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    kind: str
    count: int = 1
    readonly: bool = False


LAYOUT: tuple[tuple[str, str, tuple[ChannelSpec, ...]], ...] = (
    (
        "ВЕРИФИКАЦИЯ",
        "verification",
        (
            ChannelSpec("🔓・получение-доступа", "text"),
        ),
    ),
    (
        "НОВОСТИ И ИНФОРМАЦИЯ",
        "info",
        (
            ChannelSpec("🏠・приветствие", "text", readonly=True),
            ChannelSpec("📖・правила", "text", readonly=True),
            ChannelSpec("📢・новости", "text", readonly=True),
            ChannelSpec("💎・дискорды", "text", readonly=True),
            ChannelSpec("📜・информация", "text", readonly=True),
        ),
    ),
    (
        "ОБЩИЙ РАЗДЕЛ",
        "public",
        (
            ChannelSpec("💬・общение", "text"),
            ChannelSpec("🌸・команды", "text"),
            ChannelSpec("💅・селфи", "text"),
            ChannelSpec("🎮・Игровая комната", "voice", count=2),
            ChannelSpec("🎙️・Трибуна", "voice"),
            ChannelSpec("🌙・Комната для сна", "voice"),
        ),
    ),
    (
        "РУКОВОДСТВО СЕРВЕРА",
        "leadership",
        (
            ChannelSpec("🔱・Команда проекта", "text"),
            ChannelSpec("👾・Общая комната", "voice", count=2),
            ChannelSpec("🌞・Общее собрание", "voice"),
        ),
    ),
    (
        "МОДЕРАТОРЫ ДИСКОРДА",
        "moderation",
        (
            ChannelSpec("🔱・Руководство", "voice"),
            ChannelSpec("🔱・Главные модеры", "voice"),
            ChannelSpec("⚡・Старшие модеры", "voice", count=2),
            ChannelSpec("👾・Общая комната", "voice", count=2),
            ChannelSpec("🌞・Общее собрание", "voice"),
        ),
    ),
)

# Existing channels that must be reused when Discord returns stale channel
# collections during a reconnect. New guilds still use normal name discovery.
FIXED_CHANNEL_IDS: dict[int, dict[str, int]] = {
    1560706575444742206: {"project_team": 1560717239831760906},
}


def _discord_name(name: str) -> str:
    """Match Discord's automatic lowercase/space-to-hyphen channel normalization."""
    return name.lower().replace(" ", "-")


def _role(guild: discord.Guild, role_id: int | None) -> discord.Role | None:
    return guild.get_role(role_id) if role_id else None


def _configured_roles(guild: discord.Guild) -> dict[str, discord.Role]:
    result: dict[str, discord.Role] = {}
    for key, role_id in MODERATION_ROLE_IDS.get(guild.id, {}).items():
        role = guild.get_role(role_id)
        if role is not None:
            result[key] = role
    verification = VERIFICATION_ROLE_IDS.get(guild.id, {})
    for key, role_id in verification.items():
        role = guild.get_role(role_id)
        if role is not None:
            result[key] = role
    user_role = guild.get_role(DEFAULT_USER_ROLE_IDS.get(guild.id, 0))
    if user_role is not None:
        result["user"] = user_role
    return result


def _overwrites(
    guild: discord.Guild,
    access: str,
    bot_member: discord.Member | None,
    *,
    readonly: bool = False,
) -> dict[discord.abc.Snowflake, discord.PermissionOverwrite]:
    roles = _configured_roles(guild)
    everyone = discord.PermissionOverwrite(view_channel=access in {"public", "info", "verification"}, send_messages=False)
    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {guild.default_role: everyone}

    unverified = roles.get("unverified")
    if unverified and access != "verification":
        overwrites[unverified] = discord.PermissionOverwrite(view_channel=False)

    moderation_keys = tuple(MODERATION_ROLE_IDS.get(guild.id, {}))
    leadership_keys = ("chief_moderators_curator", "deputy_head_moderators", "head_moderators")
    news_writer_keys = (
        "deputy_chief_moderator",
        "chief_moderator",
        "chief_moderators_curator",
        "deputy_head_moderators",
        "head_moderators",
    )

    if access == "public":
        allowed = [roles.get("verified"), roles.get("user"), *(roles.get(key) for key in moderation_keys)]
        write_keys = {"verified", "user", *moderation_keys}
    elif access == "info":
        allowed = [roles.get("verified"), roles.get("user"), *(roles.get(key) for key in moderation_keys)]
        write_keys = set(news_writer_keys)
    elif access == "verification":
        # Verification gate: visible to everyone (including unverified),
        # read-only for regular members, hidden from verified/user roles.
        overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
        if unverified is not None:
            overwrites[unverified] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
        for key in ("verified", "user"):
            role = roles.get(key)
            if role is not None:
                overwrites[role] = discord.PermissionOverwrite(view_channel=False)
        allowed = [roles.get(key) for key in moderation_keys]
        write_keys = set(moderation_keys)
    elif access == "leadership":
        allowed = [roles.get(key) for key in leadership_keys]
        write_keys = set(leadership_keys)
    else:
        allowed = [roles.get(key) for key in moderation_keys]
        write_keys = set(moderation_keys)

    for role in {role for role in allowed if role is not None}:
        role_key = next((key for key, value in roles.items() if value.id == role.id), "")
        permissions = discord.PermissionOverwrite(view_channel=True, send_messages=role_key in write_keys)
        if isinstance(role, discord.Role) and access in {"public", "leadership", "moderation"}:
            permissions.connect = True
            permissions.speak = True
        overwrites[role] = permissions

    if bot_member is not None:
        overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, connect=True, speak=True)
    return overwrites


async def _get_or_create_category(guild: discord.Guild, name: str, access: str) -> discord.CategoryChannel:
    category = discord.utils.get(guild.categories, name=name)
    overwrites = _overwrites(guild, access, guild.me)
    if category is None:
        category = await guild.create_category(name, overwrites=overwrites, reason="Provision server layout")
    else:
        await category.edit(overwrites=overwrites, reason="Synchronize server layout permissions")
    return category


async def _sync_category_positions(guild: discord.Guild) -> None:
    """Enforce the LAYOUT ordering on existing categories (Discord keeps channels
    grouped, so moving a category shifts its channels together)."""
    positions = {name: index for index, (name, _, _) in enumerate(LAYOUT)}
    for name, position in positions.items():
        category = discord.utils.get(guild.categories, name=name)
        if category is not None and category.position != position:
            await category.edit(position=position, reason="Synchronize category order")


def _protected_channel_ids(guild: discord.Guild) -> set[int]:
    """Channels that must survive pruning (logs and pinned legacy channels)."""
    from bot.config.channels import LOG_CHANNEL_IDS

    protected = set(FIXED_CHANNEL_IDS.get(guild.id, {}).values())
    protected |= set(LOG_CHANNEL_IDS.get(guild.id, {}).values())
    return protected


async def _prune_unmanaged(guild: discord.Guild) -> None:
    """Delete channels and categories that are not part of LAYOUT.

    Inside managed categories only channels matching a spec (name + kind,
    up to its count) survive. Categories outside LAYOUT are removed together
    with their channels unless they contain a protected channel.
    """
    protected = _protected_channel_ids(guild)
    managed = {name: specs for name, _, specs in LAYOUT}

    for category in list(guild.categories):
        if category.name in managed:
            quotas: dict[tuple[str, str], int] = {}
            for spec in managed[category.name]:
                key = (spec.name, spec.kind)
                quotas[key] = quotas.get(key, 0) + spec.count
            seen: dict[tuple[str, str], int] = {}
            for channel in list(category.channels):
                if isinstance(channel, discord.TextChannel):
                    kind = "text"
                elif isinstance(channel, discord.VoiceChannel):
                    kind = "voice"
                else:
                    continue
                matched = next(
                    (
                        key
                        for key in quotas
                        if key[1] == kind
                        and channel.name in {key[0], _discord_name(key[0])}
                    ),
                    None,
                )
                if matched is None or seen.get(matched, 0) >= quotas[matched]:
                    if channel.id not in protected:
                        await channel.delete(reason="Remove channel outside server layout")
                else:
                    seen[matched] = seen.get(matched, 0) + 1
        else:
            if any(channel.id in protected for channel in category.channels):
                continue
            for channel in list(category.channels):
                await channel.delete(reason="Remove channel outside server layout")
            await category.delete(reason="Remove category outside server layout")


async def ensure_server_structure(bot) -> None:
    """Create the requested layout without keeping channels outside LAYOUT."""
    if getattr(bot, "_server_structure_setup_done", False):
        return
    bot._server_structure_setup_done = True
    for guild in bot.guilds:
        current_channels = await guild.fetch_channels()
        for category_name, access, specs in LAYOUT:
            category = await _get_or_create_category(guild, category_name, access)
            for spec in specs:
                normalized_name = _discord_name(spec.name)
                fixed_id = FIXED_CHANNEL_IDS.get(guild.id, {}).get("project_team") if normalized_name == "🔱・команда-проекта" else None
                if fixed_id:
                    fixed_channel = guild.get_channel(fixed_id)
                    if fixed_channel is None:
                        try:
                            fixed_channel = await bot.fetch_channel(fixed_id)
                        except discord.NotFound:
                            fixed_channel = None
                    if fixed_channel is not None and fixed_channel.category_id != category.id:
                        await fixed_channel.edit(category=category, reason="Normalize project channel category")
                    if fixed_channel is not None:
                        await fixed_channel.edit(overwrites=_overwrites(guild, access, guild.me), reason="Synchronize project channel permissions")
                        continue
                existing = [
                    channel
                    for channel in current_channels
                    if channel.category_id == category.id
                    if channel.name in {spec.name, normalized_name} and ((spec.kind == "text" and isinstance(channel, discord.TextChannel)) or (spec.kind == "voice" and isinstance(channel, discord.VoiceChannel)))
                ]
                # Discord can briefly return a stale category_id after a prior
                # channel move. Reuse the known project channel by name rather
                # than creating another copy during that window.
                if not existing and normalized_name == "🔱・команда-проекта" and spec.kind == "text":
                    existing = [channel for channel in current_channels if channel.name == normalized_name and isinstance(channel, discord.TextChannel)]
                    for channel in existing:
                        if channel.category_id != category.id:
                            await channel.edit(category=category, reason="Normalize project channel category")
                for index in range(len(existing), spec.count):
                    if spec.kind == "text":
                        channel = await guild.create_text_channel(spec.name, category=category, reason="Provision server layout")
                    else:
                        channel = await guild.create_voice_channel(spec.name, category=category, reason="Provision server layout")
                    existing.append(channel)
                    current_channels.append(channel)
                for channel in existing[: spec.count]:
                    await channel.edit(
                        overwrites=_overwrites(guild, access, guild.me, readonly=spec.readonly),
                        reason="Synchronize server layout permissions",
                    )
                    unverified = _configured_roles(guild).get("unverified")
                    if unverified is not None and access != "verification":
                        await channel.set_permissions(
                            unverified,
                            view_channel=False,
                            send_messages=False,
                            connect=False,
                            speak=False,
                            reason="Hide server channels from unverified members",
                        )
        await _prune_unmanaged(guild)
        await _sync_category_positions(guild)


async def ensure_log_permissions(bot) -> None:
    """Restrict moderation logs to moderators and keep technical logs senior-only."""
    if getattr(bot, "_log_permissions_setup_done", False):
        return
    bot._log_permissions_setup_done = True
    from bot.config.channels import LOG_CHANNEL_IDS

    for guild in bot.guilds:
        roles = _configured_roles(guild)
        all_mods = [role for key, role in roles.items() if key in MODERATION_ROLE_IDS.get(guild.id, {})]
        senior = [roles[key] for key in ("chief_moderators_curator", "deputy_head_moderators", "head_moderators") if key in roles]
        bot_member = guild.me
        for key, channel_id in LOG_CHANNEL_IDS.get(guild.id, {}).items():
            channel = guild.get_channel(channel_id)
            if not isinstance(channel, discord.TextChannel):
                continue
            allowed = senior if key == "technical" else all_mods
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                **{role: discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True) for role in allowed},
            }
            if bot_member:
                overwrites[bot_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
            await channel.edit(overwrites=overwrites, reason="Synchronize moderation log permissions")
