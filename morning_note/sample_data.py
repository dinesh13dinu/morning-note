"""Clearly labeled made-up messages. No real people."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

# Each template is keyed by days before "today". Day 1 is yesterday.
# All names, places, and messages are fictional sample data.

DAY_TEMPLATES: dict[int, list[dict[str, str]]] = {
    1: [
        {
            "id": "wa-101",
            "channel": "whatsapp",
            "from": "Noah Ellis (sample)",
            "text": "Harbor walk at 6? The tide was low and the heron was back by the pier.",
        },
        {
            "id": "wa-102",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "Yes. I brought the thermos. Quiet evening. I needed that.",
        },
        {
            "id": "ig-201",
            "channel": "instagram",
            "from": "Lina Park (sample)",
            "text": "Posted a photo of fog over Cedar Wharf with the caption: slow Sunday light.",
        },
        {
            "id": "em-301",
            "channel": "email",
            "from": "Amira Sol (sample)",
            "text": "Subject: Monday draft. Can you look at the community garden notes before noon?",
        },
        {
            "id": "em-302",
            "channel": "email",
            "from": "Cedar Wharf Library (sample)",
            "text": "Hold ready: The Left Hand of Darkness. Pick up by Thursday.",
        },
    ],
    2: [
        {
            "id": "wa-111",
            "channel": "whatsapp",
            "from": "Jordan Park (sample)",
            "text": "Soup is on the stove if you stop by after work. No pressure.",
        },
        {
            "id": "wa-112",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "I will come by. Long day, but I am okay.",
        },
        {
            "id": "ig-211",
            "channel": "instagram",
            "from": "Noah Ellis (sample)",
            "text": "Tagged Lina in a story from the night market: lanterns, dumplings, rain on the awning.",
        },
        {
            "id": "em-311",
            "channel": "email",
            "from": "Amira Sol (sample)",
            "text": "Subject: Garden notes. Thank you. The bed map is clear now.",
        },
    ],
    3: [
        {
            "id": "wa-121",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "Picked up the library hold. Reading on the ferry bench.",
        },
        {
            "id": "ig-221",
            "channel": "instagram",
            "from": "Lina Park (sample)",
            "text": "Posted the ferry bench and a closed book: chapter four, salt wind.",
        },
        {
            "id": "em-321",
            "channel": "email",
            "from": "Harbor Clinic (sample)",
            "text": "Reminder: annual visit on Friday at 9:30. Reply YES to confirm.",
        },
        {
            "id": "em-322",
            "channel": "email",
            "from": "Lina Park (sample)",
            "text": "YES. Confirmed the Friday visit.",
        },
    ],
    4: [
        {
            "id": "wa-131",
            "channel": "whatsapp",
            "from": "Noah Ellis (sample)",
            "text": "Market bread is still warm. I left a loaf at your door.",
        },
        {
            "id": "wa-132",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "Found it. Thank you. Ate half with honey after the clinic.",
        },
        {
            "id": "ig-231",
            "channel": "instagram",
            "from": "Amira Sol (sample)",
            "text": "Shared a photo of the finished garden beds and wrote: Lina mapped every row.",
        },
        {
            "id": "em-331",
            "channel": "email",
            "from": "Harbor Clinic (sample)",
            "text": "Visit complete. Next reminder in twelve months. Take care.",
        },
    ],
    5: [
        {
            "id": "wa-141",
            "channel": "whatsapp",
            "from": "Jordan Park (sample)",
            "text": "Movie night Saturday? I can bring the projector to the porch.",
        },
        {
            "id": "ig-241",
            "channel": "instagram",
            "from": "Lina Park (sample)",
            "text": "Posted rain on the garden map: ink ran, rows still true.",
        },
        {
            "id": "em-341",
            "channel": "email",
            "from": "Cedar Wharf Library (sample)",
            "text": "You returned The Left Hand of Darkness. Thank you.",
        },
    ],
    6: [
        {
            "id": "wa-151",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "Porch movie was perfect. Fell asleep before the credits.",
        },
        {
            "id": "wa-152",
            "channel": "whatsapp",
            "from": "Jordan Park (sample)",
            "text": "You needed the rest. Call me this week if the quiet gets heavy.",
        },
        {
            "id": "ig-251",
            "channel": "instagram",
            "from": "Noah Ellis (sample)",
            "text": "Story from the porch: two mugs, one blanket, credits rolling.",
        },
        {
            "id": "em-351",
            "channel": "email",
            "from": "Amira Sol (sample)",
            "text": "Subject: Next volunteer morning. Sunday at 8 if you want the first bed.",
        },
    ],
    7: [
        {
            "id": "wa-161",
            "channel": "whatsapp",
            "from": "Lina Park (sample)",
            "text": "First bed is mine. See you at 8 with gloves.",
        },
        {
            "id": "ig-261",
            "channel": "instagram",
            "from": "Lina Park (sample)",
            "text": "Posted muddy gloves on the fence: Sunday soil, good tired.",
        },
        {
            "id": "em-361",
            "channel": "email",
            "from": "Amira Sol (sample)",
            "text": "Subject: Thank you. The first bed looks ready for seed.",
        },
    ],
}


def messages_for(day: date) -> list[dict[str, Any]]:
    """Return sample messages for a calendar day, keyed by weekday."""
    # Monday uses template 1, Sunday uses template 7.
    key = day.weekday() + 1
    rows = []
    for item in DAY_TEMPLATES[key]:
        rows.append(
            {
                **item,
                "date": day.isoformat(),
                "sample": True,
                "label": "Made-up sample data",
            }
        )
    return rows


def messages_for_iso(day_iso: str) -> list[dict[str, Any]]:
    year, month, day = (int(part) for part in day_iso.split("-"))
    return messages_for(date(year, month, day))


def recent_days(today: date, count: int = 7) -> list[str]:
    return [(today - timedelta(days=offset)).isoformat() for offset in range(1, count + 1)]
