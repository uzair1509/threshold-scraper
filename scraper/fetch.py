"""
Fetching: index pages -> PDF links -> downloaded files.

Everything is cached on disk. Re-running does not re-download, which
matters because you will run this many times while getting the parser
right, and hammering Cambridge's servers to debug your regex is rude.
"""

import os
import re
import time
import hashlib
from dataclasses import dataclass
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from . import config


@dataclass(frozen=True)
class PaperDoc:
    """One syllabus' threshold PDF for one session."""
    syllabus_code: str
    title: str
    level: str
    series: str
    year: int
    url: str

    @property
    def cache_name(self) -> str:
        h = hashlib.sha1(self.url.encode()).hexdigest()[:8]
        return f"{self.syllabus_code}_{self.series.replace('/', '')}{self.year}_{h}.pdf"


_session = requests.Session()
_session.headers.update({"User-Agent": config.USER_AGENT})


def _get(url: str) -> requests.Response:
    time.sleep(config.REQUEST_DELAY)
    r = _session.get(url, timeout=30)
    r.raise_for_status()
    return r


# Link text looks like: "Biology (9700) June 2026 (PDF, 319KB)"
_CODE_RE = re.compile(r"\((\d{4})\)")


def list_documents(level: str, slug: str, series: str, year: int) -> list[PaperDoc]:
    """Read one session index page and return every threshold PDF on it."""
    index_url = f"{config.QUALIFICATIONS[level]}/{slug}"
    try:
        html = _get(index_url).text
    except requests.HTTPError as e:
        print(f"  ! {level} {slug}: {e.response.status_code}, skipping")
        return []

    soup = BeautifulSoup(html, "html.parser")
    docs = []
    seen = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.lower().endswith(".pdf"):
            continue
        if "grade-threshold" not in href.lower():
            continue

        text = a.get_text(" ", strip=True)
        m = _CODE_RE.search(text)
        if not m:
            continue

        code = m.group(1)
        if config.SYLLABUS_ALLOWLIST and code not in config.SYLLABUS_ALLOWLIST:
            continue

        url = urljoin(config.BASE, href)
        if url in seen:
            continue
        seen.add(url)

        title = text.split("(")[0].strip()
        docs.append(PaperDoc(code, title, level, series, year, url))

    return docs


def download(doc: PaperDoc) -> str:
    """Fetch the PDF if not already cached. Returns the local path."""
    os.makedirs(config.CACHE_DIR, exist_ok=True)
    path = os.path.join(config.CACHE_DIR, doc.cache_name)

    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path

    r = _get(doc.url)
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def collect_all(levels: list[str] | None = None) -> list[PaperDoc]:
    """Walk every session index for the given qualifications."""
    levels = levels or list(config.QUALIFICATIONS)
    out = []
    for level in levels:
        for series, year in config.SESSIONS:
            slug = config.session_slug(level, series, year)
            docs = list_documents(level, slug, series, year)
            print(f"  {level:8} {series} {year}: {len(docs)} documents")
            out.extend(docs)
    return out
