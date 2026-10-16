"""Role-gated verification flow for new Discord members."""

from __future__ import annotations

import discord

from bot.config.roles import DEFAULT_USER_ROLE_IDS
from bot.config.verification import VERIFICATION_CHANNEL_IDS, VERIFICATION_ROLE_IDS

RED = 0xFF0000
UNVERIFIED_NAME = "Неверифицирован"
VERIFIED_NAME = "Верифицирован"
USER_NAME = "Пользователь"
CHANNEL_NAME = "получение-доступа"


def _red_embed(title: str, description: str) -> discord.Embed:
    return discord.Embed(title=title, description=description, color=RED)


class VerificationView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Получить доступ", style=discord.ButtonStyle.success, custom_id="verification:complete")
    async def verify(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        guild = interaction.guild
        if guild is None or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(embed=_red_embed("Ошибка", "Верификация доступна только на сервере."), ephemeral=True)
            return
        configured = VERIFICATION_ROLE_IDS.get(guild.id, {})
        unverified = guild.get_role(configured.get("unverified", 0))
        verified = guild.get_role(configured.get("verified", 0))
        user_role = guild.get_role(DEFAULT_USER_ROLE_IDS.get(guild.id, 0))
        if verified is None or user_role is None:
            await interaction.response.send_message(embed=_red_embed("Ошибка", "Роли верификации ещё не настроены."), ephemeral=True)
            return
        if unverified is not None and unverified in interaction.user.roles:
            await interaction.user.remove_roles(unverified, reason="Пользователь прошёл верификацию")
        await interaction.user.add_roles(verified, user_role, reason="Пользователь прошёл верификацию")
        await interaction.response.send_message(embed=_red_embed("Верификация пройдена", "Доступ к серверу открыт. Вам выданы роли **Верифицирован** и **Пользователь**."), ephemeral=True)


async def _ensure_roles(guild: discord.Guild) -> tuple[discord.Role, discord.Role, discord.Role]:
    by_name = {role.name: role for role in guild.roles}
    unverified = by_name.get(UNVERIFIED_NAME) or await guild.create_role(name=UNVERIFIED_NAME, reason="Verification setup")
    verified = by_name.get(VERIFIED_NAME) or await guild.create_role(name=VERIFIED_NAME, reason="Verification setup")
    user_role = by_name.get(USER_NAME)
    if user_role is None:
        user_role = await guild.create_role(name=USER_NAME, reason="Verification setup")
    VERIFICATION_ROLE_IDS[guild.id] = {"unverified": unverified.id, "verified": verified.id}
    DEFAULT_USER_ROLE_IDS[guild.id] = user_role.id
    return unverified, verified, user_role


async def ensure_verification_setup(bot) -> None:
    if getattr(bot, "_verification_setup_started", False):
        return
    bot._verification_setup_started = True
    for guild in bot.guilds:
        unverified, verified, user_role = await _ensure_roles(guild)
        category = discord.utils.get(guild.categories, name="ВЕРИФИКАЦИЯ")
        if category is None:
            category = await guild.create_category("ВЕРИФИКАЦИЯ", reason="Verification setup")
        channel = discord.utils.get(guild.text_channels, name=CHANNEL_NAME)
        legacy_channel = discord.utils.get(guild.text_channels, name="пройдите-верификацию")
        if channel is None and legacy_channel is not None:
            await legacy_channel.edit(name=CHANNEL_NAME, reason="Update verification channel name")
            channel = legacy_channel
        if channel is None:
            channel = await guild.create_text_channel(CHANNEL_NAME, category=category, reason="Verification setup")
        elif channel.category_id != category.id:
            await channel.edit(category=category, reason="Move verification channel into verification category")
        VERIFICATION_CHANNEL_IDS[guild.id] = channel.id

        everyone = guild.default_role
        bot_member = guild.me
        await channel.set_permissions(everyone, view_channel=True, send_messages=False, read_message_history=True)
        await channel.set_permissions(unverified, view_channel=True, send_messages=False, read_message_history=True)
        await channel.set_permissions(verified, view_channel=False)
        await channel.set_permissions(user_role, view_channel=False)
        if bot_member is not None:
            await channel.set_permissions(bot_member, view_channel=True, send_messages=True, read_message_history=True)

        for guild_channel in guild.channels:
            if guild_channel.id == channel.id or (
                isinstance(guild_channel, discord.CategoryChannel) and guild_channel.name == "ВЕРИФИКАЦИЯ"
            ):
                continue
            await guild_channel.set_permissions(
                unverified,
                view_channel=False,
                send_messages=False,
                connect=False,
                speak=False,
                reason="Hide all non-verification channels from unverified members",
            )

        for member in guild.members:
            if member.bot:
                continue
            if verified not in member.roles and unverified not in member.roles:
                await member.add_roles(unverified, reason="Verification setup")
            if verified not in member.roles and user_role in member.roles:
                await member.remove_roles(user_role, reason="Verification required")

        messages = [message async for message in channel.history(limit=20) if message.author == bot.user]
        embed = _red_embed("Получение доступа", "Вам необходимо пройти процесс верификации, чтобы воспользоваться Discord-сервером в полном объёме и получить доступ ко всем функциям.\n\nЕсли кнопка не работает, обновите Discord до последней версии и попробуйте снова.")
        existing = next((message for message in messages if message.embeds and message.embeds[0].title in {"Верификация", "Получение доступа"}), None)
        if existing is None:
            await channel.send(embed=embed, view=VerificationView())
        else:
            await existing.edit(embed=embed, view=VerificationView())
    if not getattr(bot, "_verification_view_added", False):
        bot.add_view(VerificationView())
        bot._verification_view_added = True
    bot._verification_setup_done = True


async def handle_member_join(member: discord.Member) -> None:
    if member.bot:
        return
    configured = VERIFICATION_ROLE_IDS.get(member.guild.id, {})
    role = member.guild.get_role(configured.get("unverified", 0))
    if role is not None:
        await member.add_roles(role, reason="Новый участник ожидает верификацию")
