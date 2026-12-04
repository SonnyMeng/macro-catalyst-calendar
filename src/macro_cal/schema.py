"""Data schema and validation for macro catalyst events.

Each event must conform to this shape (see data/events_seed.json):
    event_id: str            unique identifier, e.g. "FOMC-2026-01-28"
    date_utc: str             ISO-8601 UTC timestamp, e.g. "2026-01-28T19:00:00Z"
    country: str              ISO-ish country/region code, e.g. "US"
    category: str             e.g. "FOMC Rate Decision", "CPI (Inflation)"
    title: str                human-readable event title
    consensus_notes: str      what the market is pricing / what counts as a "surprise"
    affected_assets: list     list of {asset, direction, rationale} dicts
    key_watch_items: list     list of strings — the sub-details that matter most
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


class SchemaValidationError(ValueError):
    """Raised when an event dict does not conform to the expected schema."""


REQUIRED_FIELDS = (
    "event_id",
    "date_utc",
    "country",
    "category",
    "title",
    "consensus_notes",
    "affected_assets",
    "key_watch_items",
)

REQUIRED_ASSET_FIELDS = ("asset", "direction", "rationale")


@dataclass
class AssetImpact:
    asset: str
    direction: str
    rationale: str


@dataclass
class MacroEvent:
    event_id: str
    date_utc: datetime
    country: str
    category: str
    title: str
    consensus_notes: str
    affected_assets: list[AssetImpact] = field(default_factory=list)
    key_watch_items: list[str] = field(default_factory=list)


def _parse_utc(date_str: str) -> datetime:
    # Accept both "...Z" and "+00:00" suffixes.
    normalised = date_str.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalised)
    except ValueError as exc:
        raise SchemaValidationError(f"Invalid ISO-8601 date_utc: {date_str!r}") from exc
    if dt.tzinfo is None:
        raise SchemaValidationError(f"date_utc must be timezone-aware: {date_str!r}")
    return dt.astimezone(timezone.utc)


def validate_event(raw: dict) -> MacroEvent:
    """Validate a raw dict (e.g. loaded from JSON) and return a MacroEvent.

    Raises SchemaValidationError with a precise message on the first problem found.
    """
    missing = [f for f in REQUIRED_FIELDS if f not in raw]
    if missing:
        raise SchemaValidationError(
            f"Event {raw.get('event_id', '<unknown>')} missing field(s): {missing}"
        )

    if not isinstance(raw["affected_assets"], list) or not raw["affected_assets"]:
        raise SchemaValidationError(
            f"Event {raw['event_id']} must have a non-empty 'affected_assets' list"
        )

    assets: list[AssetImpact] = []
    for i, a in enumerate(raw["affected_assets"]):
        missing_asset_fields = [f for f in REQUIRED_ASSET_FIELDS if f not in a]
        if missing_asset_fields:
            raise SchemaValidationError(
                f"Event {raw['event_id']} affected_assets[{i}] missing: {missing_asset_fields}"
            )
        assets.append(AssetImpact(asset=a["asset"], direction=a["direction"], rationale=a["rationale"]))

    if not isinstance(raw["key_watch_items"], list) or not raw["key_watch_items"]:
        raise SchemaValidationError(
            f"Event {raw['event_id']} must have a non-empty 'key_watch_items' list"
        )

    date_utc = _parse_utc(raw["date_utc"])

    return MacroEvent(
        event_id=raw["event_id"],
        date_utc=date_utc,
        country=raw["country"],
        category=raw["category"],
        title=raw["title"],
        consensus_notes=raw["consensus_notes"],
        affected_assets=assets,
        key_watch_items=raw["key_watch_items"],
    )


def load_events(raw_events: list[dict]) -> list[MacroEvent]:
    """Validate a list of raw event dicts, raising on the first invalid one."""
    seen_ids: set[str] = set()
    events: list[MacroEvent] = []
    for raw in raw_events:
        event = validate_event(raw)
        if event.event_id in seen_ids:
            raise SchemaValidationError(f"Duplicate event_id: {event.event_id}")
        seen_ids.add(event.event_id)
        events.append(event)
    return sorted(events, key=lambda e: e.date_utc)
