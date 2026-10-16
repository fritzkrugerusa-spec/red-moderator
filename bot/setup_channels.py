"""Idempotent creation and discovery of moderation log channels."""

from __future__ import annotations

from bot.config.channels import LOG_CHANNEL_IDS

LOG_CHANNEL_NAMES = {
    "warn": "📑 ・выданные-преупреждении",
    "mute": "📑 ・выданные-муты",
    "unmute": "📑 ・выданные-размуты",
    "ban": "📑 ・выданные-блокировки",
    "unban": "📑 ・выданные-разблокировки",
    "user": "📑 ・использованные-информации",
    "clear": "📑 ・очистки-чата",
    "technical": "📑 ・технические-логи",
}


async def ensure_log_channels(bot) -> dict[int, dict[str, int]]:
    """Create missing channels, delete unrecognized ones/duplicates, and cache their IDs."""
    allowed_names = set(LOG_CHANNEL_NAMES.values())

    for guild in bot.guilds:
        # Ищем или создаем категорию
        category = discord.utils.get(guild.categories, name="Модерация • Логи")
        if category is None:
            category = await guild.create_category("Модерация • Логи", reason="Initial moderation bot setup")

        configured = LOG_CHANNEL_IDS.setdefault(guild.id, {})

        # Шаг 1: Удаляем лишние каналы и дубликаты в категории
        seen_names = set()
        for channel in list(category.text_channels):
            if channel.name not in allowed_names or channel.name in seen_names:
                try:
                    await channel.delete(reason="Удаление лишнего или дублирующего канала логов")
                except Exception as e:
                    print(f"Не удалось удалить канал {channel.name} на сервере {guild.name}: {e}")
            else:
                seen_names.add(channel.name)

        # Шаг 2: Создаем недостающие каналы и сохраняем их ID
        for key, channel_name in LOG_CHANNEL_NAMES.items():
            channel = discord.utils.get(category.text_channels, name=channel_name)
            if channel is None:
                channel = await guild.create_text_channel(
                    channel_name, 
                    category=category, 
                    reason="Initial moderation bot setup"
                )
            configured[key] = channel.id

    return LOG_CHANNEL_IDS


def load_discord_module():
    global discord
    import discord
    return discord


discord = load_discord_module()
