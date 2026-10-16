import unittest
from datetime import datetime, timedelta, timezone

from bot.database.models import PunishmentRecord, WarningRecord
from bot.database.sqlite import SQLiteRepository


class SQLiteRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repository = SQLiteRepository()
        self.now = datetime.now(timezone.utc)

    def tearDown(self):
        self.repository.close()

    def test_persists_warning_history_by_guild_and_user(self):
        self.repository.add_warning(WarningRecord("w-1", 1, 10, 20, "reason", self.now))
        self.repository.add_warning(WarningRecord("w-2", 1, 11, 20, "reason 2", self.now + timedelta(seconds=1)))
        self.repository.add_warning(WarningRecord("w-3", 2, 10, 20, "other guild", self.now))
        records = self.repository.list_warnings(1, 20)
        self.assertEqual([record.action_id for record in records], ["w-1", "w-2"])

    def test_lists_only_active_unexpired_punishments(self):
        self.repository.upsert_punishment(PunishmentRecord("p-1", 1, 10, 20, "mute", "reason", self.now + timedelta(hours=1)))
        self.repository.upsert_punishment(PunishmentRecord("p-2", 1, 10, 21, "mute", "expired", self.now - timedelta(minutes=1)))
        self.repository.upsert_punishment(PunishmentRecord("p-3", 1, 10, 22, "mute", "inactive", self.now + timedelta(hours=1), False))
        records = self.repository.list_active_punishments(self.now)
        self.assertEqual([record.action_id for record in records], ["p-1"])
