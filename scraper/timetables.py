"""
Exam timetables â€” discovery only.

Cambridge publishes one timetable PDF per (series, zone). Six zones plus
a separate UK edition, a new set every series. Hardcoding URLs would mean
editing this file every few months, so the collector reads the timetable
index page instead.

This module finds the PDFs and downloads them. It does NOT parse them â€”
the layouts are date grids rather than the clean tables in the threshold
documents, so inspect the extracted text before writing a parser.

    python -m scraper.timetables            # list what's published
    python -m scraper.timetables --inspect  # dump text from one PDF
"""

import argparse
import hashlib
import os
import re
import sys
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from . import config

# The index page listing every published timetable.
INDEX = (
    f"{config.BASE}/exam-administration/cambridge-exams-officers-guide/"
    f"phase-1-preparation/timetabling-exams/exam-timetables/"
)

_session = requests.Session()
_session.headers.update({"User-Agent": config.USER_AGENT})


def _get(url: str) -> requests.Response:
    time.sleep(config.REQUEST_DELAY)
    r = _session.get(url, timeout=30)
    r.raise_for_status()
    return r


@dataclass(frozen=True)
class Timetable:
    series: str          # 'M/J' | 'O/N' | 'F/M'
    year: int
    zone: str            # '1'..'6' or 'UK'
    url: str

    @property
    def cache_name(self) -> str:
        h = hashlib.sha1(self.url.encode()).hexdigest()[:8]
        s = self.series.replace("/", "")
        return f"tt_{s}{self.year}_zone{self.zone}_{h}.pdf"


_MONTHS = {"june": "M/J", "november": "O/N", "march": "F/M"}

# Link text seen in the wild:
#   "November 2026 timetable - Zone 4 (PDF, 812KB)"
#   "November 2026 timetable - UK (PDF, 899KB)"
#   "March 2026 timetable - Zone 4 (PDF, 778KB)"
_LINK_RE = re.compile(
    r"^(june|november|march)\s+(\d{4})\s+timetable\s*[-\u2013]\s*"
    r"(?:zone\s*(\d)|(uk))",
    re.IGNORECASE,
)


def _parse(text: str) -> tuple[str, int, str] | None:
    m = _LINK_RE.match(" ".join(text.split()))
    if not m:
        return None
    month, year, zone_num, uk = m.groups()
    zone = "UK" if uk else zone_num
    return _MONTHS[month.lower()], int(year), zone


def collect_all() -> list[Timetable]:
    """Every timetable PDF currently linked from the index page."""
    try:
        html = _get(INDEX).text
    except requests.HTTPError as e:
        print(f"  ! index page: {e.response.status_code}")
        print(f"    {INDEX}")
        print("    If this 404s, Cambridge moved the page â€” update INDEX.")
        return []

    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()

    for a in soup.find_all("a", href=True):
        href = a["href"].split("?")[0]
        if not href.lower().endswith(".pdf"):
            continue

        parsed = _parse(a.get_text(" ", strip=True))
        if not parsed:
            continue

        series, year, zone = parsed
        url = urljoin(config.BASE, href)
        if url in seen:
            continue
        seen.add(url)

        out.append(Timetable(series, year, zone, url))

    out.sort(key=lambda t: (-t.year, t.series, t.zone))
    return out


def download(tt: Timetable) -> str:
    os.makedirs(config.CACHE_DIR, exist_ok=True)
    path = os.path.join(config.CACHE_DIR, tt.cache_name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    r = _get(tt.url)
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def inspect(zone: str = "4") -> None:
    """
    Dump text from the newest timetable for one zone.

    Do this before writing any parser. Timetable PDFs use date grids
    rather than the row-per-syllabus tables in the threshold documents,
    and guessing at the structure is how you get plausible-looking
    dates that are silently wrong.
    """
    from . import extract

    tables = collect_all()
    match = next((t for t in tables if t.zone == zone), None)
    if not match:
        print(f"No timetable found for zone {zone}")
        return

    print(f"{match.series} {match.year} zone {match.zone}")
    print(f"{match.url}\n")

    path = download(match)
    raw = extract.extract(path, "timetable", match.series, match.year)
    extract.dump(raw)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--inspect", metavar="ZONE", nargs="?", const="4",
                   help="dump extracted text for one zone (default 4)")
    args = p.parse_args()

    if args.inspect:
        inspect(args.inspect)
        return

    tables = collect_all()
    print(f"\n{len(tables)} timetables published\n")

    by_session = {}
    for t in tables:
        by_session.setdefault((t.series, t.year), []).append(t.zone)

    for (series, year), zones in by_session.items():
        print(f"  {series} {year}: zones {', '.join(sorted(zones))}")

    if not tables:
        print("Nothing found. Check INDEX points at a live page.")
        sys.exit(1)


if __name__ == "__main__":
    main()

