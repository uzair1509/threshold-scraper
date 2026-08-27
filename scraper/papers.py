"""
Past papers, mark schemes and examiner reports.

Separate from fetch.py because these live on a different kind of page:
one per SYLLABUS (not per session), listing whatever documents Cambridge
has chosen to publish openly.

Coverage is thin and that is Cambridge's doing, not a bug here. Their
subject pages say plainly that the open selection is a subset and the
full range sits behind the School Support Hub. Expect a handful of
sessions per syllabus, variant 1 only. The loader records exactly what
was found, so the UI can be honest about what is missing.
"""

import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from . import config

# Slugs for each syllabus's past-papers page. Cambridge builds these from
# the subject name, so they cannot be derived from the code alone.
PAPER_PAGES = {
    "9709": "cambridge-international-as-and-a-level-mathematics-9709",
    "9702": "cambridge-international-as-and-a-level-physics-9702",
    "9701": "cambridge-international-as-and-a-level-chemistry-9701",
    "9700": "cambridge-international-as-and-a-level-biology-9700",
    "9093": "cambridge-international-as-and-a-level-english-language-9093",
}

_SUBJECT_BASE = f"{config.BASE}/programmes-and-qualifications"

_session = requests.Session()
_session.headers.update({"User-Agent": config.USER_AGENT})


def _get(url: str) -> requests.Response:
    time.sleep(config.REQUEST_DELAY)
    r = _session.get(url, timeout=30)
    r.raise_for_status()
    return r


@dataclass(frozen=True)
class PaperLink:
    syllabus_code: str
    series: str            # 'M/J' | 'O/N' | 'F/M'
    year: int
    component_code: str | None   # '11', '21' ... None for examiner reports
    kind: str              # 'question_paper' | 'mark_scheme' | 'examiner_report'
    url: str


# Link text is predictable:
#   "June 2024 Question Paper 11 (PDF, 1MB)"
#   "June 2024 Mark Scheme Paper 11 (PDF, 328KB)"
#   "June 2024 Examiner Report (PDF, 2MB)"
_MONTHS = {
    "june": "M/J",
    "november": "O/N",
    "march": "F/M",
}

_LINK_RE = re.compile(
    r"^(june|november|march)\s+(\d{4})\s+"
    r"(question paper|mark scheme paper|examiner report)"
    r"(?:\s+(\d{2}))?",
    re.IGNORECASE,
)

_KINDS = {
    "question paper": "qp",
    "mark scheme paper": "ms",
    "examiner report": "er",
}


def _parse_link_text(text: str) -> tuple[str, int, str, str | None] | None:
    """('M/J', 2024, 'question_paper', '11') or None if it isn't one of ours."""
    m = _LINK_RE.match(text.strip())
    if not m:
        return None

    month, year, kind_text, component = m.groups()
    series = _MONTHS[month.lower()]
    kind = _KINDS[kind_text.lower()]

    # Specimen papers have no session and are deliberately skipped â€” a
    # specimen isn't a past paper and shouldn't sit in a session row.
    return series, int(year), kind, component


def list_papers(syllabus_code: str) -> list[PaperLink]:
    """Every openly published paper document for one syllabus."""
    slug = PAPER_PAGES.get(syllabus_code)
    if not slug:
        print(f"  ! {syllabus_code}: no past-papers slug configured")
        return []

    url = f"{_SUBJECT_BASE}/{slug}/past-papers/"
    try:
        html = _get(url).text
    except requests.HTTPError as e:
        print(f"  ! {syllabus_code}: {e.response.status_code}, skipping")
        return []

    soup = BeautifulSoup(html, "html.parser")
    out = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.lower().endswith(".pdf"):
            continue

        parsed = _parse_link_text(a.get_text(" ", strip=True))
        if not parsed:
            continue

        series, year, kind, component = parsed
        full = urljoin(config.BASE, href)
        if full in seen:
            continue
        seen.add(full)

        out.append(PaperLink(syllabus_code, series, year, component, kind, full))

    return out


def collect_all() -> list[PaperLink]:
    out = []
    for code in sorted(PAPER_PAGES):
        links = list_papers(code)
        sessions = {(l.series, l.year) for l in links}
        print(f"  {code}: {len(links)} documents across {len(sessions)} session(s)")
        out.extend(links)
    return out


