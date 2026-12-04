"""Builds RFC 5545 compliant .ics calendar files from MacroEvent objects.

Implemented with the standard library only (no external 'icalendar' dependency)
so the project has zero install friction for anyone cloning the repo.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .schema import MacroEvent

_DEFAULT_DURATION = timedelta(hours=1)
_LINE_LIMIT = 75  # RFC 5545 content line folding limit (excluding CRLF)


def _fold(line: str) -> str:
    """Fold a content line to <=75 octets per the RFC, continuation lines start with a space."""
    if len(line) <= _LINE_LIMIT:
        return line
    chunks = [line[:_LINE_LIMIT]]
    rest = line[_LINE_LIMIT:]
    while rest:
        chunks.append(" " + rest[: _LINE_LIMIT - 1])
        rest = rest[_LINE_LIMIT - 1 :]
    return "\r\n".join(chunks)


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _dt_stamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _build_description(event: MacroEvent) -> str:
    lines = ["EDUCATIONAL USE ONLY — not investment advice.", "", event.consensus_notes, ""]
    lines.append("Cross-asset impact:")
    for a in event.affected_assets:
        lines.append(f"- {a.asset} ({a.direction}): {a.rationale}")
    lines.append("")
    lines.append("Key watch items:")
    for item in event.key_watch_items:
        lines.append(f"- {item}")
    lines.append("")
    lines.append(f"Repo: github.com/<your-username>/macro-catalyst-calendar ({event.event_id})")
    return "\n".join(lines)


def event_to_vevent(event: MacroEvent, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    dtstart = event.date_utc
    dtend = dtstart + _DEFAULT_DURATION
    description = _escape(_build_description(event))
    summary = _escape(f"[{event.category}] {event.title}")

    raw_lines = [
        "BEGIN:VEVENT",
        f"UID:{event.event_id}@macro-catalyst-calendar",
        f"DTSTAMP:{_dt_stamp(now)}",
        f"DTSTART:{_dt_stamp(dtstart)}",
        f"DTEND:{_dt_stamp(dtend)}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        f"CATEGORIES:{_escape(event.category)}",
        f"LOCATION:{_escape(event.country)}",
        "END:VEVENT",
    ]
    return "\r\n".join(_fold(line) for line in raw_lines)


def events_to_ics(events: list[MacroEvent], calendar_name: str = "Macro Catalyst Calendar") -> str:
    """Render a full VCALENDAR document for a list of events."""
    now = datetime.now(timezone.utc)
    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//macro-catalyst-calendar//EN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{_escape(calendar_name)}",
    ]
    body = [event_to_vevent(e, now=now) for e in events]
    footer = ["END:VCALENDAR"]
    return "\r\n".join(header) + "\r\n" + "\r\n".join(body) + "\r\n" + "\r\n".join(footer) + "\r\n"


def write_ics(events: list[MacroEvent], path: str, calendar_name: str = "Macro Catalyst Calendar") -> None:
    content = events_to_ics(events, calendar_name=calendar_name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
