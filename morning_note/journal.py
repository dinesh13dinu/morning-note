"""Write a short morning journal from the previous day's sample messages."""

from __future__ import annotations

import json
import re
from typing import Any

from morning_note.clock import isoformat, now
from morning_note.config import (
    CLAUDE_FALLBACK_MODELS,
    CLAUDE_MAX_TOKENS,
    CLAUDE_MODEL,
    PERSON_NAME,
)
from morning_note.connector import call_claude, discover
from morning_note.sample_data import messages_for_iso
from morning_note.store import path_for, read_json, write_json

CHANNEL_LABEL = {
    "whatsapp": "WhatsApp",
    "instagram": "Instagram",
    "email": "Email",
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


def offline_journal(day_iso: str, messages: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Compose a journal from sample messages without calling a model."""
    messages = messages if messages is not None else messages_for_iso(day_iso)
    citations = []
    sentences = []
    for item in messages:
        channel = _channel_label(item["channel"])
        sender = item["from"]
        text = item["text"].strip()
        sentences.append(f"{sender} wrote on {channel}: {text}")
        citations.append(
            {
                "detail": text,
                "channel": item["channel"],
                "channel_label": channel,
                "from": sender,
                "message_id": item["id"],
                "sample": True,
            }
        )

    if not messages:
        body = (
            f"{PERSON_NAME} had a quiet day with no sample messages. "
            "The agent still opened the journal and noted the silence."
        )
        title = "A quiet day"
    else:
        title = _offline_title(messages)
        body = _offline_body(messages)

    return {
        "date": day_iso,
        "title": title,
        "body": body,
        "citations": citations,
        "message_count": len(messages),
        "mode": "offline",
        "mode_label": "Offline sample mode",
        "sample": True,
        "person": PERSON_NAME,
        "generated_at": isoformat(now()),
        "cached": True,
    }


def _offline_body(messages: list[dict[str, Any]]) -> str:
    channels = []
    for item in messages:
        label = _channel_label(item["channel"])
        if label not in channels:
            channels.append(label)
    channel_text = ", ".join(channels[:-1]) + (" and " + channels[-1] if len(channels) > 1 else channels[0])
    sentences = [
        f"Made-up sample journal for {PERSON_NAME}.",
        f"The agent read {len(messages)} sample messages from {channel_text}.",
    ]
    for item in messages:
        sender = item["from"].replace(" (sample)", "")
        text = item["text"].strip()
        if text[-1:] not in ".!?":
            text += "."
        if item["channel"] == "email":
            sentences.append(f"On email, {sender} wrote: {text}")
        elif item["channel"] == "instagram":
            sentences.append(f"On Instagram, {sender} shared: {text}")
        else:
            sentences.append(f"{sender} said on WhatsApp: {text}")
    sentences.append("Each citation below points back to the sample message it came from.")
    return " ".join(sentences)


def _offline_title(messages: list[dict[str, Any]]) -> str:
    blob = " ".join(item["text"].lower() for item in messages)
    if "heron" in blob or "tide" in blob:
        return "Fog, a heron, and a slow evening"
    if "soup" in blob:
        return "Soup on the stove"
    if "ferry" in blob or "library hold" in blob or "chapter four" in blob:
        return "A library hold and the ferry bench"
    if "clinic" in blob or "warm" in blob and "bread" in blob:
        return "A clinic morning and warm bread"
    if "projector" in blob or "movie night" in blob:
        return "Rain on the garden map"
    if "porch" in blob or "credits" in blob:
        return "Porch light and an early sleep"
    if "gloves" in blob or "first bed" in blob or "soil" in blob:
        return "Sunday soil and good tired"
    if "garden" in blob:
        return "Garden notes before noon"
    return "Notes from a sample day"


def _prompt(day_iso: str, messages: list[dict[str, Any]]) -> str:
    packed = json.dumps(messages, indent=2)
    return f"""You write a short morning journal for a fictional person.

Rules:
- Use only the sample messages below. Do not invent events.
- Write in simple plain English.
- Keep the journal to 2 or 3 short paragraphs.
- Do not use em dashes.
- Label the journal as made-up sample data.
- Return JSON only, with keys: title, body, citations.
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


def claude_journal(
    day_iso: str,
    messages: list[dict[str, Any]],
    connection: dict[str, Any],
) -> dict[str, Any]:
    prompt = _prompt(day_iso, messages)
    models = []
    for name in (CLAUDE_MODEL, *CLAUDE_FALLBACK_MODELS):
        if name not in models:
            models.append(name)
    last_error: Exception | None = None
    raw = ""
    used_model = models[0]
    for model in models:
        try:
            raw = call_claude(
                connection["gateway_base_url"],
                prompt,
                model=model,
                max_tokens=CLAUDE_MAX_TOKENS,
            )
            used_model = model
            last_error = None
            break
        except Exception as exc:  # noqa: BLE001 - try the next cheap model
            last_error = exc
            continue
    if last_error is not None:
        raise last_error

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
        clean_citations = offline_journal(day_iso, messages)["citations"]

    title = str(parsed.get("title") or "Morning note").replace("\u2014", ",").replace("\u2013", ",")
    body = str(parsed.get("body") or "").replace("\u2014", ",").replace("\u2013", ",")
    if "sample" not in body.lower():
        body = "Made-up sample journal. " + body

    return {
        "date": day_iso,
        "title": title,
        "body": body,
        "citations": clean_citations,
        "message_count": len(messages),
        "mode": "claude",
        "mode_label": "Claude via Sprites connector",
        "model": used_model,
        "sample": True,
        "person": PERSON_NAME,
        "generated_at": isoformat(now()),
        "cached": True,
        "connector_source": connection.get("source"),
    }


def generate_journal(day_iso: str, force: bool = False) -> dict[str, Any]:
    """Return a cached journal, or write one. Page views should call load, not this."""
    if not force:
        cached = load_journal(day_iso)
        if cached:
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
            journal["fallback_reason"] = f"Claude connector call failed: {exc}"
            journal["mode"] = "offline"
            journal["mode_label"] = "Offline sample mode"
    else:
        journal = offline_journal(day_iso, messages)
    journal["cached"] = True
    return save_journal(journal)


def seed_recent(today_iso: str, days: int = 5) -> list[dict[str, Any]]:
    """Fill past days from sample messages so the page is useful on first boot."""
    from datetime import date, timedelta

    year, month, day = (int(part) for part in today_iso.split("-"))
    today = date(year, month, day)
    written = []
    # Keep yesterday free for the morning run so Claude is used at most once a day.
    for offset in range(2, days + 2):
        day_iso = (today - timedelta(days=offset)).isoformat()
        existing = load_journal(day_iso)
        if existing:
            written.append(existing)
            continue
        journal = offline_journal(day_iso)
        written.append(save_journal(journal))
    return written
