"""Local, non-secret snapshot of provisioned guild IDs for future sync."""

from __future__ import annotations

import json
from pathlib import Path

from bot.config.channels import LOG_CHANNEL_IDS
from bot.config.punishment_roles import PUNISHMENT_ROLE_IDS
from bot.config.roles import DEFAULT_USER_ROLE_IDS, MODERATION_ROLE_IDS
from bot.config.verification import VERIFICATION_CHANNEL_IDS, VERIFICATION_ROLE_IDS


def save_registry_snapshot(path: str = "./data/guild_registry.json") -> None:
    snapshot = {}
    guild_ids = set(MODERATION_ROLE_IDS) | set(PUNISHMENT_ROLE_IDS) | set(VERIFICATION_ROLE_IDS) | set(LOG_CHANNEL_IDS)
    for guild_id in guild_ids:
        snapshot[str(guild_id)] = {
            "moderation_roles": MODERATION_ROLE_IDS.get(guild_id, {}),
            "punishment_roles": PUNISHMENT_ROLE_IDS.get(guild_id, {}),
            "user_role": DEFAULT_USER_ROLE_IDS.get(guild_id),
            "verification_roles": VERIFICATION_ROLE_IDS.get(guild_id, {}),
            "verification_channel": VERIFICATION_CHANNEL_IDS.get(guild_id),
            "log_channels": LOG_CHANNEL_IDS.get(guild_id, {}),
        }
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
