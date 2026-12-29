"""Clock helpers, including a demo offset for the weekly check-in."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from morning_note.config import TIMEZONE


def tz() -> ZoneInfo:
    return ZoneInfo(TIMEZONE)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def now(offset_seconds: int = 0) -> datetime:
    return (utcnow() + timedelta(seconds=offset_seconds)).astimezone(tz())


def today_iso(offset_seconds: int = 0) -> str:
    return now(offset_seconds).date().isoformat()


def yesterday_iso(offset_seconds: int = 0) -> str:
    return (now(offset_seconds).date() - timedelta(days=1)).isoformat()


def parse_iso(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=tz())
    return stamp.astimezone(tz())


def isoformat(stamp: datetime) -> str:
    return stamp.astimezone(tz()).isoformat(timespec="seconds")
