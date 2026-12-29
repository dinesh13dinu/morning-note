"""Journal writing, citations, cache, and offline fallback."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from morning_note.journal import generate_journal, list_journals, load_journal, offline_journal
from morning_note.sample_data import messages_for_iso
from tests.helpers import TempData


class JournalTests(unittest.TestCase):
    def test_offline_journal_uses_sample_messages_and_sources(self) -> None:
        day = "2026-12-28"
        messages = messages_for_iso(day)
        journal = offline_journal(day, messages)
        self.assertTrue(journal["sample"])
        self.assertEqual(journal["mode"], "offline")
        self.assertEqual(journal["message_count"], len(messages))
        self.assertGreaterEqual(len(journal["citations"]), 1)
        self.assertIn("I ", journal["body"])
        self.assertNotIn("wrote on WhatsApp", journal["body"])
        self.assertNotIn("The agent read", journal["body"])
        self.assertNotIn("Each citation", journal["body"])
        self.assertNotEqual(journal["title"], "Sunday soil and good tired")
        cited_ids = {row["message_id"] for row in journal["citations"]}
        source_ids = {row["id"] for row in messages}
        self.assertTrue(cited_ids.issubset(source_ids))
        channels = {row["channel"] for row in journal["citations"]}
        self.assertTrue(channels.issubset({"whatsapp", "instagram", "email"}))
        details = " ".join(row["detail"] for row in journal["citations"])
        for item in messages:
            self.assertIn(item["text"], details)

    def test_generate_caches_and_page_reads_do_not_rewrite(self) -> None:
        with TempData():
            first = generate_journal("2026-12-27")
            second = generate_journal("2026-12-27")
            self.assertEqual(first["generated_at"], second["generated_at"])
            cached = load_journal("2026-12-27")
            self.assertIsNotNone(cached)
            self.assertEqual(cached["title"], first["title"])
            self.assertEqual(len(list_journals()), 1)

    def test_force_rewrite_updates_cache(self) -> None:
        with TempData():
            first = generate_journal("2026-12-26")
            rewritten = generate_journal("2026-12-26", force=True)
            self.assertEqual(rewritten["date"], "2026-12-26")
            self.assertTrue(load_journal("2026-12-26"))
            self.assertEqual(first["date"], rewritten["date"])

    def test_claude_journal_keeps_first_person_and_sources(self) -> None:
        with TempData():
            fake = {
                "available": True,
                "mode": "claude",
                "gateway_base_url": "http://example.invalid/claude",
                "source": "test",
            }
            payload = {
                "title": "Fog over the harbor",
                "body": "I walked the harbor with Noah. The evening was quiet, and I needed that.",
                "citations": [
                    {
                        "detail": "Harbor walk at 6?",
                        "channel": "whatsapp",
                        "from": "Noah Ellis (sample)",
                        "message_id": "wa-101",
                    }
                ],
            }
            with patch("morning_note.journal.discover", return_value=fake):
                with patch(
                    "morning_note.journal.call_claude",
                    return_value=__import__("json").dumps(payload),
                ):
                    journal = generate_journal("2026-12-28", force=True)
            self.assertEqual(journal["mode"], "claude")
            self.assertEqual(journal["mode_label"], "Written with Claude")
            self.assertIn("I walked", journal["body"])
            self.assertGreaterEqual(len(journal["citations"]), 1)

    def test_claude_failure_falls_back_to_offline(self) -> None:
        with TempData():
            fake = {
                "available": True,
                "mode": "claude",
                "gateway_base_url": "http://example.invalid/claude",
                "source": "test",
            }
            with patch("morning_note.journal.discover", return_value=fake):
                with patch(
                    "morning_note.journal.claude_journal",
                    side_effect=RuntimeError("gateway down"),
                ):
                    journal = generate_journal("2026-12-25", force=True)
            self.assertEqual(journal["mode"], "offline")
            self.assertIn("Offline sample mode", journal["mode_label"])
            self.assertIn("sample journal", journal.get("fallback_reason", "").lower())
            self.assertIn("I ", journal["body"])
            self.assertNotIn("gateway down", journal["body"])


if __name__ == "__main__":
    unittest.main()
