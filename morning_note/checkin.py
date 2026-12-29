"""Weekly check-in: three spread-out asks, then a locked family handover."""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timedelta
from typing import Any

from morning_note.clock import isoformat, now, parse_iso
from morning_note.config import (
    CHECK_WINDOW_HOURS,
    FAMILY_NAME,
    FAMILY_UNLOCK_CODE,
    PERSON_NAME,
)
from morning_note.store import path_for, read_json, write_json

# Monday 10:00, Wednesday 15:00, Friday 19:00.
CHECK_PLAN = (
    {"id": 1, "weekday": 0, "hour": 10, "minute": 0, "label": "Monday morning"},
    {"id": 2, "weekday": 2, "hour": 15, "minute": 0, "label": "Wednesday afternoon"},
    {"id": 3, "weekday": 4, "hour": 19, "minute": 0, "label": "Friday evening"},
)


def state_path():
    return path_for("checkin.json")


def week_start_for(stamp: datetime) -> datetime:
    local = stamp.astimezone(stamp.tzinfo)
    monday = local.date() - timedelta(days=local.weekday())
    return datetime(monday.year, monday.month, monday.day, tzinfo=local.tzinfo)


def planned_time(week_start: datetime, plan: dict[str, Any]) -> datetime:
    day = week_start + timedelta(days=plan["weekday"])
    return day.replace(hour=plan["hour"], minute=plan["minute"], second=0, microsecond=0)


def empty_week(stamp: datetime) -> dict[str, Any]:
    start = week_start_for(stamp)
    checks = []
    for plan in CHECK_PLAN:
        when = planned_time(start, plan)
        checks.append(
            {
                "id": plan["id"],
                "label": plan["label"],
                "due_at": isoformat(when),
                "window_ends_at": isoformat(when + timedelta(hours=CHECK_WINDOW_HOURS)),
                "status": "pending",
                "asked_at": None,
                "resolved_at": None,
                "question": f"{PERSON_NAME}, are you okay?",
            }
        )
    return {
        "week_start": start.date().isoformat(),
        "person": PERSON_NAME,
        "family": FAMILY_NAME,
        "sample": True,
        "checks": checks,
        "handover": None,
        "week_ok": False,
        # The public page starts in demo hold so a visitor can try the three checks
        # on any weekday. A scheduled Sprite run clears this and uses the real clock.
        "demo_hold": True,
    }


def load_state(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = read_json(state_path(), None)
    start = week_start_for(stamp).date().isoformat()
    if not isinstance(state, dict) or state.get("week_start") != start:
        state = empty_week(stamp)
        save_state(state)
    return state


def save_state(state: dict[str, Any]) -> dict[str, Any]:
    write_json(state_path(), state)
    return state


def _derive_key(code: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, 120_000, dklen=32)


def lock_text(plaintext: str, code: str = FAMILY_UNLOCK_CODE) -> dict[str, str]:
    salt = os.urandom(16)
    nonce = os.urandom(16)
    key = _derive_key(code, salt)
    data = plaintext.encode("utf-8")
    stream = hashlib.sha256(key + nonce).digest()
    while len(stream) < len(data):
        stream += hashlib.sha256(stream[-32:] + key).digest()
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
    return {
        "salt": salt.hex(),
        "nonce": nonce.hex(),
        "ciphertext": cipher.hex(),
        "tag": tag,
    }


def unlock_text(blob: dict[str, str], code: str) -> str:
    salt = bytes.fromhex(blob["salt"])
    nonce = bytes.fromhex(blob["nonce"])
    cipher = bytes.fromhex(blob["ciphertext"])
    key = _derive_key(code, salt)
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, blob["tag"]):
        raise ValueError("That family code did not open the handover.")
    stream = hashlib.sha256(key + nonce).digest()
    while len(stream) < len(cipher):
        stream += hashlib.sha256(stream[-32:] + key).digest()
    plain = bytes(a ^ b for a, b in zip(cipher, stream))
    return plain.decode("utf-8")


def handover_note(state: dict[str, Any]) -> str:
    missed = [check["label"] for check in state["checks"] if check["status"] == "missed"]
    lines = [
        "A note for the family",
        "This is made-up sample data. Lina Park is not a real person.",
        f"Please check on {PERSON_NAME}.",
        f"This note is for {FAMILY_NAME}.",
        "She missed all three weekly check-ins:",
        *[f"{label}" for label in missed],
        "Please reach out in person. Morning Note prepared this note.",
    ]
    return "\n".join(lines)


