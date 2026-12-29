"""Public web page and JSON API. Page views read the cache only."""

from __future__ import annotations

import json
import mimetypes
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from morning_note.agent import (
    add_demo_offset,
    agent_now,
    demo_offset,
    ensure_ready,
    log_event,
    run_cycle,
    run_morning,
    status,
)
from morning_note.checkin import miss_current, public_state, reply_ok, reset_week, tick, unlock_handover
from morning_note.clock import yesterday_iso
from morning_note.config import HOST, PORT, SCHEDULER_INTERVAL_SECONDS, STATIC_DIR
from morning_note.journal import list_journals, load_journal
from morning_note.rate_limit import check_regen, record_regen
from morning_note.sample_data import messages_for_iso
from morning_note.store import ensure_data_dir


def _json_bytes(payload: Any, status: int = 200) -> tuple[int, bytes, str]:
    body = json.dumps(payload, indent=2).encode("utf-8")
    return status, body, "application/json; charset=utf-8"


class Handler(BaseHTTPRequestHandler):
    server_version = "MorningNote/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/health":
            self._send(*_json_bytes({"ok": True, "service": "morning-note"}))
            return
        if path == "/api/status":
            self._send(*_json_bytes(status()))
            return
        if path == "/api/journals":
            rows = []
            for journal in list_journals():
                rows.append(
                    {
                        "date": journal.get("date"),
                        "title": journal.get("title"),
                        "mode": journal.get("mode"),
                        "mode_label": journal.get("mode_label"),
                        "message_count": journal.get("message_count"),
                    }
                )
            self._send(*_json_bytes({"journals": rows, "sample": True}))
            return
        if path == "/api/journal/latest":
            day = yesterday_iso(demo_offset())
            journal = load_journal(day)
            if not journal:
                self._send(*_json_bytes({"error": "No journal yet.", "date": day}, 404))
                return
            journal = dict(journal)
            journal["cached"] = True
            self._send(*_json_bytes(journal))
            return
        if path.startswith("/api/journal/"):
            day = path.rsplit("/", 1)[-1]
            journal = load_journal(day)
            if not journal:
                self._send(*_json_bytes({"error": "No journal for that day."}, 404))
                return
            journal = dict(journal)
            journal["cached"] = True
            self._send(*_json_bytes(journal))
            return
        if path.startswith("/api/messages/"):
            day = path.rsplit("/", 1)[-1]
            self._send(
                *_json_bytes(
                    {
                        "date": day,
                        "sample": True,
                        "label": "Made-up sample data",
                        "messages": messages_for_iso(day),
                    }
                )
            )
            return
        if path == "/api/checkin":
            self._send(*_json_bytes(tick(agent_now())))
            return
        if path == "/api/rate-limit":
            self._send(*_json_bytes(check_regen(agent_now())))
            return
        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        payload = self._read_json()
        if path == "/api/regenerate":
            verdict = check_regen(agent_now())
            if not verdict["allowed"]:
                self._send(*_json_bytes({"error": verdict["reason"], **verdict}, 429))
                return
            record_regen(agent_now())
            journal = run_morning(force=True)
            log_event("manual_regen", "Someone asked for yesterday's journal to be written again.")
            self._send(*_json_bytes(journal))
            return
        if path == "/api/checkin/reply":
            self._send(*_json_bytes(reply_ok(agent_now())))
            return
        if path == "/api/checkin/miss":
            self._send(*_json_bytes(miss_current(agent_now())))
            return
        if path == "/api/checkin/reset":
            self._send(*_json_bytes(reset_week(agent_now())))
            return
        if path == "/api/checkin/advance":
            hours = int(payload.get("hours") or 24)
            add_demo_offset(hours * 3600)
            log_event("demo_clock", "The sample week moved ahead by one day.")
            self._send(*_json_bytes({"checkin": tick(agent_now()), "status": status()}))
            return
        if path == "/api/handover/unlock":
            code = str(payload.get("code") or "")
            try:
                opened = unlock_handover(code)
            except ValueError as exc:
                self._send(*_json_bytes({"error": str(exc)}, 403))
                return
            self._send(*_json_bytes(opened))
            return
        if path == "/api/cycle":
            self._send(*_json_bytes(run_cycle()))
            return
        self._send(*_json_bytes({"error": "Not found"}, 404))

    def _serve_static(self, path: str) -> None:
        if path == "/":
            path = "/index.html"
        relative = path.lstrip("/")
        target = (STATIC_DIR / relative).resolve()
        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            self._send(*_json_bytes({"error": "Not found"}, 404))
            return
        if not target.is_file():
            self._send(*_json_bytes({"error": "Not found"}, 404))
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self._send(200, target.read_bytes(), content_type)


def scheduler_loop(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            run_cycle()
        except Exception:
            pass
        stop.wait(SCHEDULER_INTERVAL_SECONDS)


def serve(host: str = HOST, port: int = PORT) -> None:
    ensure_data_dir()
    ensure_ready()
    run_cycle()
    stop = threading.Event()
    worker = threading.Thread(target=scheduler_loop, args=(stop,), daemon=True)
    worker.start()
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Morning Note listening on http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        httpd.server_close()


if __name__ == "__main__":
    serve()
