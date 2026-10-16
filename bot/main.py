"""Bot entry point.

Discord is imported lazily so pure policy tests can run without credentials or
the Discord package installed.
"""

from __future__ import annotations

import sys
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import discord


def build_bot():
    import discord

    intents = discord.Intents.default()
    intents.members = True
    bot = discord.Client(intents=intents)
    bot.tree = discord.app_commands.CommandTree(bot)
    return bot


def start_health_server() -> ThreadingHTTPServer:
    """Expose a tiny Render-compatible health endpoint in a daemon thread."""
    port = int(os.getenv("PORT", "10000"))

    class HealthHandler(BaseHTTPRequestHandler):
        def _health_response(self, include_body: bool) -> None:
            if self.path.split("?", 1)[0] != "/health":
                self.send_response(404)
                self.end_headers()
                return
            body = json.dumps({"status": "ok", "service": "red-moderation-bot"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if include_body:
                self.wfile.write(body)

        def do_GET(self):  # noqa: N802 - stdlib HTTP handler API
            self._health_response(include_body=True)

        def do_HEAD(self):  # noqa: N802 - monitoring services commonly use HEAD
            self._health_response(include_body=False)

        def log_message(self, format, *args):  # noqa: A002 - stdlib API
            return

    server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
    Thread(target=server.serve_forever, name="health-server", daemon=True).start()
    print(f"Health endpoint запущен: http://0.0.0.0:{port}/health")
    return server


def main() -> None:
    from dotenv import load_dotenv
    from bot.config.settings import required_env
    from bot.discord_runtime import register_commands
    from bot.config.roles import DEFAULT_USER_ROLE_IDS
    from bot.setup_channels import ensure_log_channels
    from bot.server_structure import ensure_log_permissions, ensure_server_structure
    from bot.guild_provisioning import ensure_punishment_permissions, ensure_server_roles
    from bot.guild_registry import save_registry_snapshot
    from bot.verification import ensure_verification_setup, handle_member_join

    load_dotenv()
    start_health_server()
    bot = build_bot()
    register_commands(bot)
    sync_once = "--sync" in sys.argv

    async def provision_all_guilds() -> None:
        """Run the complete idempotent setup after startup or guild join."""
        await ensure_server_roles(bot)
        await ensure_log_channels(bot)
        await ensure_verification_setup(bot)
        await ensure_server_structure(bot)
        await ensure_log_permissions(bot)
        await ensure_punishment_permissions(bot)
        save_registry_snapshot()

    def reset_provisioning_state() -> None:
        for attribute in (
            "_server_roles_setup_done",
            "_punishment_permissions_setup_done",
            "_server_structure_setup_done",
            "_log_permissions_setup_done",
            "_verification_setup_started",
            "_verification_setup_done",
        ):
            setattr(bot, attribute, False)

    bot.provision_all_guilds = provision_all_guilds
    bot.reset_provisioning_state = reset_provisioning_state

    @bot.event
    async def on_ready():
        nonlocal sync_once
        await provision_all_guilds()
        if sync_once:
            for guild in bot.guilds:
                bot.tree.copy_global_to(guild=guild)
                await bot.tree.sync(guild=guild)
            sync_once = False
            print(f"Команды синхронизированы для серверов: {len(bot.guilds)}")
        print(f"Бот запущен: {bot.user} | серверов: {len(bot.guilds)}")

    @bot.event
    async def on_guild_join(guild: discord.Guild):
        """Provision a server immediately when the bot is invited to it."""
        reset_provisioning_state()
        await provision_all_guilds()
        
        # Автоматическая синхронизация команд и приложений для нового сервера
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
        
        print(f"Настроен новый сервер и синхронизированы команды: {guild.name} ({guild.id})")

    @bot.event
    async def on_member_join(member: discord.Member):
        await handle_member_join(member)

    @bot.event
    async def on_member_update(before: discord.Member, after: discord.Member):
        if after.bot:
            return
        from bot.config.roles import MODERATION_ROLE_IDS

        moderation_ids = set(MODERATION_ROLE_IDS.get(after.guild.id, {}).values())
        added_moderation = {role.id for role in after.roles} - {role.id for role in before.roles}
        user_role_id = DEFAULT_USER_ROLE_IDS.get(after.guild.id)
        user_role = after.guild.get_role(user_role_id) if user_role_id else None
        if added_moderation & moderation_ids and user_role is not None and user_role in after.roles:
            await after.remove_roles(user_role, reason="Замена роли Пользователь на служебную роль")

    bot.run(required_env("DISCORD_TOKEN"))


if __name__ == "__main__":
    main()
