import unittest
from datetime import datetime, timedelta, timezone

from bot.database.sqlite import SQLiteRepository
from bot.services.moderation_service import ModerationService


class ModerationServiceTests(unittest.TestCase):
    def test_warn_and_punishment_are_persisted(self):
        repository = SQLiteRepository()
        service = ModerationService(repository)
        now = datetime.now(timezone.utc)
        warning = service.warn(1, 10, 20, " нарушил правило ")
        punishment = service.create_punishment(1, 10, 20, "mute", " причина ", now + timedelta(hours=1))
        self.assertEqual(service.user_history(1, 20, now)[0][0].reason, "нарушил правило")
        self.assertEqual(punishment.reason, "причина")
        self.assertEqual(warning.guild_id, 1)
        repository.close()
