"""Connector discovery falls back when the gateway is missing."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from morning_note.connector import _from_gateway_list, discover


class ConnectorTests(unittest.TestCase):
    def test_gateway_list_finds_claude(self) -> None:
        payload = {
            "connections": [
                {
                    "provider": "claude",
                    "id": "conn_claude_123",
                    "gateway_base_url": "http://sprite.internal/v1/gateway/claude/conn_claude_123",
                }
            ]
        }
        found = _from_gateway_list(payload)
        self.assertIsNotNone(found)
        self.assertTrue(found["available"])
        self.assertIn("conn_claude_123", found["gateway_base_url"])

    def test_discover_falls_back_offline(self) -> None:
        env = {
            key: value
            for key, value in os.environ.items()
            if key
            not in {
                "ANTHROPIC_BASE_URL",
                "CLAUDE_GATEWAY_URL",
                "SPRITES_CLAUDE_GATEWAY",
                "SPRITES_GATEWAY_URL",
            }
        }
        with patch.dict(os.environ, env, clear=True):
            with patch("morning_note.connector._from_sprite_env", return_value=None):
                with patch("morning_note.connector._http_json", return_value=None):
                    found = discover()
        self.assertFalse(found["available"])
        self.assertEqual(found["mode"], "offline")
        self.assertEqual(found["label"], "Offline sample mode")

    def test_env_gateway_wins(self) -> None:
        with patch.dict(
            os.environ,
            {"ANTHROPIC_BASE_URL": "http://sprite.internal/v1/gateway/claude/conn_abc"},
            clear=False,
        ):
            found = discover()
        self.assertTrue(found["available"])
        self.assertEqual(found["source"], "env:ANTHROPIC_BASE_URL")


if __name__ == "__main__":
    unittest.main()
