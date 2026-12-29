"""The Morning Note agent: decide, act, cache, and keep a short log."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from morning_note.checkin import tick as checkin_tick
from morning_note.clock import isoformat, now, today_iso, yesterday_iso
from morning_note.config import MORNING_HOUR, PERSON_NAME
from morning_note.connector import discover
from morning_note.journal import JOURNAL_VERSION, generate_journal, load_journal, seed_recent
from morning_note.store import path_for, read_json, write_json


def demo_offset() -> int:
    payload = read_json(path_for("clock.json"), {"offset_seconds": 0})
    try:
        return int(payload.get("offset_seconds") or 0)
    except (TypeError, ValueError):
        return 0


def set_demo_offset(seconds: int) -> int:
    write_json(path_for("clock.json"), {"offset_seconds": int(seconds)})
    return int(seconds)


def add_demo_offset(seconds: int) -> int:
    return set_demo_offset(demo_offset() + int(seconds))


def agent_now() -> datetime:
    return now(demo_offset())


def log_event(kind: str, detail: str) -> None:
    path = path_for("agent_log.json")
    rows = read_json(path, [])
    if not isinstance(rows, list):
        rows = []
    rows.append({"at": isoformat(agent_now()), "kind": kind, "detail": detail})
    write_json(path, rows[-80:])


def read_log() -> list[dict[str, Any]]:
    rows = read_json(path_for("agent_log.json"), [])
    return rows if isinstance(rows, list) else []


def ensure_ready() -> None:
    stamp = agent_now()
    seed_recent(stamp.date().isoformat(), days=5)
    day_iso = yesterday_iso(demo_offset())
    existing = load_journal(day_iso)
    if not existing or int(existing.get("version") or 0) < JOURNAL_VERSION:
        run_morning(force=False)
    checkin_tick(stamp)


def run_morning(force: bool = False) -> dict[str, Any]:
    """Write yesterday's journal if it is missing. Cached journals are reused."""
    stamp = agent_now()
    day_iso = yesterday_iso(demo_offset())
    existing = load_journal(day_iso)
    if existing and not force and int(existing.get("version") or 0) >= JOURNAL_VERSION:
        log_event("morning_skip", f"Yesterday's journal was already written.")
        existing["cached"] = True
        return existing
    journal = generate_journal(day_iso, force=True)
    mode = journal.get("mode_label") or journal.get("mode")
    log_event(
        "morning_write",
        f"Wrote Lina's journal for {day_iso}.",
    )
    return journal


def maybe_run_morning() -> dict[str, Any] | None:
    stamp = agent_now()
    day_iso = yesterday_iso(demo_offset())
    existing = load_journal(day_iso)
    if existing and int(existing.get("version") or 0) >= JOURNAL_VERSION:
        return existing
    if stamp.hour < MORNING_HOUR and existing:
        return existing
    return run_morning(force=False)


def run_cycle() -> dict[str, Any]:
    """One agent pass: morning journal if due, then the weekly check-in."""
    ensure_ready()
    morning = maybe_run_morning()
    checkin = checkin_tick(agent_now())
    asked = [check["label"] for check in checkin["checks"] if check["status"] == "asked"]
    if asked:
        log_event("checkin_ask", "Asked Lina if she is okay.")
    if checkin.get("handover"):
        log_event("handover", "Prepared a locked note for Jordan after three missed checks.")
    connection = discover()
    return {
        "now": isoformat(agent_now()),
        "today": today_iso(demo_offset()),
        "morning": morning,
        "checkin": checkin,
        "connection": {
            "mode": connection.get("mode"),
            "available": connection.get("available"),
            "source": connection.get("source"),
            "label": connection.get("label")
            or ("Written with Claude" if connection.get("available") else "Offline sample mode"),
        },
    }


def status() -> dict[str, Any]:
    ensure_ready()
    connection = discover()
    yesterday = yesterday_iso(demo_offset())
    journal = load_journal(yesterday)
    return {
        "name": "Morning Note",
        "person": PERSON_NAME,
        "sample": True,
        "now": isoformat(agent_now()),
        "today": today_iso(demo_offset()),
        "yesterday": yesterday,
        "journal_ready": bool(journal),
        "connection": {
            "mode": connection.get("mode"),
            "available": bool(connection.get("available")),
            "source": connection.get("source"),
            "provider": connection.get("provider"),
            "label": (
                "Written with Claude"
                if connection.get("available")
                else "Offline sample mode"
            ),
        },
        "log": read_log()[-12:],
    }
