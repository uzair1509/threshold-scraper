"""
PapaCambridge collector for official CAIE examination documents.

Collector only:
    PapaCambridge -> PaperLink records

No database access.

The collector deliberately accepts only Cambridge-style examination
document filenames such as:

    9709_s25_qp_11.pdf
    9709_s25_ms_11.pdf
    9709_s25_er.pdf

Accepted:
    qp = Question Paper
    ms = Mark Scheme
    er = Examiner Report

Rejected:
    solved
    topical
    predicted
    compiled
    practice
    notes
    coursebooks
    solutions
    revision material
    syllabuses
    timetables
    grade thresholds
    unrelated PDFs
"""

import re
import time
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from . import config


SOURCE = "https://pastpapers.papacambridge.com"
CAIE_BASE = f"{SOURCE}/papers/caie"


# PapaCambridge exposes these main CAIE families.
INDEX_PATHS = (
    "as-and-a-level",
    "igcse",
    "o-level",
)


# Never crawl resource branches whose purpose is clearly outside the
# examination-document collector.
_EXCLUDED_SLUG_PARTS = {
    "solved",
    "topical",
    "predicted",
    "compiled",
    "practice",
    "coursebook",
    "notes",
    "guess",
    "revision",
    "solution",
    "solutions",
    "resources",
    "syllabus",
    "syllabuses",
    "timetable",
    "timetables",
    "threshold",
    "thresholds",
}


# Only these document kinds belong in paper_links.
_KINDS = {
    "qp": "qp",
    "ms": "ms",
    "er": "er",
}


# Cambridge session codes.
#
# m = March
# s = May/June
# w = October/November
_SERIES = {
    "m": "F/M",
    "s": "M/J",
    "w": "O/N",
}


# Cambridge examination filenames.
#
# Examples:
#
#   9709_s25_qp_11.pdf
#   9709_s25_ms_11.pdf
#   9709_s25_er.pdf
#
# Some files may contain an extra component-like suffix, but we deliberately
# keep the accepted pattern narrow.
_FILENAME_RE = re.compile(
    r"^(?P<syllabus>\d{4})_"
    r"(?P<session>[msw])"
    r"(?P<yy>\d{2})_"
    r"(?P<kind>qp|ms|er)"
    r"(?:_(?P<component>\d{1,3}))?"
    r"\.(?P<ext>pdf)$",
    re.IGNORECASE,
)


# Subject pages have the form:
#
#   /papers/caie/some-subject-9709
#
_SUBJECT_RE = re.compile(
    r"/papers/caie/[^/?#]+-\d{4}$",
    re.IGNORECASE,
)


# Session pages have the form:
#
#   /papers/caie/some-subject-9709-2025-something
#
_SESSION_RE = re.compile(
    r"/papers/caie/[^/?#]+-\d{4}-[^/?#]+$",
    re.IGNORECASE,
)


_session = requests.Session()

_session.headers.update(
    {
        "User-Agent": config.USER_AGENT,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;"
            "q=0.9,*/*;q=0.8"
        ),
    }
)


@dataclass(frozen=True)
class PaperLink:
    """
    Normalized examination document.

    This shape is intentionally compatible with load_papers.py.
    """

    syllabus_code: str
    series: str
    year: int
    component_code: str | None
    kind: str
    url: str


@dataclass(frozen=True)
class _SessionPage:
    syllabus_code: str
    year: int
    slug: str
    url: str


def _get(
    url: str,
    *,
    retries: int = 3,
) -> requests.Response:
    """
    Fetch a PapaCambridge page with retry handling.

    PapaCambridge can occasionally hang or return slowly. A single
    timeout must never terminate the entire 300+ syllabus crawl.
    """

    last_error = None

    for attempt in range(1, retries + 1):

        try:
            time.sleep(config.REQUEST_DELAY)

            response = _session.get(
                url,
                timeout=(10, 60),
                allow_redirects=True,
            )

            response.raise_for_status()

            return response

        except (
            requests.Timeout,
            requests.ConnectionError,
        ) as exc:

            last_error = exc

            print(
                f"    ! network failure "
                f"{attempt}/{retries}: "
                f"{url}"
            )

            if attempt < retries:
                # 3s, then 6s.
                time.sleep(3 * attempt)

        except requests.HTTPError:
            # HTTP errors such as 404/403 are handled by the caller.
            raise

    if last_error is not None:
        raise last_error

    raise requests.RequestException(
        f"Failed to fetch {url}"
    )


def _clean_slug(url: str) -> str:
    """
    Return the final URL path component in lowercase.
    """

    path = urlparse(url).path.rstrip("/")

    if not path:
        return ""

    return path.rsplit("/", 1)[-1].lower()


def _excluded(url: str) -> bool:
    """
    Reject obvious non-examination resource branches.
    """

    slug = _clean_slug(url)

    if not slug:
        return True

    parts = set(
        part
        for part in slug.split("-")
        if part
    )

    return bool(
        parts.intersection(
            _EXCLUDED_SLUG_PARTS
        )
    )


