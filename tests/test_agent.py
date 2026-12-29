"""The agent writes a morning journal and keeps it cached."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from morning_note.agent import run_morning, set_demo_offset, status
from morning_note.journal import load_journal
from tests.helpers import TempData


class AgentTests(unittest.TestCase):
    def test_morning_run_writes_then_reuses_cache(self) -> None:
        with TempData():
            set_demo_offset(0)
            first = run_morning(force=False)
            second = run_morning(force=False)
            self.assertEqual(first["date"], second["date"])
            self.assertEqual(first["generated_at"], second["generated_at"])
            self.assertIsNotNone(load_journal(first["date"]))

    def test_status_reports_offline_without_connector(self) -> None:
        with TempData():
            with patch(
                "morning_note.agent.discover",
                return_value={
                    "available": False,
                    "mode": "offline",
                    "source": "offline",
                    "label": "Offline sample mode",
                },
            ):
                payload = status()
            self.assertTrue(payload["sample"])
            self.assertEqual(payload["connection"]["label"], "Offline sample mode")
            self.assertEqual(payload["person"], "Lina Park")


if __name__ == "__main__":
    unittest.main()
