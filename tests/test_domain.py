import unittest

from bot.domain import parse_duration


class DurationTests(unittest.TestCase):
    def test_parses_minutes_hours_and_days(self):
        self.assertEqual(parse_duration("15m").delta.total_seconds(), 900)
        self.assertEqual(parse_duration("2h").delta.total_seconds(), 7200)
        self.assertEqual(parse_duration("3d").delta.total_seconds(), 259200)

    def test_rejects_invalid_duration(self):
        with self.assertRaises(ValueError):
            parse_duration("0m")
        with self.assertRaises(ValueError):
            parse_duration("forever")
