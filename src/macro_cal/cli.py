"""Command-line entry point.

Usage:
    python -m macro_cal --next 14
    python -m macro_cal --export-ics data/exports/upcoming.ics
    python -m macro_cal --category "FOMC Rate Decision"
    python -m macro_cal --asset "Gold"
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone

from .ics_exporter import write_ics
from .schema import load_events

DEFAULT_SEED_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "events_seed.json")


def _load_seed(path: str):
    with open(path, encoding="utf-8") as f:
        return load_events(json.load(f))


def _print_event(event) -> None:
    print(f"\n[{event.date_utc:%Y-%m-%d %H:%M UTC}] {event.category} — {event.title}")
    print(f"  Watch: {', '.join(event.key_watch_items)}")
    for a in event.affected_assets:
        print(f"  - {a.asset}: {a.direction}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Macro Catalyst Calendar CLI (educational use only)")
    parser.add_argument("--seed", default=DEFAULT_SEED_PATH, help="Path to events JSON seed file")
    parser.add_argument("--next", type=int, default=None, help="Show events in the next N days")
    parser.add_argument("--category", type=str, default=None, help="Filter by category substring")
    parser.add_argument("--asset", type=str, default=None, help="Filter by affected asset substring")
    parser.add_argument("--export-ics", type=str, default=None, help="Write filtered events to this .ics path")
    args = parser.parse_args(argv)

    events = _load_seed(args.seed)

    if args.next is not None:
        cutoff = datetime.now(timezone.utc) + timedelta(days=args.next)
        events = [e for e in events if datetime.now(timezone.utc) <= e.date_utc <= cutoff]

    if args.category:
        events = [e for e in events if args.category.lower() in e.category.lower()]

    if args.asset:
        events = [
            e for e in events
            if any(args.asset.lower() in a.asset.lower() for a in e.affected_assets)
        ]

    if not events:
        print("No matching events found.")
        return 0

    for e in events:
        _print_event(e)

    if args.export_ics:
        write_ics(events, args.export_ics)
        print(f"\nWrote {len(events)} event(s) to {args.export_ics}")

    print("\nEDUCATIONAL USE ONLY — not investment advice.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
