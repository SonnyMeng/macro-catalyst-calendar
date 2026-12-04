"""
ics_exporter.py
----------------
Builds a valid RFC 5545 .ics file from a list of event dicts produced by
event_builder.build_events(). Events are plain dicts (not objects), e.g.:

    {
        "event_id": "FOMC-2026-12-09",
        "date_utc": "2026-12-09T19:00:00Z",
        "category": "FOMC Rate Decision",
        "title": "FOMC Statement & Press Conference",
        "consensus_notes": "...",
        "affected_assets": [{"asset": "...", "direction": "...", "rationale": "..."}],
        "source": "https://...",
        "fetched_at_utc": "2026-12-04T23:13:43Z",
    }

Stdlib only, no external dependencies.
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

DISCLAIMER = (
    "Educational purposes only. Not investment advice."
)


def _fold_line(line: str, limit: int = 75) -> str:
    """RFC 5545 requires lines to be folded at 75 octets, continuation lines
    start with a single space."""
    if len(line.encode("utf-8")) <= limit:
        return line
    out = []
    while len(line.encode("utf-8")) > limit:
        # naive char-based slice is fine for ASCII commentary text
        out.append(line[:limit])
        line = " " + line[limit:]
    out.append(line)
    return "\r\n".join(out)


def _escape_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace("\n", "\\n")
    )


def _parse_date_utc(date_utc: str) -> datetime:
    return datetime.strptime(date_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _build_description(event: dict) -> str:
    lines = [DISCLAIMER, "", event.get("consensus_notes", "")]
    for a in event.get("affected_assets", []):
        lines.append(f"- {a['asset']}: {a['direction']} -- {a.get('rationale', '')}")
    source = event.get("source")
    if source:
        lines.append(f"\nSource: {source} (fetched_at_utc: {event.get('fetched_at_utc', 'n/a')})")
    return "\n".join(lines)


def event_to_vevent(event: dict, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    dtstart = _parse_date_utc(event["date_utc"])
    dtstamp = now.strftime("%Y%m%dT%H%M%SZ")
    dtstart_str = dtstart.strftime("%Y%m%dT%H%M%SZ")

    uid = f"{event['event_id']}@macro-catalyst-calendar"
    summary = _escape_text(f"{event['category']}: {event['title']}")
    description = _escape_text(_build_description(event))

    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART:{dtstart_str}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        "END:VEVENT",
    ]
    return "\r\n".join(_fold_line(l) for l in lines)


def events_to_ics(events: list[dict], calendar_name: str = "Macro Catalyst Calendar") -> str:
    now = datetime.now(timezone.utc)
    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//macro-catalyst-calendar//EN",
        f"X-WR-CALNAME:{_escape_text(calendar_name)}",
        "CALSCALE:GREGORIAN",
    ]
    body = [event_to_vevent(e, now=now) for e in events]
    footer = ["END:VCALENDAR"]

    return "\r\n".join(header) + "\r\n" + "\r\n".join(body) + "\r\n" + "\r\n".join(footer) + "\r\n"


def write_ics(events: list[dict], path: str, calendar_name: str = "Macro Catalyst Calendar") -> None:
    content = events_to_ics(events, calendar_name=calendar_name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
