> **Disclaimer:** This project and all associated commentary, event calendars, and historical analysis are provided strictly for **educational and informational purposes** and do **not** constitute investment, financial, legal, or trading advice.

# Macro Catalyst Calendar

Open-source macroeconomic event tracker (FOMC, CPI, NFP, GDP) that generates desktop-ready `.ics` calendars with structured cross-asset impact commentary across equities, rates, FX, and commodities.

Every event comes with:
- **Consensus framing** — what the market is pricing in and what actually counts as a "surprise"
- **Asset-by-asset transmission logic** — *why* equities, rates, USD, or gold move the way they do, not just a direction guess
- **Key watch items** — the sub-components that typically matter more than the headline number

## Why this exists

Most "economic calendar" tools just list dates. This project focuses on the **transmission mechanism**: how a release moves from a data print → changed rate expectations → discount rates / real yields / USD → specific asset classes. Each event file is schema-validated so the dataset stays structured and extensible rather than a pile of unstructured notes.

## Quickstart

```bash
git clone https://github.com/<your-username>/macro-catalyst-calendar.git
cd macro-catalyst-calendar
pip install -e ".[dev]"

# Show upcoming events in the next 30 days
python -m macro_cal --next 30

# Filter by category or asset
python -m macro_cal --category "CPI"
python -m macro_cal --asset "Gold"

# Export a downloadable calendar (double-click to import into Apple/Google/Outlook Calendar)
python -m macro_cal --next 90 --export-ics data/exports/upcoming.ics
```

Run tests:
```bash
pytest
```

## Repository structure

```
macro-catalyst-calendar/
├── README.md
├── pyproject.toml
├── data/
│   ├── events_seed.json     # Structured macro events & asset-impact playbooks
│   └── exports/             # Generated .ics files
├── src/macro_cal/
│   ├── schema.py            # Event & asset-impact validation
│   ├── ics_exporter.py      # RFC 5545 .ics builder (stdlib only, no dependencies)
│   └── cli.py               # Command-line interface
└── tests/
    └── test_schema_and_ics.py
```

## Event schema

Each event in `data/events_seed.json` follows this shape:

```json
{
  "event_id": "FOMC-2026-01-28",
  "date_utc": "2026-01-28T19:00:00Z",
  "country": "US",
  "category": "FOMC Rate Decision",
  "title": "FOMC Statement & Press Conference",
  "consensus_notes": "What the market is pricing and what counts as a surprise",
  "affected_assets": [
    { "asset": "US Equities (Growth)", "direction": "Negative if hawkish", "rationale": "..." }
  ],
  "key_watch_items": ["Dot plot median", "QT pace", "Press conference tone"]
}
```

All events are validated against this schema (`schema.py`) before export — malformed entries fail loudly with a specific error rather than silently producing a broken calendar.

## Roadmap / known limitations

- **Current scope:** a small, hand-curated seed set (FOMC, CPI, NFP) with manually written transmission logic — not yet a full automated feed of every release.
- **Not yet implemented:** historical event-window return backtests against SPY/TLT/GLD/UUP to empirically check whether the stated "typical" reaction actually held historically.
- **Known nuance acknowledged, not yet modelled:** reactions are regime-dependent (e.g., "bad news is good news" when markets expect rate cuts); the current commentary notes this qualitatively but does not yet detect regime automatically.
- **Desktop app:** currently a CLI + `.ics` export; a lightweight local UI (e.g., Streamlit) is a planned next step.

Contributions and event-data corrections are welcome via pull request — please keep the educational disclaimer intact in any derivative files.

## License

MIT
