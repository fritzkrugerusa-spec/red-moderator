"""Guild role configuration.

Replace the placeholder IDs per guild. Secrets do not belong in this module.
"""

MODERATION_ROLE_NAMES = (
    "junior_moderator",
    "moderator",
    "senior_moderator",
    "moderation_curator",
    "deputy_chief_moderator",
    "chief_moderator",
    "chief_moderators_curator",
    "deputy_head_moderators",
    "head_moderators",
)

MODERATION_ROLE_LABELS: dict[str, str] = {
    "junior_moderator": "Младший модератор",
    "moderator": "Модератор",
    "senior_moderator": "Старший модератор",
    "moderation_curator": "Куратор модерации",
    "deputy_chief_moderator": "Зам. главного модератора",
    "chief_moderator": "Главный модератор",
    "chief_moderators_curator": "Куратор главных модераторов",
    "deputy_head_moderators": "Зам. руководителя модераторов",
    "head_moderators": "Руководитель модераторов",
}

# guild_id -> role name -> Discord role ID
MODERATION_ROLE_IDS: dict[int, dict[str, int]] = {
    1560706575444742206: {
        "junior_moderator": 1560712024248418374,
        "moderator": 1560712026072944691,
        "senior_moderator": 1560712027738083420,
        "moderation_curator": 1560712029809942649,
        "deputy_chief_moderator": 1560712031425003676,
        "chief_moderator": 1560712033496998049,
        "chief_moderators_curator": 1560712035220848732,
        "deputy_head_moderators": 1560712036873412642,
        "head_moderators": 1560712039163498717,
    }
}

DEFAULT_USER_ROLE_IDS: dict[int, int] = {
    1560706575444742206: 1560712040929296394,
}
