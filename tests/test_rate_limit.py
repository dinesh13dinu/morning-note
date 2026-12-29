"""Manual regeneration is rate limited."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from morning_note.rate_limit import check_regen, record_regen
from tests.helpers import TempData

TZ = ZoneInfo("America/Los_Angeles")


class RateLimitTests(unittest.TestCase):
    def test_second_regen_is_blocked_during_cooldown(self) -> None:
        with TempData():
            start = datetime(2026, 12, 29, 8, 0, tzinfo=TZ)
            first = record_regen(start)
            self.assertTrue(first["allowed"] or first["remaining_today"] >= 0)
            blocked = check_regen(start + timedelta(minutes=1))
            self.assertFalse(blocked["allowed"])
            self.assertGreater(blocked["wait_seconds"], 0)
            later = check_regen(start + timedelta(minutes=16))
            self.assertTrue(later["allowed"])

    def test_daily_cap(self) -> None:
        with TempData():
            start = datetime(2026, 12, 29, 8, 0, tzinfo=TZ)
            record_regen(start)
            record_regen(start + timedelta(minutes=16))
            record_regen(start + timedelta(minutes=32))
            blocked = check_regen(start + timedelta(minutes=48))
            self.assertFalse(blocked["allowed"])
            self.assertEqual(blocked["remaining_today"], 0)


if __name__ == "__main__":
    unittest.main()
