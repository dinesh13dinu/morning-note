"""Discover the Sprites Claude connector at runtime. Never stores an API key."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

GATEWAY_LIST_URLS = (
    "http://sprite.internal/v1/gateway/list",
    "https://api.sprites.dev/v1/gateway/list",
)

PROVIDER_HINTS = ("claude", "anthropic")


def _http_json(url: str, timeout: float = 2.5) -> Any | None:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _looks_like_claude(entry: dict[str, Any]) -> bool:
    blob = " ".join(
        str(entry.get(key, "")).lower()
        for key in ("provider", "name", "id", "slug", "kind", "label", "service")
    )
    return any(hint in blob for hint in PROVIDER_HINTS)


def _gateway_from_entry(entry: dict[str, Any]) -> str | None:
    for key in ("gateway_base_url", "gateway_url", "base_url", "url"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.rstrip("/")
    connection_id = entry.get("connection_id") or entry.get("id")
    provider = (entry.get("provider") or entry.get("name") or "claude").lower()
    if connection_id:
        if "sprite.internal" in os.environ.get("SPRITES_GATEWAY_HOST", "sprite.internal"):
            host = "http://sprite.internal/v1/gateway"
        else:
            host = "http://sprite.internal/v1/gateway"
        return f"{host}/{provider}/{connection_id}"
    return None


def _from_gateway_list(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None
    buckets = []
    for key in ("connections", "connected", "connectors", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            buckets.extend(value)
    if isinstance(payload.get("connection"), dict):
        buckets.append(payload["connection"])
    for entry in buckets:
        if isinstance(entry, dict) and _looks_like_claude(entry):
            gateway = _gateway_from_entry(entry)
            if gateway:
                return {
                    "available": True,
                    "source": "gateway_list",
                    "provider": entry.get("provider") or entry.get("name") or "claude",
                    "connection_id": entry.get("connection_id") or entry.get("id"),
                    "gateway_base_url": gateway,
                    "mode": "claude",
                }
    return None


def _from_sprite_env() -> dict[str, Any] | None:
    binary = shutil.which("sprite-env")
    if not binary:
        return None
    for query in ("claude", "anthropic"):
        try:
            result = subprocess.run(
                [binary, "connectors", "find", query],
                check=False,
                capture_output=True,
                text=True,
                timeout=4,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode != 0 or not result.stdout.strip():
            continue
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            continue
        if payload.get("match") != "connected":
            continue
        connector = payload.get("connector") or {}
        gateway = connector.get("gateway_base_url")
        if gateway:
            return {
                "available": True,
                "source": "sprite-env",
                "provider": connector.get("provider") or query,
                "connection_id": connector.get("id") or connector.get("connection_id"),
                "gateway_base_url": str(gateway).rstrip("/"),
                "mode": "claude",
            }
    return None


def _from_env() -> dict[str, Any] | None:
    for key in (
        "ANTHROPIC_BASE_URL",
        "CLAUDE_GATEWAY_URL",
        "SPRITES_CLAUDE_GATEWAY",
        "SPRITES_GATEWAY_URL",
    ):
        value = os.environ.get(key, "").strip()
        if value:
            return {
                "available": True,
                "source": f"env:{key}",
                "provider": "claude",
                "connection_id": os.environ.get("SPRITES_CONNECTION_ID"),
                "gateway_base_url": value.rstrip("/"),
                "mode": "claude",
            }
    return None


def discover() -> dict[str, Any]:
    """Find a Claude connector. Fall back to labeled offline sample mode."""
    found = _from_env()
    if found:
        return found
    found = _from_sprite_env()
    if found:
        return found
    for url in GATEWAY_LIST_URLS:
        payload = _http_json(url)
        found = _from_gateway_list(payload) if payload else None
        if found:
            found["source"] = f"gateway_list:{url}"
            return found
    return {
        "available": False,
        "source": "offline",
        "provider": None,
        "connection_id": None,
        "gateway_base_url": None,
        "mode": "offline",
        "label": "Offline sample mode",
    }


def call_claude(gateway_base_url: str, prompt: str, model: str, max_tokens: int) -> str:
    """Call Claude Messages through the Sprites gateway. No API key is sent."""
    body = json.dumps(
        {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")
    url = gateway_base_url.rstrip("/") + "/v1/messages"
    headers = {
        "content-type": "application/json",
        "anthropic-version": "2023-06-01",
        # Placeholder only. The gateway drops this and attaches the stored credential.
        "x-api-key": "sprites",
    }
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    chunks = payload.get("content") or []
    texts = [chunk.get("text", "") for chunk in chunks if isinstance(chunk, dict)]
    text = "\n".join(part for part in texts if part).strip()
    if not text:
        raise RuntimeError("Claude returned an empty journal.")
    return text
