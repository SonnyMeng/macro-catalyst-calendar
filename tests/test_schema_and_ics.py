import json
import os

import pytest

from macro_cal.ics_exporter import events_to_ics, event_to_vevent
from macro_cal.schema import SchemaValidationError, load_events, validate_event

SEED_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "events_seed.json")


@pytest.fixture
def raw_events():
    with open(SEED_PATH, encoding="utf-8") as f:
        return json.load(f)


def test_seed_file_loads_and_validates(raw_events):
    events = load_events(raw_events)
    assert len(events) == len(raw_events)
    # Sorted chronologically
    dates = [e.date_utc for e in events]
    assert dates == sorted(dates)


def test_missing_field_raises():
    bad = {"event_id": "X", "date_utc": "2026-01-01T00:00:00Z"}
    with pytest.raises(SchemaValidationError):
        validate_event(bad)


def test_empty_affected_assets_raises(raw_events):
    bad = dict(raw_events[0])
    bad["affected_assets"] = []
    with pytest.raises(SchemaValidationError):
        validate_event(bad)


def test_bad_date_format_raises(raw_events):
    bad = dict(raw_events[0])
    bad["date_utc"] = "not-a-date"
    with pytest.raises(SchemaValidationError):
        validate_event(bad)


def test_duplicate_event_id_raises(raw_events):
    with pytest.raises(SchemaValidationError):
        load_events(raw_events + [raw_events[0]])


def test_vevent_contains_required_ics_fields(raw_events):
    event = load_events(raw_events)[0]
    vevent = event_to_vevent(event)
    assert "BEGIN:VEVENT" in vevent
    assert "END:VEVENT" in vevent
    assert "DTSTART:" in vevent
    assert "SUMMARY:" in vevent
    assert "EDUCATIONAL USE ONLY" in vevent


def test_ics_line_folding_respects_75_octet_limit(raw_events):
    event = load_events(raw_events)[0]
    vevent = event_to_vevent(event)
    for line in vevent.split("\r\n"):
        assert len(line) <= 75


def test_full_calendar_has_valid_begin_end(raw_events):
    events = load_events(raw_events)
    ics = events_to_ics(events)
    assert ics.startswith("BEGIN:VCALENDAR")
    assert ics.strip().endswith("END:VCALENDAR")
    assert ics.count("BEGIN:VEVENT") == len(events)
    assert ics.count("END:VEVENT") == len(events)
