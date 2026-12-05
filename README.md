**Disclaimer: This project and all associated commentary, event calendars, and historical analysis are provided strictly for educational and informational purposes and do not constitute investment, financial, legal, or trading advice.**

# macro-catalyst-calendar

Open-source macroeconomic event tracker (FOMC, CPI, NFP, GDP, PCE, Retail
Sales) that generates a desktop-importable `.ics` calendar with cross-asset
impact commentary for each event: what the market is watching, and how
equities, rates, USD, and gold typically react on a hawkish/dovish or
hot/cool surprise.

Built for personal use tracking macro catalysts for equity research, and
as an open-source portfolio project.

## How it works

Event **dates** and event **commentary** are deliberately kept separate and
combined only at export time:

| Piece | File | What it does |
|---|---|---|
| Live dates | `src/macro_cal/fetchers.py` | Fetches upcoming dates from each release's primary source: FOMC meetings from the Federal Reserve, CPI/NFP from the BLS, GDP/PCE from the BEA, and Retail Sales from the Census Bureau. Caches results to `data/date_cache.json` with a `fetched_at_utc` timestamp. Falls back to the cache if a live fetch fails. Always filters out any date that has already passed. |
| Static commentary | `data/event_playbook.json` | One entry per event *series* (FOMC, CPI, NFP, GDP, PCE, Retail Sales) — title, what the market is watching, and the asset-impact rationale (equities, Treasuries, USD, gold). No dates here, so it never goes stale. |
| Merge | `src/macro_cal/event_builder.py` | Joins live dates with playbook commentary to build the actual list of upcoming events. |
| Export | `src/macro_cal/ics_exporter.py` | Writes a standard RFC 5545 `.ics` file, importable into Outlook, Apple Calendar, or Google Calendar, with the commentary embedded in each event's description. |
| CLI | `src/macro_cal/cli.py` | Ties it together: refresh, filter, export. |

This means **no file needs manual date edits, ever.** Dates are fetched or
read from cache at run time; commentary is written once per event series
and reused automatically for every future occurrence.

## Usage

```bash
# Re-fetch live dates from the Fed/BLS, then export the next 365 days to .ics
python -m macro_cal.cli --refresh --next 365 --export-ics data/exports/macro_calendar.ics

# View upcoming events without re-fetching (uses the existing cache)
python -m macro_cal.cli --next 30

# Filter by category or affected asset
python -m macro_cal.cli --category CPI
python -m macro_cal.cli --asset Gold
```

### Importing the calendar
- **Outlook (Windows):** File → Open & Export → Import/Export → Import an
  iCalendar (.ics) file → select `data/exports/macro_calendar.ics` → import
  as a new, separate calendar.
- **Apple Calendar:** email yourself the `.ics` file and open it on an
  iPhone/Mac, or sync via iCloud for Windows and import into that calendar
  account in Outlook.
- **Notion Calendar:** connect your Outlook/iCloud account under "Add
  calendar account" — events then appear automatically, no direct `.ics`
  upload needed.

## Repository structure

```
macro-catalyst-calendar/
├── README.md
├── pyproject.toml
├── data/
│   ├── event_playbook.json     # static commentary, no dates
│   ├── date_cache.json         # live-fetched dates + fetched_at_utc timestamp
│   └── exports/
│       └── macro_calendar.ics  # generated output, importable into any calendar app
├── src/macro_cal/
│   ├── fetchers.py             # live date fetching (Fed, BLS, BEA, Census) + caching + future-only filter
│   ├── event_builder.py        # merges live dates with playbook commentary
│   ├── ics_exporter.py         # builds the .ics file
│   ├── schema.py               # event validation
│   └── cli.py                  # command-line entry point
└── tests/
    └── test_schema_and_ics.py
```

## Known limitations

- `fetchers.py` parses HTML from the Fed and BLS websites, since neither
  publishes a stable public JSON API. This is fragile by nature — if either
  site redesigns its page, the parser may need updating. The cache +
  timestamp + fallback pattern exists specifically to degrade gracefully
  when a fetch fails, rather than crashing or silently serving bad data.
- Currently covers six event series (FOMC, CPI, NFP, GDP, PCE, Retail
  Sales). ISM/PMI and Jobless Claims are natural next additions — each
  just needs a fetch function and a playbook entry.
- **BLS (CPI, NFP) currently returns `403 Forbidden`** on live fetch — the
  BLS website appears to block the request more aggressively than the
  Fed/BEA/Census pages do. The CLI logs this clearly as a warning and
  falls back to the cache rather than failing silently; fixing the live
  fetch (likely via request headers or an alternate endpoint) is an open
  issue.
- **GDP and PCE fetch status is unverified** — in the latest run neither
  appeared in the output (not even as an error), which suggests the BEA
  parser may be matching zero rows rather than throwing a visible warning.
  This needs debugging: either the keyword matching against the BEA
  schedule page needs adjusting, or fetch failures there should be made
  to log as loudly as the BLS 403s do.
- Asset-impact commentary describes typical historical transmission
  mechanisms, not a backtested or statistically validated signal. A
  historical event-window return study (e.g., SPY/TLT/GLD/UUP reactions
  around past releases) is a planned addition to ground the commentary in
  data rather than narrative alone.
- "Hawkish/dovish" and "hot/cool" framing is necessarily simplified —
  real market reactions depend on surprise relative to consensus, not the
  headline number in isolation, and on the broader regime (e.g., growth
  scares vs. inflation scares reverse some of these relationships).

## License

MIT
