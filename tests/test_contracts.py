import unittest

from bot.commands.contracts import COMMANDS
from bot.moderation import hierarchy


class ContractTests(unittest.TestCase):
    def test_all_initial_commands_have_policy_entries(self):
        names = {command.name for command in COMMANDS}
        self.assertEqual(names, set(hierarchy.MINIMUM_ROLE_LEVEL))

    def test_reason_is_required_for_penalties(self):
        required = {command.name for command in COMMANDS if command.requires_reason}
        self.assertEqual(required, {"warn", "mute", "ban"})
