"""
Raw table rows -> threshold records.

Design note, because it is the whole trick here:

    WE DO NOT PARSE THE HEADERS.

Cambridge's headers are destroyed by vertical text wrapping. A real one,
from 9709 O/N 2025:

    ['', '', 'Maximum raw', 'A', '',  '',  'C', 'D', '',  '']
    ['', '', '',            '',  'A', 'B', '',  '',  'D', 'E']

Merge those and 'A' lands at index 3 AND 4; 'D' at 7 AND 8. Any
header-driven column map built on that is wrong, and wrong in the quiet
way — it produces plausible numbers.

The data rows, by contrast, have a rigid shape once empty cells are
dropped. So we classify rows by shape and content, ignore headers
entirely, and validate hard afterwards. Boundaries are monotonic
(a >= b >= c >= d >= e) and bounded by the maximum mark — two facts that
catch essentially every column-misalignment bug that matters.

AS vs A LEVEL
-------------
One PDF carries both, and AS has no a*, so an AS syllabus row is one
value shorter than an A Level one.

Do NOT try to infer the level from the component numbers. The obvious
rule — "papers 1-3 are AS" — is false for Mathematics, where AS is P1
plus Mechanics or Probability & Statistics: 9709 M/J 2026 publishes the
AS combination '11, 41'. There is no paper-number rule that holds across
syllabuses.

So the level is read off the row length: seven values means an a* column
exists, six means it does not. The danger with a pure length test is a
dropped cell in an A Level row — that would read as AS and shift every
grade by one. AS_MAX_WEIGHTED_CEILING guards it: an AS weighted total
runs 100-130, never the A Level 250, so a short row with a large maximum
is a damaged row and still raises.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


class ParseError(Exception):
    """Raised on anything unrecognised. Loud beats plausible-but-wrong."""


@dataclass
class ComponentThreshold:
    """One component's raw-mark boundary for one grade in one session.

    Cambridge publishes component thresholds for grades a-e ONLY.
    There is no component-level a*. If your parser ever produces one,
    it has misread the table.
    """
    syllabus_code: str
    component_code: str   # '12'
    series: str
    year: int
    grade: str            # 'a' | 'b' | 'c' | 'd' | 'e'
    raw_mark: int
    max_raw_mark: int


@dataclass
class SyllabusThreshold:
    """Overall syllabus boundary on the WEIGHTED total.

    `components` is not optional. In 9709 M/J 2026, combination
    '12, 32, 42, 52' has a* at 222 and '13, 33, 53, 63' has a* at 234 —
    same syllabus, same session, same grade, twelve marks apart. Without
    the combination on the record those rows collide and the last write
    wins.

    `max_weighted_mark` is carried explicitly as a scale guard: a raw
    component mark is never 250, a weighted A Level total is never 50.

    `level` is 'AS' or 'A'. AS rows never carry an a*.
    """
    syllabus_code: str
    series: str
    year: int
    components: str                  # '12, 32, 42, 52'
    grade: str                       # 'a*' | 'a' | ... | 'e'
    weighted_mark: int
    max_weighted_mark: int
    level: str = "A"                 # 'AS' | 'A'
    option_code: str | None = None   # 'AY', 'CZ' — present in some sessions


# ---------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------

GRADES_NO_STAR = ("a", "b", "c", "d", "e")
GRADES_WITH_STAR = ("a*", "a", "b", "c", "d", "e")

_COMPONENT_LABEL = re.compile(r"^Component\s+(\d{1,2}[A-Z]?)$", re.IGNORECASE)
_COMBINATION = re.compile(r"^\d{2}(?:\s*,\s*\d{2})+$")
_OPTION = re.compile(r"^[A-Z]{2}$")
_INT = re.compile(r"^\d{1,3}$")

# Cambridge marks carried-forward / not-taken cases with these. Silently
# dropping the marker imports a number that means something else.
_FOOTNOTE = re.compile(r"[*†‡§#]")

# A genuine gap: component offered but no threshold published.
_GAP = {"-", "–", "—", "n/a", "N/A", "N/E", "X"}

# Sanity bounds. Component papers run 40-125; A Level weighted totals 250.
_MAX_RAW_RANGE = (10, 200)
_MAX_WEIGHTED_MIN = 90

# Observed AS weighted maxima: 100 (9093), 125 (9709), 130 (9700/9701/9702).
# Anything materially above this in a six-value row is not an AS row.
AS_MAX_WEIGHTED_CEILING = 140

# A component row missing its grade-e value is normal — the boundary was
# not published. Missing more than one trailing grade is not; that is a
# damaged row and should raise.
_MAX_MISSING_TRAILING_GRADES = 1


def _cells(row: list[str]) -> list[str]:
    """Drop empty cells. This is what collapses the ragged layout."""
    return [c.strip() for c in row if c and c.strip()]


def _normalise_combination(s: str) -> str:
    return re.sub(r"\s*,\s*", ", ", s.strip())


def _marks(tokens: list[str], where: str) -> list[int] | None:
    """Ints, or None if the row is a published gap. Raises otherwise."""
    for t in tokens:
        if _FOOTNOTE.search(t):
            raise ParseError(
                f"{where}: footnote marker in {t!r}. Cambridge flags "
                f"carried-forward and not-taken cases this way — decide "
                f"what it means before importing the number."
            )
    if any(t in _GAP for t in tokens):
        return None
    if not all(_INT.match(t) for t in tokens):
        raise ParseError(f"{where}: non-numeric cell in {tokens!r}")
    return [int(t) for t in tokens]


def _check_monotonic(marks: list[int], maximum: int, where: str) -> None:
    if marks[0] > maximum:
        raise ParseError(
            f"{where}: top boundary {marks[0]} exceeds maximum {maximum} — "
            f"columns are misaligned"
        )
    for hi, lo in zip(marks, marks[1:]):
        if lo > hi:
            raise ParseError(
                f"{where}: boundaries not descending: {marks!r} — "
                f"columns are misaligned"
            )


# ---------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------

def parse_components(doc) -> list[ComponentThreshold]:
    """One ComponentThreshold per (component, grade).

    Shape after dropping empties:

        ['Component 12', '75', '61', '51', '37', '23', '10']
          label           max    a     b     c     d     e

    Occasionally a trailing boundary is not published — 9700 F/M 2023
    Component 12 gives max 40 with only four grades. Grades are assigned
    left to right and the missing tail is simply absent from the output,
    because a gap is data rather than an error.

    Multiple component tables per document is normal — 9709 M/J 2026
    splits components 11-25 onto page 1 and 62-69 onto page 2. We
    accumulate across all tables rather than taking the first match.
    """
    out: list[ComponentThreshold] = []
    seen: dict[tuple[str, str], int] = {}
    where_doc = f"{doc.syllabus_code} {doc.series} {doc.year}"

    for table in doc.tables:
        if not table.rows or max(len(r) for r in table.rows) < 2:
            continue  # the 'Grade A* does not exist...' note parses as a table

        for row in table.rows:
            cells = _cells(row)
            if len(cells) < 2:
                continue

            m = _COMPONENT_LABEL.match(cells[0])
            if not m:
                continue

            code = m.group(1)
            where = f"{where_doc} p{table.page} Component {code}"

            nums = _marks(cells[1:], where)
            if nums is None:
                continue  # published gap — data, not an error

            n_grades = len(nums) - 1
            floor = len(GRADES_NO_STAR) - _MAX_MISSING_TRAILING_GRADES
            if not floor <= n_grades <= len(GRADES_NO_STAR):
                raise ParseError(
                    f"{where}: expected max + {len(GRADES_NO_STAR)} grades "
                    f"(or one fewer if a boundary is unpublished), got "
                    f"{len(nums)} values {nums!r}"
                )

            max_raw, marks = nums[0], nums[1:]
            lo, hi = _MAX_RAW_RANGE
            if not lo <= max_raw <= hi:
                raise ParseError(
                    f"{where}: implausible maximum raw mark {max_raw} — "
                    f"first column is probably not the maximum"
                )
            _check_monotonic(marks, max_raw, where)

            for grade, mark in zip(GRADES_NO_STAR, marks):
                key = (code, grade)
                if key in seen:
                    if seen[key] != mark:
                        raise ParseError(
                            f"{where}: conflicting values for grade "
                            f"{grade}: {seen[key]} then {mark}"
                        )
                    continue
                seen[key] = mark
                out.append(ComponentThreshold(
                    syllabus_code=doc.syllabus_code,
                    component_code=code,
                    series=doc.series,
                    year=doc.year,
                    grade=grade,
                    raw_mark=mark,
                    max_raw_mark=max_raw,
                ))

    if not out:
        raise ParseError(f"{where_doc}: no component rows found")
    return out


# ---------------------------------------------------------------------
# Syllabus
# ---------------------------------------------------------------------

def parse_syllabus(doc) -> list[SyllabusThreshold]:
    """One SyllabusThreshold per (combination, grade).

    Marks here are WEIGHTED, a different scale from the raw component
    marks. Shapes, discriminated by content rather than position:

        A Level, no Option column — 8 cells:
        ['12, 32, 42, 52', '250', '222', '194', '161', '124', '88', '52']
          combination       max    a*     a      b      c      d     e

        A Level with Option column — 9 cells:
        ['AY', '250', '12, 32, 42, 52', '205', '178', '151', '118', '86', '54']
          opt   max    combination       a*     a      b      c      d     e

        AS Level — one value shorter, no a*:
        ['11, 41', '125', '102', '84', '66', '48', '30']
          comb      max    a      b     c     d     e

    Combinations are not always four components — '35, 55, 82' is three,
    and AS Mathematics is two.
    """
    out: list[SyllabusThreshold] = []
    seen: dict[tuple[str, str], int] = {}
    where_doc = f"{doc.syllabus_code} {doc.series} {doc.year}"

    for table in doc.tables:
        if not table.rows or max(len(r) for r in table.rows) < 2:
            continue

        for row in table.rows:
            cells = _cells(row)
            if len(cells) < 3:
                continue

            option = None
            if _COMBINATION.match(cells[0]):
                combination, rest = cells[0], cells[1:]
            elif (
                _OPTION.match(cells[0])
                and len(cells) >= 4
                and _COMBINATION.match(cells[2])
            ):
                option, combination, rest = cells[0], cells[2], [cells[1]] + cells[3:]
            else:
                continue

            combination = _normalise_combination(combination)
            where = f"{where_doc} p{table.page} [{combination}]"

            nums = _marks(rest, where)
            if nums is None:
                continue

            if len(nums) == 1 + len(GRADES_WITH_STAR):
                level, grades = "A", GRADES_WITH_STAR
            elif len(nums) == 1 + len(GRADES_NO_STAR):
                level, grades = "AS", GRADES_NO_STAR
            else:
                raise ParseError(
                    f"{where}: expected max + 6 grades (A Level) or max + 5 "
                    f"(AS), got {len(nums)} values {nums!r}"
                )

            max_weighted, marks = nums[0], nums[1:]

            if level == "AS" and max_weighted > AS_MAX_WEIGHTED_CEILING:
                raise ParseError(
                    f"{where}: row is one value short of A Level but its "
                    f"maximum is {max_weighted}, well above any AS total. "
                    f"A cell is missing — do not import this, the grades "
                    f"would all shift by one. Values: {nums!r}"
                )
            if max_weighted < _MAX_WEIGHTED_MIN:
                raise ParseError(
                    f"{where}: weighted maximum {max_weighted} is too small — "
                    f"this looks like a raw component mark, not a weighted "
                    f"total. Do not load it."
                )
            _check_monotonic(marks, max_weighted, where)

            for grade, mark in zip(grades, marks):
                key = (combination, grade)
                if key in seen:
                    if seen[key] != mark:
                        raise ParseError(
                            f"{where}: conflicting values for grade "
                            f"{grade}: {seen[key]} then {mark}"
                        )
                    continue
                seen[key] = mark
                out.append(SyllabusThreshold(
                    syllabus_code=doc.syllabus_code,
                    series=doc.series,
                    year=doc.year,
                    components=combination,
                    grade=grade,
                    weighted_mark=mark,
                    max_weighted_mark=max_weighted,
                    level=level,
                    option_code=option,
                ))

    if not out:
        raise ParseError(f"{where_doc}: no syllabus combination rows found")
    return out