def _subject_syllabus_code(url: str) -> str | None:
    """
    Extract the four-digit syllabus code from a subject-page URL.
    """

    slug = _clean_slug(url)

    match = re.search(
        r"-(\d{4})$",
        slug,
    )

    if not match:
        return None

    return match.group(1)


def _parse_document(
    url: str,
) -> tuple[
    str,
    str,
    int,
    str | None,
    str,
] | None:
    """
    Parse a direct Cambridge-style filename.

    Returns:

        syllabus,
        series,
        year,
        component,
        kind

    Example:

        9709_s25_qp_11.pdf

    becomes:

        (
            "9709",
            "M/J",
            2025,
            "11",
            "qp",
        )
    """

    path = urlparse(url).path

    name = path.rsplit(
        "/",
        1,
    )[-1]

    # Decode percent-encoded filenames.
    name = unquote(name)

    match = _FILENAME_RE.match(
        name
    )

    if not match:
        return None

    syllabus = match.group(
        "syllabus"
    )

    session_code = match.group(
        "session"
    ).lower()

    year = (
        2000
        + int(
            match.group("yy")
        )
    )

    kind = _KINDS.get(
        match.group("kind").lower()
    )

    component = match.group(
        "component"
    )

    if kind is None:
        return None

    series = _SERIES.get(
        session_code
    )

    if series is None:
        return None

    # Examiner reports are session-level.
    if kind == "er":
        component = None

    return (
        syllabus,
        series,
        year,
        component,
        kind,
    )


def _extract_download_target(
    href: str,
) -> str | None:
    """
    PapaCambridge commonly exposes documents through:

        download_file.php?files=https://.../9709_s25_qp_11.pdf

    Extract the underlying file URL.

    Direct PDF URLs are also accepted.
    """

    if not href:
        return None

    href = href.strip()

    absolute = urljoin(
        SOURCE,
        href,
    )

    parsed = urlparse(
        absolute
    )

    # Direct PDF.
    if parsed.path.lower().endswith(
        ".pdf"
    ):
        return absolute

    # PapaCambridge download endpoint.
    query = parse_qs(
        parsed.query
    )

    files = query.get(
        "files"
    )

    if not files:
        return None

    target = unquote(
        files[0]
    ).strip()

    if not target:
        return None

    return target


def _anchor_document_url(
    anchor,
) -> str | None:
    """
    Extract the underlying PDF URL from a PapaCambridge anchor.

    Handles:

        Download File
        download_file.php?files=https://...

    and direct PDF anchors.
    """

    href = anchor.get(
        "href",
        "",
    ).strip()

    if not href:
        return None

    target = _extract_download_target(
        href
    )

    if target is None:
        return None

    parsed = _parse_document(
        target
    )

    if parsed is None:
        return None

    return target


def _subject_pages(
    index_path: str,
) -> list[str]:
    """
    Find syllabus pages beneath one PapaCambridge CAIE family.
    """

    url = (
        f"{CAIE_BASE}/"
        f"{index_path}"
    )

    try:
        response = _get(
            url
        )

    except requests.HTTPError as exc:

        status = (
            exc.response.status_code
            if exc.response is not None
            else "HTTP"
        )

        print(
            f"  ! {index_path}: "
            f"{status}, skipping"
        )

        return []

    except (
        requests.Timeout,
        requests.ConnectionError,
    ):

        print(
            f"  ! {index_path}: "
            f"network failure, skipping"
        )

        return []

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    out: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all(
        "a",
        href=True,
    ):

        full = urljoin(
            SOURCE,
            anchor["href"],
        )

        parsed = urlparse(
            full
        )

        if parsed.netloc != urlparse(
            SOURCE
        ).netloc:
            continue

        path = parsed.path.rstrip(
            "/"
        )

        if not _SUBJECT_RE.match(
            path
        ):
            continue

        if _excluded(full):
            continue

        syllabus = _subject_syllabus_code(
            full
        )

        if syllabus is None:
            continue

        if full not in seen:

            seen.add(full)
            out.append(full)

    return sorted(
        out
    )


def discover_subject_pages() -> list[str]:
    """
    Discover all CAIE syllabus pages.
    """

    out: list[str] = []
    seen: set[str] = set()

    for index_path in INDEX_PATHS:

        pages = _subject_pages(
            index_path
        )

        print(
            f"  {index_path}: "
            f"{len(pages)} syllabus pages"
        )

        for page in pages:

            if page in seen:
                continue

            seen.add(page)
            out.append(page)

    return sorted(
        out
    )


