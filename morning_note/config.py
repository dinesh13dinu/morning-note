"""Runtime configuration. No secrets live in this repository."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "static"
DATA_DIR = Path(os.environ.get("MORNING_NOTE_DATA", ROOT / "data"))

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))

TIMEZONE = os.environ.get("MORNING_NOTE_TZ", "America/Los_Angeles")
MORNING_HOUR = int(os.environ.get("MORNING_NOTE_HOUR", "7"))

# Cheap default. Override with CLAUDE_MODEL if needed.
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5")
CLAUDE_FALLBACK_MODELS = (
    "claude-haiku-4-5",
    "claude-sonnet-5-5",
    "claude-3-5-haiku-latest",
    "claude-3-5-sonnet-latest",
)
CLAUDE_MAX_TOKENS = int(os.environ.get("CLAUDE_MAX_TOKENS", "700"))

# Manual regeneration: one call every 15 minutes, at most 3 per day.
REGEN_COOLDOWN_SECONDS = int(os.environ.get("REGEN_COOLDOWN_SECONDS", "900"))
REGEN_DAILY_CAP = int(os.environ.get("REGEN_DAILY_CAP", "3"))

# Demo unlock code for the locked family handover. Sample data only.
FAMILY_UNLOCK_CODE = os.environ.get("FAMILY_UNLOCK_CODE", "cedar-wharf")

PERSON_NAME = "Lina Park"
FAMILY_NAME = "Jordan Park"
PLACE_NAME = "Cedar Wharf"

CHECK_WINDOW_HOURS = 6
SCHEDULER_INTERVAL_SECONDS = int(os.environ.get("SCHEDULER_INTERVAL_SECONDS", "30"))
