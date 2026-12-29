"""Write a short morning journal from the previous day's sample messages."""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from morning_note.clock import isoformat, now
from morning_note.config import (
    CLAUDE_MAX_TOKENS,
    CLAUDE_MODEL,
    PERSON_NAME,
)
from morning_note.connector import call_claude, discover
from morning_note.sample_data import messages_for_iso
from morning_note.store import path_for, read_json, write_json

JOURNAL_VERSION = 3

CHANNEL_LABEL = {
    "whatsapp": "WhatsApp",
    "instagram": "Instagram",
    "email": "Email",
}

# First-person fallback entries, keyed by weekday. Monday is 1.
OFFLINE_ENTRIES: dict[int, dict[str, str]] = {
    1: {
        "title": "Fog over the harbor",
        "body": (
            "Noah asked if I wanted to walk the harbor at six. The tide was low, "
            "and the heron was back by the pier. I brought the thermos. The evening "
            "was quiet, and I needed that.\n\n"
            "Later I posted the fog over Cedar Wharf. Amira asked me to look at the "
            "garden notes before noon, and the library wrote that my hold is ready."
        ),
    },
    2: {
        "title": "Soup at Jordan's",
        "body": (
            "Jordan said soup was on the stove if I wanted to stop by after work. "
            "No pressure, just an open door. I told them I would come. It had been "
            "a long day, and I was okay.\n\n"
            "Noah tagged me in a night market story, all lanterns and rain on the "
            "awning. Amira wrote that the garden notes helped, and the bed map is clear now."
        ),
    },
    3: {
        "title": "A book on the ferry",
        "body": (
            "I picked up the library hold and read on the ferry bench. The wind "
            "smelled like salt, and I stayed with chapter four longer than I meant to.\n\n"
            "I posted the bench and the closed book. Harbor Clinic reminded me about "
            "Friday's visit, and I wrote back to confirm."
        ),
    },
    4: {
        "title": "Warm bread after the clinic",
        "body": (
            "Noah left a loaf at my door while the bread was still warm. I found it "
            "after the clinic and ate half with honey.\n\n"
            "Amira shared a photo of the finished garden beds and said I had mapped "
            "every row. The clinic wrote that the visit is done, and I can rest easy until next year."
        ),
    },
    5: {
        "title": "Rain on the garden map",
        "body": (
            "Jordan asked about a movie on the porch Saturday and offered to bring "
            "the projector. I posted the garden map after the rain. The ink ran a little, "
            "but the rows were still true.\n\n"
            "The library wrote to thank me for bringing the book back."
        ),
    },
    6: {
        "title": "A quiet night on the porch",
        "body": (
            "The porch movie was perfect. I fell asleep before the credits. Jordan "
            "said I needed the rest, and to call if the quiet gets heavy.\n\n"
            "Noah posted two mugs, one blanket, and the credits rolling. Amira asked "
            "if I wanted the first garden bed on Sunday morning."
        ),
    },
    7: {
        "title": "Morning in the garden",
        "body": (
            "I took the first bed and met Amira at eight with gloves. The soil was "
            "damp, and the work felt good.\n\n"
            "I posted the muddy gloves on the fence. Amira wrote back that the bed "
            "looks ready for seed."
        ),
    },
}


def journal_path(day_iso: str):
    return path_for("journals", f"{day_iso}.json")


def load_journal(day_iso: str) -> dict[str, Any] | None:
    payload = read_json(journal_path(day_iso), None)
    return payload if isinstance(payload, dict) else None


def list_journals() -> list[dict[str, Any]]:
    folder = path_for("journals")
    rows = []
    for path in sorted(folder.glob("*.json"), reverse=True):
        payload = read_json(path, None)
        if isinstance(payload, dict):
            rows.append(payload)
    return rows


def save_journal(journal: dict[str, Any]) -> dict[str, Any]:
    write_json(journal_path(journal["date"]), journal)
    return journal


def _channel_label(channel: str) -> str:
    return CHANNEL_LABEL.get(channel, channel.title())


def _weekday_key(day_iso: str) -> int:
    year, month, day = (int(part) for part in day_iso.split("-"))
    return date(year, month, day).weekday() + 1