def _session_pages(
    subject_url: str,
    syllabus_code: str,
) -> list[_SessionPage]:
    """
    Discover session pages belonging to one syllabus.
    """

    try:
        response = _get(
            subject_url
        )

    except requests.HTTPError as exc:

        status = (
            exc.response.status_code
            if exc.response is not None
            else "HTTP"
        )

        print(
            f"  ! {syllabus_code}: "
            f"{status}, skipping"
        )

        return []

    except (
        requests.Timeout,
        requests.ConnectionError,
    ):

        print(
            f"  ! {syllabus_code}: "
            f"network failure, skipping"
        )

        return []

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    out: list[_SessionPage] = []

    seen: set[
        tuple[str, int]
    ] = set()

    for anchor in soup.find_all(
        "a",
        href=True,
    ):

        full = urljoin(
            SOURCE,
            anchor["href"],
        )

        parsed = urlparse(
            full
        )

        if parsed.netloc != urlparse(
            SOURCE
        ).netloc:
            continue

        path = parsed.path.rstrip(
            "/"
        )

        if not _SESSION_RE.match(
            path
        ):
            continue

        if _excluded(full):
            continue

        slug = _clean_slug(
            full
        )

        # The syllabus must appear as its own slug token.
        if not re.search(
            rf"(?:^|-){re.escape(syllabus_code)}(?:-|$)",
            slug,
            re.IGNORECASE,
        ):
            continue

        # Session pages contain a four-digit year.
        years = re.findall(
            r"(?:^|-)(20\d{2})(?:-|$)",
            slug,
            re.IGNORECASE,
        )

        if not years:
            continue

        year = int(
            years[-1]
        )

        key = (
            full,
            year,
        )

        if key in seen:
            continue

        seen.add(key)

        out.append(
            _SessionPage(
                syllabus_code=syllabus_code,
                year=year,
                slug=slug,
                url=full,
            )
        )

    return sorted(
        out,
        key=lambda item: (
            item.year,
            item.url,
        ),
    )


def list_records(
    session: _SessionPage,
) -> list[PaperLink]:
    """
    Extract accepted examination documents from one session page.
    """

    try:
        response = _get(
            session.url
        )

    except requests.HTTPError as exc:

        status = (
            exc.response.status_code
            if exc.response is not None
            else "HTTP"
        )

        print(
            f"    ! {session.syllabus_code} "
            f"{session.year}: "
            f"{status}, skipping"
        )

        return []

    except (
        requests.Timeout,
        requests.ConnectionError,
    ):

        print(
            f"    ! {session.syllabus_code} "
            f"{session.year}: "
            f"network failure, skipping"
        )

        return []

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    out: list[PaperLink] = []

    seen: set[
        tuple[
            str,
            str,
            str | None,
        ]
    ] = set()

    for anchor in soup.find_all(
        "a",
        href=True,
    ):

        target = _anchor_document_url(
            anchor
        )

        if target is None:
            continue

        parsed = _parse_document(
            target
        )

        if parsed is None:
            continue

        (
            syllabus,
            series,
            year,
            component,
            kind,
        ) = parsed

        # Never allow a document belonging to another syllabus to leak
        # into the current session.
        if syllabus != session.syllabus_code:
            continue

        # The session-page year must agree with the filename year.
        if year != session.year:
            continue

        # Only qp/ms/er survive _parse_document().
        if kind not in {
            "qp",
            "ms",
            "er",
        }:
            continue

        # Examiner reports are session-level.
        if kind == "er":
            component = None

        key = (
            target,
            kind,
            component,
        )

        if key in seen:
            continue

        seen.add(key)

        out.append(
            PaperLink(
                syllabus_code=syllabus,
                series=series,
                year=year,
                component_code=component,
                kind=kind,
                url=target,
            )
        )

    out.sort(
        key=lambda record: (
            record.year,
            record.series,
            record.kind,
            record.component_code or "",
            record.url,
        )
    )

    return out


def collect_all() -> list[PaperLink]:
    """
    Crawl every discovered syllabus/session page.

    A failed page is skipped rather than terminating the whole crawl.
    """

    subjects = discover_subject_pages()

    all_records: list[PaperLink] = []

    seen: set[
        tuple[
            str,
            str,
            str | None,
        ]
    ] = set()

    print(
        f"\nDiscovered "
        f"{len(subjects)} "
        f"syllabus pages"
    )

    for index, subject_url in enumerate(
        subjects,
        1,
    ):

        syllabus = _subject_syllabus_code(
            subject_url
        )

        if syllabus is None:
            print(
                f"  [{index}/{len(subjects)}] "
                f"unknown syllabus: "
                f"{subject_url}"
            )
            continue

        sessions = _session_pages(
            subject_url,
            syllabus,
        )

        subject_count = 0

        for session in sessions:

            records = list_records(
                session
            )

            for record in records:

                key = (
                    record.url,
                    record.kind,
                    record.component_code,
                )

                if key in seen:
                    continue

                seen.add(key)
                all_records.append(
                    record
                )
                subject_count += 1

        print(
            f"  [{index}/{len(subjects)}] "
            f"{syllabus}: "
            f"{len(sessions)} sessions, "
            f"{subject_count} official documents"
        )

    return all_records


def main() -> None:
    """
    Standalone collector test.

    This does NOT touch the database.
    """

    records = collect_all()

    print(
        f"\n{len(records)} "
        f"official Cambridge documents found"
    )

    print(
        "\nFirst 50 records:"
    )

    for record in records[:50]:
        print(record)


if __name__ == "__main__":
    main()