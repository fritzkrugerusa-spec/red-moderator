"""Idempotent creation and discovery of moderation log channels."""

from __future__ import annotations

from bot.config.channels import LOG_CHANNEL_IDS

LOG_CHANNEL_NAMES = {
    "warn": "logs-warn",
    "mute": "logs-mute",
    "unmute": "logs-unmute",
    "ban": "logs-ban",
    "unban": "logs-unban",
    "user": "logs-user",
    "clear": "logs-clear",
    "technical": "logs-technical",
}


async def ensure_log_channels(bot) -> dict[int, dict[str, int]]:
    """Create missing channels once and cache their IDs for this process."""
    for guild in bot.guilds:
        category = discord.utils.get(guild.categories, name="Модерация • Логи")
        if category is None:
            category = await guild.create_category("Модерация • Логи", reason="Initial moderation bot setup")

        configured = LOG_CHANNEL_IDS.setdefault(guild.id, {})
        for key, channel_name in LOG_CHANNEL_NAMES.items():
            channel = discord.utils.get(category.text_channels, name=channel_name)
            if channel is None:
                channel = await guild.create_text_channel(channel_name, category=category, reason="Initial moderation bot setup")
            configured[key] = channel.id
    return LOG_CHANNEL_IDS


def load_discord_module():
    global discord
    import discord
    return discord


discord = load_discord_module()
