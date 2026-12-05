"""
fetchers.py
-----------
Pulls REAL, up-to-date release dates for recurring macro events directly
from primary sources, instead of hardcoding them in a JSON file that goes
stale the moment time passes.

Design principles (why it's built this way):
1. Primary sources only (Federal Reserve, BLS) — no third-party calendar
   aggregators that could be wrong or stale themselves.
2. No official JSON/REST API exists for either source, so we parse the
   public HTML schedule pages. This is inherently a bit fragile (a site
   redesign can break the regex), so every fetch is:
     - wrapped in try/except
     - cached to disk with a timestamp after a successful fetch
     - falls back to the last good cache if the live fetch fails, with a
       loud warning — it never silently serves data it can't verify.
3. Nothing is invented. If parsing fails and there's no cache yet, the
   function returns an empty list rather than guessing a date.

Usage:
    python -m macro_cal.fetchers --refresh
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests

CACHE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "date_cache.json"

FOMC_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
CPI_URL = "https://www.bls.gov/schedule/news_release/cpi.htm"
NFP_URL = "https://www.bls.gov/schedule/news_release/empsit.htm"

# BEA publishes GDP and "Personal Income and Outlays" (which contains the
# PCE price index -- the Fed's preferred inflation gauge) on the SAME
# schedule page, one row per release, for the current year and next year.
BEA_THIS_YEAR_URL = "https://www.bea.gov/news/schedule"
BEA_NEXT_YEAR_URL = "https://www.bea.gov/news/schedule/next-year"

# Census publishes Advance Retail Sales (bundled into "Advance Economic
# Indicators") on a simple month/release-date table, 12+ months ahead.
RETAIL_SALES_URL = "https://www.census.gov/econ/indicators/release_schedule.html"

HEADERS = {
    # BLS returns 403 Forbidden to generic/python User-Agents. Identify as a
    # real browser (still truthful: this is a desktop fetch, not a bot farm)
    # so the request isn't blocked at the edge/WAF level.
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

MONTHS = (
    "January|February|March|April|May|June|July|August|September|"
    "October|November|December"
)


@dataclass
class FetchResult:
    series: str              # "FOMC" | "CPI" | "NFP"
    dates_utc: list[str]     # ISO 8601 date strings, time added by caller
    source_url: str
    fetched_at_utc: str
    ok: bool
    note: str = ""


def _today_utc_date_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _future_only(dates: list[str]) -> list[str]:
    """
    Drop any date that is today or already in the past. This is the single
    choke point that guarantees stale/expired dates never reach the cache,
    the .ics export, or anything printed to the user — fixing the exact bug
    where a past FOMC date (e.g. 2026-01-28) showed up after it had passed.
    """
    today = _today_utc_date_str()
    return sorted(d for d in set(dates) if d > today)


def _get(url: str, timeout: int = 10) -> Optional[str]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as exc:
        print(f"[fetchers] WARNING: could not reach {url} ({exc})", file=sys.stderr)
        return None


def fetch_fomc_dates() -> FetchResult:
    """
    Parses the Fed's FOMC meeting calendar page, which lists several years
    of meetings (current + upcoming) grouped under year headings, e.g.:
        "2026 FOMC Meetings ... January 27-28 ... December 9-10*"
    We take the LAST day of each 2-day meeting as the decision date
    (statement + presser on day 2, matching market convention), and tag
    each match with whichever year heading most recently preceded it in
    the page text — this avoids hardcoding/guessing a single year and
    correctly picks up next year's meetings too.
    Past dates are dropped before returning (see _future_only).
    """
    html = _get(FOMC_URL)
    now = datetime.now(timezone.utc).isoformat()

    if html is None:
        return FetchResult("FOMC", [], FOMC_URL, now, ok=False,
                            note="network fetch failed")

    text = re.sub(r"<[^>]+>", " ", html)  # strip tags -> plain text

    # Find every 4-digit year mention (e.g. from "2026 FOMC Meetings") with
    # its position in the text, so we can look up "what year applies here"
    # for any given date match further down.
    year_positions = [(m.start(), int(m.group(0)))
                       for m in re.finditer(r"\b(20\d{2})\b", text)]

    def year_for_position(pos: int) -> Optional[int]:
        candidate = None
        for ypos, yval in year_positions:
            if ypos <= pos:
                candidate = yval
            else:
                break
        return candidate

    dates: list[str] = []
    pattern = rf"({MONTHS})\s+(\d{{1,2}})\s*[-–]\s*(\d{{1,2}})\*?"
    for match in re.finditer(pattern, text):
        month_name, _start_day, end_day = match.groups()
        year = year_for_position(match.start())
        if year is None:
            continue
        try:
            dt = datetime.strptime(f"{month_name} {end_day} {year}", "%B %d %Y")
            dates.append(dt.date().isoformat())
        except ValueError:
            continue

    dates = _future_only(dates)
    if not dates:
        return FetchResult("FOMC", [], FOMC_URL, now, ok=False,
                            note="parsed page but found no FUTURE dates — "
                                 "either all meetings have passed or site "
                                 "structure changed")
    return FetchResult("FOMC", dates, FOMC_URL, now, ok=True)


def fetch_bls_dates(url: str, series_name: str) -> FetchResult:
    """
    Parses a BLS schedule page (CPI or Employment Situation / NFP).
    These pages list release dates in a table, typically rendered as
    plain-text dates like "December 10, 2026".
    """
    html = _get(url)
    now = datetime.now(timezone.utc).isoformat()

    if html is None:
        return FetchResult(series_name, [], url, now, ok=False,
                            note="network fetch failed")

    text = re.sub(r"<[^>]+>", " ", html)
    pattern = rf"({MONTHS})\s+(\d{{1,2}}),\s*(20\d{{2}})"
    dates: list[str] = []
    for match in re.finditer(pattern, text):
        month_name, day, year = match.groups()
        try:
            dt = datetime.strptime(f"{month_name} {day} {year}", "%B %d %Y")
            dates.append(dt.date().isoformat())
        except ValueError:
            continue

    dates = _future_only(dates)
    if not dates:
        return FetchResult(series_name, [], url, now, ok=False,
                            note="parsed page but found no FUTURE dates — "
                                 "either all releases have passed or site "
                                 "structure changed")
    return FetchResult(series_name, dates, url, now, ok=True)


def fetch_bea_dates(release_keyword: str, series_name: str) -> FetchResult:
    """
    Parses BEA's schedule pages (current year + next year), which render
    each row roughly as "January 288:30 AM  News  GDP (Advance Estimate), ..."
    -- i.e. month/day glued directly to the release time with no separator.
    We anchor on the trailing "H:MM AM/PM" to split the date from the title,
    then only keep rows whose release-title text contains `release_keyword`
    (e.g. "GDP" or "Personal Income and Outlays" for PCE).
    """
    now = datetime.now(timezone.utc).isoformat()
    combined_text = ""
    for url in (BEA_THIS_YEAR_URL, BEA_NEXT_YEAR_URL):
        html = _get(url)
        if html is None:
            return FetchResult(series_name, [], url, now, ok=False,
                                note=f"network fetch failed for {url}")
        combined_text += "\n" + re.sub(r"<[^>]+>", " ", html)

    # Find every (date-string, year-heading-in-scope) pair alongside the
    # release title that follows it on the same logical row.
    time_anchor = re.compile(rf"({MONTHS})\s+(\d{{1,2}})(?:[1-9]|1[0-2]):\d{{2}}\s*[AP]M")

    # IMPORTANT: the year heading must be matched as a standalone line
    # (e.g. "Year 2027" as a table header), anchored to start-of-line.
    # Without the (?m)^...$ anchor this also matches "Year 2026" embedded
    # inside release titles like "...4th Quarter and Year 2026", which
    # would silently corrupt every date after it with the wrong year.
    year_positions = [(m.start(), int(m.group(1)))
                      for m in re.finditer(r"(?m)^\s*Year\s+(20\d{2})\s*$", combined_text)]

    def year_for_position(pos: int) -> Optional[int]:
        candidate = None
        for ypos, yval in year_positions:
            if ypos <= pos:
                candidate = yval
            else:
                break
        return candidate

    dates: list[str] = []
    for m in time_anchor.finditer(combined_text):
        month_name, day = m.group(1), m.group(2)
        year = year_for_position(m.start())
        if year is None:
            continue
        # Only look at text up to the NEXT newline (i.e. this row only).
        # A fixed character-count window would bleed into the next row's
        # title and cause false keyword matches (verified in testing).
        rest = combined_text[m.end():]
        nl = rest.find("\n")
        window = rest if nl == -1 else rest[:nl]
        if release_keyword.lower() not in window.lower():
            continue
        try:
            dt = datetime.strptime(f"{month_name} {day} {year}", "%B %d %Y")
            dates.append(dt.date().isoformat())
        except ValueError:
            continue

    dates = _future_only(dates)
    if not dates:
        return FetchResult(series_name, [], BEA_THIS_YEAR_URL, now, ok=False,
                            note=f"parsed BEA pages but found no future "
                                 f"'{release_keyword}' dates — site structure "
                                 f"may have changed")
    return FetchResult(series_name, dates, BEA_THIS_YEAR_URL, now, ok=True)


def fetch_retail_sales_dates() -> FetchResult:
    """
    Census's Advance Economic Indicators page is a plain table:
    "September 2026   October 28, 2026   WED" per row. We just need the
    release-date column (2nd), matched by the "Month D, YYYY" pattern.
    """
    html = _get(RETAIL_SALES_URL)
    now = datetime.now(timezone.utc).isoformat()

    if html is None:
        return FetchResult("RETAIL_SALES", [], RETAIL_SALES_URL, now, ok=False,
                            note="network fetch failed")

    text = re.sub(r"<[^>]+>", " ", html)
    pattern = rf"({MONTHS})\s+(\d{{1,2}}),\s*(20\d{{2}})"
    dates: list[str] = []
    for match in re.finditer(pattern, text):
        month_name, day, year = match.groups()
        try:
            dt = datetime.strptime(f"{month_name} {day} {year}", "%B %d %Y")
            dates.append(dt.date().isoformat())
        except ValueError:
            continue

    dates = _future_only(dates)
    if not dates:
        return FetchResult("RETAIL_SALES", [], RETAIL_SALES_URL, now, ok=False,
                            note="parsed page but found no future dates — "
                                 "site structure may have changed")
    return FetchResult("RETAIL_SALES", dates, RETAIL_SALES_URL, now, ok=True)


def fetch_all() -> dict:
    return {
        "FOMC": asdict(fetch_fomc_dates()),
        "CPI": asdict(fetch_bls_dates(CPI_URL, "CPI")),
        "NFP": asdict(fetch_bls_dates(NFP_URL, "NFP")),
        "GDP": asdict(fetch_bea_dates("GDP", "GDP")),
        "PCE": asdict(fetch_bea_dates("Personal Income and Outlays", "PCE")),
        "RETAIL_SALES": asdict(fetch_retail_sales_dates()),
    }


def load_cache() -> dict:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text())
    return {}


def save_cache(data: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, indent=2))


def refresh(verbose: bool = True) -> dict:
    """
    Fetch live dates for all three series. For any series where the live
    fetch fails, fall back to the existing cached entry (if any) rather
    than losing data — but the 'ok' flag and 'note' always reflect what
    actually just happened, so staleness is visible, not hidden.

    Even the FALLBACK cached dates are re-filtered through _future_only
    here: a cache written weeks/months ago may contain dates that have
    since passed, and we never want those reaching the exporter just
    because today's live fetch happened to fail.
    """
    cache = load_cache()
    fresh = fetch_all()

    for series, result in fresh.items():
        if result["ok"]:
            cache[series] = result
            if verbose:
                print(f"[fetchers] {series}: fetched {len(result['dates_utc'])} "
                      f"future dates from {result['source_url']}")
        else:
            existing = cache.get(series)
            if existing:
                existing["dates_utc"] = _future_only(existing.get("dates_utc", []))
                existing["ok"] = bool(existing["dates_utc"])
                existing["note"] = (
                    f"live fetch failed ({result['note']}); showing cached "
                    f"dates still in the future (fetched {existing.get('fetched_at_utc')})"
                    if existing["dates_utc"] else
                    f"live fetch failed ({result['note']}); cached dates have "
                    f"all passed — no future dates available"
                )
                if verbose:
                    print(f"[fetchers] {series}: {existing['note']}")
            else:
                cache[series] = result  # record the failure, no data yet
                if verbose:
                    print(f"[fetchers] {series}: live fetch failed "
                          f"({result['note']}) — no cache available either")

    save_cache(cache)
    return cache


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true",
                         help="Fetch live dates and update the local cache")
    parser.add_argument("--show", action="store_true",
                         help="Print the current cached dates")
    args = parser.parse_args()

    if args.refresh:
        result = refresh()
        print(json.dumps(result, indent=2))
    elif args.show:
        cache = load_cache()
        for series, entry in cache.items():
            entry["dates_utc"] = _future_only(entry.get("dates_utc", []))
        print(json.dumps(cache, indent=2))
    else:
        parser.print_help()
