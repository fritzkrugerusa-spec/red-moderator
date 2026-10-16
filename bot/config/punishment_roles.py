"""Per-guild punishment role IDs."""

# guild_id -> punishment name -> Discord role ID
PUNISHMENT_ROLE_IDS: dict[int, dict[str, int]] = {
    1560706575444742206: {
        "muted": 1560712043089236040,
        "banned": 1560712045039718420,
    }
}

PUNISHMENT_ROLE_LABELS = {
    "muted": "Muted",
    "banned": "Banned (ЧС проекта)",
    "rmute": "RMuted",
    "mod_locked": "Mod Locked",
    "private_banned": "Private Banned",
}
