"""
event_builder.py
-----------------
Builds the final list of calendar events by MERGING two things that should
never live in the same field again:

  1. Dates  -> always fetched live via fetchers.py (Fed / BLS primary
              sources), cached with a timestamp, auto-filtered to future-only.
  2. Content -> category, title, consensus notes, per-asset rationale.
              These don't change meeting-to-meeting, so they live in a
              static playbook file (data/event_playbook.json) that a human
              edits occasionally -- but it NEVER contains a date.

This is the fix for the original bug: event_id/date_utc used to be hardcoded
together with the commentary in events_seed.json, so every time a date
passed, someone had to manually open the file and edit it. Now the date
always comes from a live fetch (or its cache) and is recombined with the
unchanging commentary at export time -- nobody edits dates by hand again.

Usage:
    from macro_cal.event_builder import build_events
    events = build_events()   # list[dict], ready for schema.py / ics_exporter.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .fetchers import load_cache, refresh, _future_only

PLAYBOOK_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "event_playbook.json"


def load_playbook() -> dict[str, Any]:
    with open(PLAYBOOK_PATH, encoding="utf-8") as f:
        return json.load(f)


def build_events(auto_refresh: bool = False) -> list[dict[str, Any]]:
    """
    Combine cached/live dates with the static playbook content.

    auto_refresh=True hits the network every call (Fed/BLS) before building --
    off by default so routine exports (e.g. during a live demo) are fast and
    don't depend on network availability; the CLI exposes --refresh to opt in
    explicitly, which is also when the cache gets updated on disk.
    """
    if auto_refresh:
        cache = refresh(verbose=False)
    else:
        cache = load_cache()

    playbook = load_playbook()
    events: list[dict[str, Any]] = []

    for series, content in playbook.items():
        entry = cache.get(series, {})
        dates = _future_only(entry.get("dates_utc", []))
        default_time = content.get("default_time_utc", "13:30:00")

        for date_str in dates:
            date_utc = f"{date_str}T{default_time}Z"
            events.append({
                "event_id": f"{series}-{date_str}",
                "date_utc": date_utc,
                "country": "US",
                "category": content["category"],
                "title": content["title"],
                "source": content["source"],
                "fetched_at_utc": entry.get("fetched_at_utc", ""),
                "consensus_notes": content["consensus_notes"],
                "affected_assets": content["affected_assets"],
            })

    events.sort(key=lambda e: e["date_utc"])
    return events


if __name__ == "__main__":
    import sys
    refreshed = "--refresh" in sys.argv
    evts = build_events(auto_refresh=refreshed)
    print(f"Built {len(evts)} upcoming event(s):")
    for e in evts:
        print(f"  [{e['date_utc']}] {e['event_id']} - {e['title']}")
