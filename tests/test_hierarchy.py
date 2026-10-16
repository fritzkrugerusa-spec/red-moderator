import unittest

from bot.moderation.hierarchy import can_target, can_use_command, highest_moderation_level


ROLES = {"junior_moderator": 10, "moderator": 20, "senior_moderator": 30}


class HierarchyTests(unittest.TestCase):
    def test_highest_role_and_cumulative_commands(self):
        self.assertEqual(highest_moderation_level({10, 20}, ROLES), 2)
        self.assertTrue(can_use_command("warn", {10}, ROLES))
        self.assertTrue(can_use_command("ban", {20}, ROLES))
        self.assertFalse(can_use_command("ban", {10}, ROLES))

    def test_equal_or_higher_target_is_protected(self):
        self.assertFalse(can_target(2, 2))
        self.assertFalse(can_target(2, 3))
        self.assertTrue(can_target(3, 2))
