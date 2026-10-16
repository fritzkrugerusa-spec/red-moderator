import unittest

from bot.ui.embeds import RED, action_log, public_action


class EmbedTests(unittest.TestCase):
    def test_all_embed_payloads_are_red(self):
        self.assertEqual(public_action("мут", "@mod", "@user", "правило").color, RED)
        self.assertEqual(action_log("мут", 1, 2, "правило", "a-1").color, RED)

    def test_public_and_log_payloads_have_different_detail_levels(self):
        public = public_action("мут", "@mod", "@user", "правило", "30 минут")
        log = action_log("мут", 1, 2, "правило", "a-1", "30 минут")
        self.assertIn("Срок", public.description)
        self.assertGreater(len(log.fields), 3)