def _citations_for(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    citations = []
    for item in messages:
        citations.append(
            {
                "detail": item["text"].strip(),
                "channel": item["channel"],
                "channel_label": _channel_label(item["channel"]),
                "from": item["from"],
                "message_id": item["id"],
                "sample": True,
            }
        )
    return citations


def offline_journal(day_iso: str, messages: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Compose a warm first-person journal without calling a model."""
    messages = messages if messages is not None else messages_for_iso(day_iso)
    entry = OFFLINE_ENTRIES.get(_weekday_key(day_iso), None)
    if not messages:
        title = "A quiet day"
        body = "The day was quiet. I kept to myself and let the evening come in slowly."
    elif entry:
        title = entry["title"]
        body = entry["body"]
    else:
        title = "A small day"
        body = "I kept a short note of the day and left the rest for morning."

    return {
        "date": day_iso,
        "title": title,
        "body": body,
        "citations": _citations_for(messages),
        "message_count": len(messages),
        "mode": "offline",
        "mode_label": "Offline sample mode",
        "sample": True,
        "person": PERSON_NAME,
        "generated_at": isoformat(now()),
        "cached": True,
        "version": JOURNAL_VERSION,
    }


def _prompt(day_iso: str, messages: list[dict[str, Any]]) -> str:
    packed = json.dumps(messages, indent=2)
    return f"""You write a short morning journal as Lina Park, a fictional person.

Rules:
- Write in the first person, warm and plain.
- Use only the sample messages below. Do not invent events.
- Keep the journal to 2 short paragraphs.
- Do not mention that you are an agent, a model, or a sample.
- Do not use em dashes.
- Return JSON only, with keys: title, body, citations.
- title should be short and natural, like a diary heading.
- citations is a list of objects with keys: detail, channel, from, message_id.
- Each citation must point at one sample message.

Person: {PERSON_NAME}
Journal date (the day being recorded): {day_iso}

Sample messages:
{packed}
"""


def _parse_model_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start : end + 1]
    payload = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("Journal JSON was not an object.")
    return payload


def _clean_text(value: str) -> str:
    return value.replace("\u2014", ",").replace("\u2013", ",").strip()


def claude_journal(
    day_iso: str,
    messages: list[dict[str, Any]],
    connection: dict[str, Any],
) -> dict[str, Any]:
    raw = call_claude(
        connection["gateway_base_url"],
        _prompt(day_iso, messages),
        model=CLAUDE_MODEL,
        max_tokens=CLAUDE_MAX_TOKENS,
    )
    parsed = _parse_model_json(raw)
    citations = parsed.get("citations") or []
    clean_citations = []
    by_id = {item["id"]: item for item in messages}
    for row in citations:
        if not isinstance(row, dict):
            continue
        message_id = str(row.get("message_id") or "")
        source = by_id.get(message_id)
        channel = (source or {}).get("channel") or row.get("channel") or ""
        clean_citations.append(
            {
                "detail": row.get("detail") or (source or {}).get("text") or "",
                "channel": channel,
                "channel_label": _channel_label(str(channel)),
                "from": (source or {}).get("from") or row.get("from") or "",
                "message_id": message_id,
                "sample": True,
            }
        )
    if not clean_citations:
        clean_citations = _citations_for(messages)

    title = _clean_text(str(parsed.get("title") or "Morning note"))
    body = _clean_text(str(parsed.get("body") or ""))
    if not body:
        raise RuntimeError("Claude returned an empty journal.")

    return {
        "date": day_iso,
        "title": title or "Morning note",
        "body": body,
        "citations": clean_citations,
        "message_count": len(messages),
        "mode": "claude",
        "mode_label": "Written with Claude",
        "model": CLAUDE_MODEL,
        "sample": True,
        "person": PERSON_NAME,
        "generated_at": isoformat(now()),
        "cached": True,
        "version": JOURNAL_VERSION,
        "connector_source": connection.get("source"),
    }


def _needs_refresh(cached: dict[str, Any] | None) -> bool:
    if not cached:
        return True
    return int(cached.get("version") or 0) < JOURNAL_VERSION


def generate_journal(day_iso: str, force: bool = False) -> dict[str, Any]:
    """Return a cached journal, or write one. Page views should call load, not this."""
    cached = load_journal(day_iso)
    if not force and cached and not _needs_refresh(cached):
        cached["cached"] = True
        return cached

    messages = messages_for_iso(day_iso)
    connection = discover()
    journal: dict[str, Any]
    if connection.get("available"):
        try:
            journal = claude_journal(day_iso, messages, connection)
        except Exception as exc:  # noqa: BLE001 - keep the demo running
            journal = offline_journal(day_iso, messages)
            journal["fallback_reason"] = "Claude was unavailable, so a sample journal was used."
            journal["fallback_detail"] = str(exc)
            journal["mode"] = "offline"
            journal["mode_label"] = "Offline sample mode"
    else:
        journal = offline_journal(day_iso, messages)
    journal["cached"] = True
    journal["version"] = JOURNAL_VERSION
    return save_journal(journal)


def seed_recent(today_iso: str, days: int = 5) -> list[dict[str, Any]]:
    """Fill past days from sample messages so the page is useful on first boot."""
    from datetime import timedelta

    year, month, day = (int(part) for part in today_iso.split("-"))
    today = date(year, month, day)
    written = []
    # Keep yesterday free for the morning run so Claude is used at most once a day.
    for offset in range(2, days + 2):
        day_iso = (today - timedelta(days=offset)).isoformat()
        existing = load_journal(day_iso)
        if existing and not _needs_refresh(existing):
            written.append(existing)
            continue
        journal = offline_journal(day_iso)
        written.append(save_journal(journal))
    return written
