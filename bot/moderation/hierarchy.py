"""Pure moderation hierarchy policy.

Discord role IDs are supplied by the guild-specific configuration at runtime.
"""

from __future__ import annotations

from collections.abc import Mapping, Set

ROLE_LEVELS: dict[str, int] = {
    "junior_moderator": 1,
    "moderator": 2,
    "senior_moderator": 3,
    "moderation_curator": 4,
    "deputy_chief_moderator": 5,
    "chief_moderator": 6,
    "chief_moderators_curator": 7,
    "deputy_head_moderators": 8,
    "head_moderators": 9,
}

MINIMUM_ROLE_LEVEL: dict[str, int] = {
    "user": 1,
    "warn": 1,
    "mute": 1,
    "unmute": 1,
    "clear_one": 1,
    "ban": 2,
    "unban": 2,
    "clear_massive": 3,
    "setnick": 1,
    "sync": 7,
    "sync_all": 7,
    "delete_role": 7,
    "aban": 5,
    "unaban": 5,
    "gban": 7,
    "gunban": 7,
    "clear_member": 3,
    "backfill_roles": 8,
    "changenorma": 7,
    "editfaq": 7,
    "givecoins": 4,
    "gender": 1,
    "mod_lock": 6,
    "mod_unlock": 6,
    "modstats": 3,
    "post_set": 7,
    "post_remove": 7,
    "post_gset": 8,
    "post_gremove": 8,
    "private_ban": 4,
    "private_unban": 4,
    "private_gban": 7,
    "private_gunban": 7,
    "private_change": 4,
    "private_owner": 4,
    "punish": 2,
    "rmute": 3,
    "unrmute": 3,
    "unwarn": 4,
    "sync_player": 8,
    "link": 8,
    "unlink": 8,
}


def highest_moderation_level(member_role_ids: Set[int], configured_roles: Mapping[str, int]) -> int:
    levels = [ROLE_LEVELS[name] for name, role_id in configured_roles.items() if role_id in member_role_ids]
    return max(levels, default=0)


def can_use_command(command_name: str, member_role_ids: Set[int], configured_roles: Mapping[str, int]) -> bool:
    required = MINIMUM_ROLE_LEVEL.get(command_name)
    return required is not None and highest_moderation_level(member_role_ids, configured_roles) >= required


def can_target(actor_level: int, target_moderation_level: int) -> bool:
    """A moderator may not punish an equal or higher moderation level."""

    return actor_level > target_moderation_level
