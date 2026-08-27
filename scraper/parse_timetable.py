"""
Timetable parsing.

Cambridge's timetable PDFs contain the same exams twice:

  Pages 3-10   chronological. Header is
               ['', 'Syllabus/Component', 'Code', 'Duration', 'Session']
               and the DATE is a page heading, not a column. Parsing these
               means tracking state across page text, which breaks the
               moment Cambridge reflows a page.

  Pages 11-14  alphabetical by syllabus. Header is
               ['Syllabus/Component', 'Code', 'Duration', 'Date', 'Session']
               and every row carries its own date.

We parse the second and ignore the first. Same exams, no page-context
state to get wrong.

Rows to skip:
  - Alphabet dividers: ['A', None, None, None, None]
  - Coursework and speaking tables (page 2), which give a date WINDOW
    rather than a sitting. A window is not an exam date and does not
    belong in exam_dates.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

import pdfplumber

# The alphabetical section, and only it.
_WANTED_HEADER = ["Syllabus/Component", "Code", "Duration", "Date", "Session"]

_SITTINGS = {"AM": "am", "PM": "pm", "EV": "ev"}

# '9709/12' -> ('9709', '12')
_CODE_RE = re.compile(r"^(\d{4})/(\d{2})$")

# '1h 45m', '2h', '50m', '1h 15m'
_DURATION_RE = re.compile(r"^(?:(\d+)h)?\s*(?:(\d+)m)?$", re.IGNORECASE)


class ParseError(Exception):
    pass


@dataclass(frozen=True)
class ExamSlot:
    syllabus_code: str
    component_code: str
    exam_date: date
    sitting: str          # 'am' | 'pm' | 'ev'
    duration_min: int | None


def _parse_duration(text: str) -> int | None:
    if not text:
        return None
    m = _DURATION_RE.match(text.strip())
    if not m:
        return None
    hours, minutes = m.groups()
    total = (int(hours) * 60 if hours else 0) + (int(minutes) if minutes else 0)
    return total or None


def _parse_date(text: str) -> date | None:
    """'Friday 08 May 2026' -> date(2026, 5, 8)"""
    if not text:
        return None
    cleaned = " ".join(text.split())
    # Drop the weekday; it is redundant and one more thing to get wrong.
    parts = cleaned.split(" ", 1)
    if len(parts) != 2:
        return None
    try:
        return datetime.strptime(parts[1], "%d %B %Y").date()
    except ValueError:
        return None


def _is_wanted_table(table: list[list]) -> bool:
    if not table or not table[0]:
        return False
    header = [(c or "").strip() for c in table[0]]
    return header == _WANTED_HEADER


def parse(path: str, allowlist: set[str] | None = None) -> list[ExamSlot]:
    """
    Every dated exam slot in one timetable PDF.

    allowlist: syllabus codes to keep. None keeps everything.
    """
    out: list[ExamSlot] = []
    seen: set[tuple[str, str]] = set()
    skipped_codes: list[str] = []

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                if not _is_wanted_table(table):
                    continue

                for row in table[1:]:
                    # Alphabet divider: a letter and four Nones.
                    if len(row) < 5 or row[1] is None:
                        continue

                    code_text = (row[1] or "").strip()
                    m = _CODE_RE.match(code_text)
                    if not m:
                        skipped_codes.append(code_text)
                        continue

                    syllabus_code, component_code = m.groups()
                    if allowlist and syllabus_code not in allowlist:
                        continue

                    exam_date = _parse_date(row[3] or "")
                    if exam_date is None:
                        skipped_codes.append(f"{code_text} (bad date {row[3]!r})")
                        continue

                    sitting_text = (row[4] or "").strip().upper()
                    sitting = _SITTINGS.get(sitting_text)
                    if sitting is None:
                        # A sitting we don't recognise means Cambridge added
                        # one. Better to fail loudly than guess 'am'.
                        raise ParseError(
                            f"{code_text}: unknown session {sitting_text!r}. "
                            f"Add it to _SITTINGS and to the exam_dates check "
                            f"constraint before importing."
                        )

                    key = (syllabus_code, component_code)
                    if key in seen:
                        continue
                    seen.add(key)

                    out.append(ExamSlot(
                        syllabus_code=syllabus_code,
                        component_code=component_code,
                        exam_date=exam_date,
                        sitting=sitting,
                        duration_min=_parse_duration(row[2] or ""),
                    ))

    if not out:
        raise ParseError(
            "No dated exams found. The alphabetical section may have moved "
            "or changed shape — dump the tables and check the header."
        )

    return out


def dump(slots: list[ExamSlot], limit: int = 30) -> None:
    """Inspect before loading."""
    print(f"{len(slots)} exam slots\n")
    for s in slots[:limit]:
        print(
            f"  {s.syllabus_code}/{s.component_code}  "
            f"{s.exam_date}  {s.sitting.upper()}  "
            f"{s.duration_min or '?'}m"
        )
    if len(slots) > limit:
        print(f"  ... {len(slots) - limit} more")


def main() -> None:
    import argparse
    from . import config, timetables

    p = argparse.ArgumentParser()
    p.add_argument("--zone", default="4")
    p.add_argument("--all", action="store_true",
                   help="every syllabus, not just the allowlist")
    args = p.parse_args()

    tts = timetables.collect_all()
    match = next((t for t in tts if t.zone == args.zone), None)
    if not match:
        print(f"No timetable for zone {args.zone}")
        return

    print(f"\n{match.series} {match.year} zone {match.zone}\n")
    path = timetables.download(match)

    allow = None if args.all else config.SYLLABUS_ALLOWLIST
    dump(parse(path, allow))


if __name__ == "__main__":
    main()
