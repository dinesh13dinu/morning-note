"""Command line entry points for Sprite automations."""

from __future__ import annotations

import argparse
import json
import sys

from morning_note.agent import run_cycle, run_morning
from morning_note.agent import agent_now
from morning_note.checkin import release_demo_hold
from morning_note.checkin import tick as checkin_tick


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Morning Note agent")
    parser.add_argument(
        "command",
        choices=("morning", "checkin", "cycle"),
        help="morning writes yesterday's journal, checkin runs the weekly asks, cycle does both",
    )
    parser.add_argument("--force", action="store_true", help="Rewrite a cached journal")
    args = parser.parse_args(argv)

    if args.command == "morning":
        payload = run_morning(force=args.force)
    elif args.command == "checkin":
        release_demo_hold(agent_now())
        payload = checkin_tick(agent_now())
    else:
        release_demo_hold(agent_now())
        payload = run_cycle()
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
