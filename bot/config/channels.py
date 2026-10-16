"""Per-guild log channel IDs."""

# guild_id -> log name -> Discord channel ID
LOG_CHANNEL_IDS: dict[int, dict[str, int]] = {
    1560706575444742206: {
        "warn": 1560710204302168176,
        "mute": 1560710205917102223,
        "unmute": 1560710217262436412,
        "ban": 1560710219129036800,
        "unban": 1560710221368926248,
        "user": 1560710223625199788,
        "clear": 1560710225932193842,
        "technical": 1560710227509116950,
    }
}