def prepare_handover(state: dict[str, Any], stamp: datetime) -> dict[str, Any]:
    note = handover_note(state)
    state["handover"] = {
        "locked": True,
        "prepared_at": isoformat(stamp),
        "family": FAMILY_NAME,
        "sample": True,
        "public_status": (
            f"A note for {FAMILY_NAME} is ready. "
            "It stays locked until a family member opens it."
        ),
        "blob": lock_text(note),
    }
    return state


def all_missed(state: dict[str, Any]) -> bool:
    return all(check["status"] == "missed" for check in state["checks"])


def any_replied(state: dict[str, Any]) -> bool:
    return any(check["status"] == "replied" for check in state["checks"])


def tick(stamp: datetime | None = None) -> dict[str, Any]:
    """Advance check-in state from the clock. The agent asks, waits, then decides."""
    stamp = stamp or now()
    state = load_state(stamp)
    if state.get("demo_hold"):
        return public_state(state)
    changed = False
    for check in state["checks"]:
        due = parse_iso(check["due_at"])
        window_end = parse_iso(check["window_ends_at"])
        if check["status"] == "pending" and stamp >= due:
            check["status"] = "asked"
            check["asked_at"] = isoformat(stamp)
            changed = True
        if check["status"] == "asked" and stamp >= window_end:
            check["status"] = "missed"
            check["resolved_at"] = isoformat(stamp)
            changed = True
    if any_replied(state):
        state["week_ok"] = True
        if state.get("handover"):
            state["handover"] = None
            changed = True
    elif all_missed(state) and not state.get("handover"):
        prepare_handover(state, stamp)
        changed = True
    if changed:
        save_state(state)
    return public_state(state)


def release_demo_hold(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = load_state(stamp)
    state["demo_hold"] = False
    save_state(state)
    return state


def reply_ok(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = load_state(stamp)
    if not state.get("demo_hold"):
        tick(stamp)
        state = load_state(stamp)
    open_check = next((check for check in state["checks"] if check["status"] == "asked"), None)
    if open_check is None:
        open_check = next((check for check in state["checks"] if check["status"] == "pending"), None)
        if open_check is not None:
            open_check["status"] = "asked"
            open_check["asked_at"] = isoformat(stamp)
    if open_check is None:
        return public_state(state)
    open_check["status"] = "replied"
    open_check["resolved_at"] = isoformat(stamp)
    state["week_ok"] = True
    state["handover"] = None
    save_state(state)
    return public_state(state)


def miss_current(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = load_state(stamp)
    if not state.get("demo_hold"):
        tick(stamp)
        state = load_state(stamp)
    open_check = next((check for check in state["checks"] if check["status"] == "asked"), None)
    if open_check is None:
        pending = next((check for check in state["checks"] if check["status"] == "pending"), None)
        if pending is not None:
            pending["status"] = "asked"
            pending["asked_at"] = isoformat(stamp)
            open_check = pending
    if open_check is not None:
        open_check["status"] = "missed"
        open_check["resolved_at"] = isoformat(stamp)
    if all_missed(state) and not any_replied(state):
        prepare_handover(state, stamp)
    save_state(state)
    return public_state(state)


def reset_week(stamp: datetime | None = None) -> dict[str, Any]:
    stamp = stamp or now()
    state = empty_week(stamp)
    save_state(state)
    return public_state(state)


def public_state(state: dict[str, Any] | None = None) -> dict[str, Any]:
    state = state or load_state()
    handover = state.get("handover")
    public_handover = None
    if handover:
        public_handover = {
            "locked": True,
            "prepared_at": handover.get("prepared_at"),
            "family": handover.get("family"),
            "sample": True,
            "public_status": handover.get("public_status"),
        }
    return {
        "week_start": state["week_start"],
        "person": state["person"],
        "family": state["family"],
        "sample": True,
        "week_ok": state.get("week_ok", False),
        "checks": state["checks"],
        "handover": public_handover,
        "demo_hold": bool(state.get("demo_hold")),
        "demo_unlock_hint": "Sample family code: cedar-wharf",
    }


def unlock_handover(code: str) -> dict[str, Any]:
    state = load_state()
    handover = state.get("handover")
    if not handover:
        raise ValueError("No handover is waiting.")
    text = unlock_text(handover["blob"], code)
    return {
        "locked": False,
        "family": FAMILY_NAME,
        "sample": True,
        "note": text,
    }
