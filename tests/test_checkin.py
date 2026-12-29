"""Weekly check-in: three misses prepare a locked handover."""

from __future__ import annotations

import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from morning_note.checkin import (
    all_missed,
    load_state,
    miss_current,
    public_state,
    release_demo_hold,
    reply_ok,
    reset_week,
    tick,
    unlock_handover,
)
from tests.helpers import TempData

TZ = ZoneInfo("America/Los_Angeles")


def stamp(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=TZ)


class CheckinTests(unittest.TestCase):
    def test_three_misses_prepare_locked_handover(self) -> None:
        with TempData():
            reset_week(stamp("2026-12-28T09:00:00"))
            release_demo_hold(stamp("2026-12-28T09:00:00"))
            miss_current(stamp("2026-12-28T10:30:00"))
            miss_current(stamp("2026-12-30T15:30:00"))
            state = miss_current(stamp("2027-01-01T19:30:00"))
            self.assertTrue(all(check["status"] == "missed" for check in state["checks"]))
            self.assertIsNotNone(state["handover"])
            self.assertTrue(state["handover"]["locked"])
            self.assertNotIn("note", state["handover"])
            opened = unlock_handover("cedar-wharf")
            self.assertIn("Jordan Park", opened["note"])
            self.assertIn("sample", opened["note"].lower())

    def test_one_reply_blocks_handover(self) -> None:
        with TempData():
            reset_week(stamp("2026-12-28T09:00:00"))
            release_demo_hold(stamp("2026-12-28T09:00:00"))
            miss_current(stamp("2026-12-28T10:30:00"))
            reply_ok(stamp("2026-12-30T15:30:00"))
            miss_current(stamp("2027-01-01T19:30:00"))
            state = public_state()
            self.assertTrue(state["week_ok"])
            self.assertIsNone(state["handover"])
            self.assertFalse(all_missed(load_state(stamp("2027-01-01T19:30:00"))))

    def test_wrong_family_code_stays_locked(self) -> None:
        with TempData():
            reset_week(stamp("2026-12-28T09:00:00"))
            release_demo_hold(stamp("2026-12-28T09:00:00"))
            miss_current(stamp("2026-12-28T10:30:00"))
            miss_current(stamp("2026-12-30T15:30:00"))
            miss_current(stamp("2027-01-01T19:30:00"))
            with self.assertRaises(ValueError):
                unlock_handover("wrong-code")

    def test_demo_miss_marks_one_check_at_a_time(self) -> None:
        with TempData():
            reset_week(stamp("2026-12-29T11:00:00"))
            first = miss_current(stamp("2026-12-29T11:00:00"))
            statuses = [check["status"] for check in first["checks"]]
            self.assertEqual(statuses, ["missed", "pending", "pending"])
            second = miss_current(stamp("2026-12-29T11:01:00"))
            self.assertEqual(
                [check["status"] for check in second["checks"]],
                ["missed", "missed", "pending"],
            )
            self.assertIsNone(second["handover"])

    def test_tick_asks_when_a_check_is_due(self) -> None:
        with TempData():
            reset_week(stamp("2026-12-28T09:00:00"))
            release_demo_hold(stamp("2026-12-28T09:00:00"))
            before = tick(stamp("2026-12-28T09:00:00"))
            self.assertEqual(before["checks"][0]["status"], "pending")
            after = tick(stamp("2026-12-28T10:05:00"))
            self.assertEqual(after["checks"][0]["status"], "asked")
            self.assertIn("okay", after["checks"][0]["question"].lower())


if __name__ == "__main__":
    unittest.main()
