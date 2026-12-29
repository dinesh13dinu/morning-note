"""Rate limit manual journal regeneration so page views stay cheap."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from morning_note.clock import isoformat, now, parse_iso
from morning_note.config import REGEN_COOLDOWN_SECONDS, REGEN_DAILY_CAP
from morning_note.store import path_for, read_json, write_json


def _state() -> dict[str, Any]:
    return read_json(path_for("rate_limit.json"), {"events": []})


def _save(state: dict[str, Any]) -> None:
    write_json(path_for("rate_limit.json"), state)


def _today_events(events: list[dict[str, str]], stamp: datetime) -> list[dict[str, str]]:
    day = stamp.date().isoformat()
    kept = []
    for event in events:
        try:
            when = parse_iso(event["at"])
        except (KeyError, ValueError):
            continue
        if when.date().isoformat() == day:
            kept.append(event)
    return kept


def check_regen(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = _state()
    events = _today_events(state.get("events", []), stamp)
    remaining_today = max(0, REGEN_DAILY_CAP - len(events))
    wait_seconds = 0
    allowed = remaining_today > 0
    reason = ""
    if events:
        last = parse_iso(events[-1]["at"])
        elapsed = (stamp - last).total_seconds()
        if elapsed < REGEN_COOLDOWN_SECONDS:
            allowed = False
            wait_seconds = int(REGEN_COOLDOWN_SECONDS - elapsed)
            reason = "Please wait a little before writing the journal again."
    if remaining_today <= 0:
        allowed = False
        reason = "The journal has already been rewritten enough times today."
        tomorrow = datetime.combine(stamp.date() + timedelta(days=1), datetime.min.time(), tzinfo=stamp.tzinfo)
        wait_seconds = max(wait_seconds, int((tomorrow - stamp).total_seconds()))
    return {
        "allowed": allowed,
        "reason": reason,
        "wait_seconds": wait_seconds,
        "remaining_today": remaining_today,
        "cooldown_seconds": REGEN_COOLDOWN_SECONDS,
        "daily_cap": REGEN_DAILY_CAP,
    }


def record_regen(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    verdict = check_regen(stamp)
    if not verdict["allowed"]:
        return verdict
    state = _state()
    events = _today_events(state.get("events", []), stamp)
    events.append({"at": isoformat(stamp)})
    _save({"events": events})
    return check_regen(stamp)
