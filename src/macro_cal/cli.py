"""
cli.py
------
Command-line entry point. Dates are no longer read from a static
events_seed.json — they are built by event_builder.build_events(), which
merges live-fetched/cached dates (fetchers.py) with static commentary
(data/event_playbook.json). Nobody edits a date by hand again.

Usage:
    python -m macro_cal.cli --refresh --next 365 --export-ics data/exports/macro_calendar.ics
    python -m macro_cal.cli --category "FOMC Rate Decision"
    python -m macro_cal.cli --asset "Gold"
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from .event_builder import build_events
from .ics_exporter import write_ics


def _parse_date_utc(date_utc: str) -> datetime:
    return datetime.strptime(date_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def filter_events(events, next_days=None, category=None, asset=None):
    out = events

    if next_days is not None:
        horizon = datetime.now(timezone.utc) + timedelta(days=next_days)
        now = datetime.now(timezone.utc)
        out = [e for e in out if now <= _parse_date_utc(e["date_utc"]) <= horizon]

    if category:
        needle = category.lower()
        out = [e for e in out if needle in e["category"].lower()]

    if asset:
        needle = asset.lower()
        out = [e for e in out
               if any(needle in a["asset"].lower() for a in e["affected_assets"])]

    return out


def print_events(events) -> None:
    if not events:
        print("No matching events found.")
        return
    for e in events:
        dt = _parse_date_utc(e["date_utc"])
        print(f"\n[{dt.strftime('%Y-%m-%d %H:%M')} UTC] {e['category']} - {e['title']}")
        print(f"  Source: {e['source']}  (dates fetched: {e.get('fetched_at_utc', 'n/a')})")
        print(f"  {e['consensus_notes']}")
        for a in e["affected_assets"]:
            print(f"  - {a['asset']}: {a['direction']}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true",
                         help="Fetch live dates from Fed/BLS before building events "
                              "(falls back to cache on network failure)")
    parser.add_argument("--next", type=int, default=None,
                         help="Only show events within the next N days")
    parser.add_argument("--category", type=str, default=None,
                         help="Filter by category substring, e.g. 'CPI'")
    parser.add_argument("--asset", type=str, default=None,
                         help="Filter by affected asset substring, e.g. 'Gold'")
    parser.add_argument("--export-ics", type=str, default=None,
                         help="Write the filtered events to this .ics file path")
    args = parser.parse_args(argv)

    events = build_events(auto_refresh=args.refresh)
    events = filter_events(events, next_days=args.next, category=args.category,
                            asset=args.asset)

    print_events(events)

    if args.export_ics:
        write_ics(events, args.export_ics)
        print(f"\nWrote {len(events)} event(s) to {args.export_ics}")


if __name__ == "__main__":
    main()
