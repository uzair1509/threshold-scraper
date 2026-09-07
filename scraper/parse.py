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

QUALIFICATION SCALES
--------------------
A Level and O Level components run a-e; their syllabus rows run a*-e.
IGCSE runs two grades wider — components a-g, syllabus a*-g. Which scale
applies is read off doc.level (threaded through from the collector), not
guessed from the row, because IGCSE keeps every column present and writes
a gap marker '-' in the ones outside a paper's range (a Core paper dashes
A/B, an Extended paper dashes F/G). Those dashes are per-grade gaps: the
grade is dropped from the output, the row is not.

AS vs A LEVEL
-------------
One PDF carries both, and AS has no a*, so an AS syllabus row is one
value shorter than an A Level one. This length test is A Level only —
IGCSE/O Level have no AS and are mapped by column position instead.

Do NOT try to infer the level from the component numbers. The obvious
rule — "papers 1-3 are AS" — is false for Mathematics, where AS is P1
plus Mechanics or Probability & Statistics: 9709 M/J 2026 publishes the
AS combination '11, 41'. There is no paper-number rule that holds across
syllabuses.

So the level is read off the row length: seven values means an a* column
exists, six means it does not. The danger with a pure length test is a
dropped cell in an A Level row — that would read as AS and shift every
grade by one. The guard is structural, not a fixed weighted-mark ceiling
(that only ever held for the five subjects it was tuned on): a genuine AS
row either shows an explicit gap marker where a* would be, or — when the
same document also publishes full A Level rows — carries a weighted
maximum below the largest A Level total there. A short row that is
neither is a damaged A Level row and still raises. A document with no
A Level rows at all is an AS-only syllabus, and every short row is AS.

KNOWN GAPS
----------
As of the 2026-09-07 O-Level/IGCSE close-out load (904 documents
processed, 1.0% failure rate — below the 10% not-loading threshold, so
these were skipped and left in place rather than guessed at), seven
syllabus codes fail to parse for specific individual sessions. Each is
isolated to the session(s) named below; every other session for that
same syllabus loaded cleanly (confirmed against the database, not
assumed), so this is not a syllabus-wide gap:

  - 0524 O/N 2023, M/J 2023, O/N 2022 (3 of its 5 published sessions);
    0502 O/N 2023; 0500 F/M 2023; 0520 F/M 2022; 0530 F/M 2022 (one
    session each) all raise "no syllabus combination rows found" —
    parse_syllabus finds no row matching any combination shape this
    module recognises. The raw table shape for these specific documents
    has not been inspected yet.

  - 0607 F/M 2022, combination [22, 42, 62]: "top boundary 243 exceeds
    maximum 240 — columns are misaligned". The monotonic/bounded guard
    above caught a real misread rather than emitting a plausible-but-
    wrong number; the actual column layout of this document is
    undiagnosed.

  - 0606 F/M 2022, combination [12, 22]: "expected max + up to 8 grade
    columns (A*/A/B/C/D/E/F/G), got 5 grade cells ['79', '58', '38',
    '27', '16']" — a shorter row than any shape currently mapped, cause
    unknown.

Next step for any of these: `python -m scraper.run --inspect <code>`
against the specific failing session to see the raw extracted table,
then extend parse.py only once the shape is confirmed from those cells
— per this project's standing rule, exclude and document rather than
guess.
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
_IGCSE_COMPONENT_GRADES = ("a", "b", "c", "d", "e", "f", "g")
_IGCSE_SYLLABUS_GRADES = ("a*", "a", "b", "c", "d", "e", "f", "g")

# A minority of IGCSE syllabuses (Mathematics 0980, Biology 0970, French
# 7156, ...) are the "(9-1)" re-graded variant: grades 9 down to 1, no
# star at either level (there is no '9*', same as there is no component
# a*). Same qualification code range otherwise, same table layout — only
# the grade scale differs, and it differs per SYLLABUS, not per session:
# 0580 (the non-reformed IGCSE Mathematics) sits right next to 0980 (the
# 9-1 one) in the same directory. So this can't be selected from
# doc.level; it has to be read off the document itself. Cambridge marks
# it plainly in the title line: 'Cambridge IGCSE (9-1) Mathematics
# (0980)' vs plain 'Cambridge IGCSE Mathematics ... (0580)' for the
# unreformed syllabus — that string is the only reliable signal, since
# the header row itself is unparseable (see the module docstring).
#
# As of the 2026-09-07 O-Level/IGCSE close-out load, 28 syllabuses have
# been confirmed on this scale by this detector: the 27 originally
# identified by manual count during the widening (0970-0995 minus a few
# gaps, plus 7156/7159/7160/7164/7180/7184 — see config.SYLLABUS_ALLOWLIST)
# and 0772 (Cambridge IGCSE (9-1) English (as an Additional Language)),
# found only because it surfaced structurally during the non-numeric
# reload — it was never in the original manually-typed list. The manual
# count was therefore wrong by one; trust `_uses_numeric_grading` (the
# marker check below), not any hand-maintained enumeration of codes, as
# the source of truth for which syllabuses use this scale.
GRADES_NUMERIC = ("9", "8", "7", "6", "5", "4", "3", "2", "1")
_NUMERIC_SCALE_MARKER = re.compile(r"\(9[–\-]1\)")


def _uses_numeric_grading(doc) -> bool:
    return bool(_NUMERIC_SCALE_MARKER.search(doc.text))


# A handful of components in 0990 (First Language English) and 0993
# (English as a Second Language, Speaking Endorsement) — both (9-1)
# syllabuses — are speaking/oral components reported on Cambridge's own
# three-point Distinction/Merit/Pass scale instead of the syllabus's 9-1
# scale. The component code carrying it moves between sessions (0990:
# '04' and '60' from 2022 on; 0993: '31'/'32'/'60' in recent sessions,
# '51' in 2022-2023), so it cannot be pinned to a fixed code — it has to
# be read off the table.
#
# Unlike the mangled A-E header the module docstring warns about (where
# wrapping puts 'A' at two column positions and any position-based read
# is wrong), this header survives intact as three lone cells - 'D', 'M',
# 'P' - split across two physical rows but never colliding with each
# other or with anything else a table emits (a-g headers contain 'D' but
# never 'M' or 'P'; option codes and gap markers are never bare single
# letters from this set). Their combined presence in a table is therefore
# a safe structural signal, not a guess.
#
# There is no established D/M/P grade domain in this project's schema,
# and Cambridge does not document how this scale folds into the overall
# syllabus grade the way it documents standard component weighting. Doing
# either would be guessing, not reading — so these rows are recognised
# and skipped rather than either crashing the whole document (the
# pre-fix behaviour: floor <= 3 failed for every scale in use here) or
# silently importing a 'D'/'M'/'P' string that could collide with the
# real grade 'd' from the a-g scale if anything downstream lowercases it.
_DMP_TOKENS = frozenset({"D", "M", "P"})


def _is_dmp_component_table(table) -> bool:
    tokens = {c.strip() for r in table.rows for c in _cells(r)}
    return _DMP_TOKENS <= tokens

# No qualification awards a* on an individual component (see the note in
# every threshold PDF); a* exists only on the syllabus row.
_COMPONENT_GRADES = {
    "A Level": GRADES_NO_STAR,
    "O Level": GRADES_NO_STAR,
    "IGCSE": _IGCSE_COMPONENT_GRADES,
}
_SYLLABUS_GRADES = {
    "A Level": GRADES_WITH_STAR,
    "O Level": GRADES_WITH_STAR,
    "IGCSE": _IGCSE_SYLLABUS_GRADES,
}


def _component_grades(level: str | None) -> tuple[str, ...]:
    return _COMPONENT_GRADES.get(level or "A Level", GRADES_NO_STAR)


def _syllabus_grades(level: str | None) -> tuple[str, ...]:
    return _SYLLABUS_GRADES.get(level or "A Level", GRADES_WITH_STAR)


_COMPONENT_LABEL = re.compile(r"^Component\s+(\d{1,2}[A-Z]?)$", re.IGNORECASE)
_COMBINATION = re.compile(r"^\d{2}(?:\s*,\s*\d{2})+$")
# A one-component 'combination' — a single-paper entry route (0580's '50',
# 9709's AS '50'/'58'/'59'). Ambiguous with a bare maximum-mark cell, so
# only trusted inside a table already shown to be a syllabus table.
_SINGLE_COMPONENT = re.compile(r"^\d{2}$")
# Option codes: 1-3 letters and an optional single trailing digit — AY,
# CZ, EV, X/Y (O Level Maths D), plus the compound forms BN1, BX2, CQ2,
# S3, P1. Kept tight on purpose: no all-digit string matches, so a
# component code or a maximum mark can never be read as an option.
_OPTION = re.compile(r"^[A-Z]{1,3}\d?$")
# Some sessions (9701 O/N 2023) write the parent option and its numbered
# sub-option together: 'AX (AX1)'. The sub-option in the brackets is the
# identifier — 'AX (AX1)' and 'AX (AX2)' are different combinations.
_SUBOPTION = re.compile(r"^[A-Z]{1,3}\d?\s*\(([A-Za-z0-9]{1,5})\)$")
_INT = re.compile(r"^\d{1,3}$")


def _option_code(cell: str) -> str | None:
    """Canonical option token for a first cell, or None if it is not an
    option code. Accepts 'AY' / 'BN1' as-is and unwraps 'AX (AX1)' to
    'AX1'."""
    if _OPTION.match(cell):
        return cell
    m = _SUBOPTION.match(cell)
    return m.group(1) if m else None

# Cambridge marks carried-forward / not-taken cases with these. Silently
# dropping the marker imports a number that means something else.
_FOOTNOTE = re.compile(r"[*†‡§#]")

# A genuine gap: component offered but no threshold published.
_GAP = {"-", "–", "—", "n/a", "N/A", "N/E", "X"}

# Sanity bounds. Component papers run 40-125; A Level weighted totals 250.
_MAX_RAW_RANGE = (10, 200)
_MAX_WEIGHTED_MIN = 90
# A one-component 'combination' is a single-paper entry: its weighted
# maximum is just that paper's raw maximum, legitimately far below the 90
# a multi-component weighted total never drops beneath.
_SINGLE_COMPONENT_WEIGHTED_MIN = _MAX_RAW_RANGE[0]

# A component row missing its grade-e value is normal — the boundary was
# not published. A Level / O Level miss at most one trailing grade. IGCSE
# (a-g, or the 9-1 scale) occasionally misses two — e.g. 0539 M/J 2025
# Component 05 (an oral/coursework component) publishes only five of its
# seven a-g boundaries, and 0444 M/J 2024's syllabus row for '21, 41'
# publishes only six of its eight a*-g boundaries. Missing more than this
# is a damaged row and should raise.
_MAX_MISSING_TRAILING_GRADES = {
    "A Level": 1,
    "O Level": 1,
    "IGCSE": 2,
}


def _max_missing_trailing(level: str | None) -> int:
    return _MAX_MISSING_TRAILING_GRADES.get(level or "A Level", 1)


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


def _positional_marks(
    cells: list[str], grades: tuple[str, ...], where: str
) -> list[tuple[str, int]] | None:
    """Map grade cells to (grade, mark) pairs by COLUMN POSITION.

    `cells` is the slice after the maximum. A cell is either an integer,
    a gap marker ('-', 'n/a', ...), or absent (row stops short). Cambridge
    writes the gap marker in every grade column outside a paper's range —
    an IGCSE Core paper dashes A/B, an Extended paper dashes F/G — so a
    dashed column is a per-grade gap: that grade is left out, the row is
    kept. Footnote markers and anything non-numeric still raise, exactly
    as in `_marks`.

    Returns None when every grade column is a gap marker (offered, but no
    boundary of any grade published).
    """
    pairs: list[tuple[str, int]] = []
    for grade, tok in zip(grades, cells):
        if _FOOTNOTE.search(tok):
            raise ParseError(
                f"{where}: footnote marker in {tok!r}. Cambridge flags "
                f"carried-forward and not-taken cases this way — decide "
                f"what it means before importing the number."
            )
        if tok in _GAP:
            continue
        if not _INT.match(tok):
            raise ParseError(f"{where}: non-numeric cell in {list(cells)!r}")
        pairs.append((grade, int(tok)))
    return pairs or None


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

    IGCSE (and O Level) use the same layout with a wider scale (a-g) and
    a gap marker in the columns outside a paper's range. `grades` and
    `_positional_marks` handle both: the column count comes from
    `doc.level`, and a dashed column drops that one grade, not the row.
    A 9-1-graded IGCSE syllabus (0980, ...) swaps in GRADES_NUMERIC
    instead — see `_uses_numeric_grading`. A Distinction/Merit/Pass
    speaking component (0990, 0993) is a different scale again and is
    skipped, not reinterpreted — see `_is_dmp_component_table`.

    Multiple component tables per document is normal — 9709 M/J 2026
    splits components 11-25 onto page 1 and 62-69 onto page 2. We
    accumulate across all tables rather than taking the first match.
    """
    out: list[ComponentThreshold] = []
    seen: dict[tuple[str, str], int] = {}
    where_doc = f"{doc.syllabus_code} {doc.series} {doc.year}"
    level = getattr(doc, "level", None)
    grades = GRADES_NUMERIC if _uses_numeric_grading(doc) else _component_grades(level)
    floor = len(grades) - _max_missing_trailing(level)

    for table in doc.tables:
        if not table.rows or max(len(r) for r in table.rows) < 2:
            continue  # the 'Grade A* does not exist...' note parses as a table

        if _is_dmp_component_table(table):
            continue  # Distinction/Merit/Pass component — see the module-level note

        for row in table.rows:
            cells = _cells(row)
            if len(cells) < 2:
                continue

            m = _COMPONENT_LABEL.match(cells[0])
            if not m:
                continue

            code = m.group(1)
            where = f"{where_doc} p{table.page} Component {code}"

            max_tok, grade_cells = cells[1], cells[2:]

            # One column per grade in this qualification's scale. A row may
            # stop short when a trailing boundary is unpublished, but never
            # carry more grade columns than the scale has grades.
            if not floor <= len(grade_cells) <= len(grades):
                raise ParseError(
                    f"{where}: expected max + up to {len(grades)} grade "
                    f"columns ({'/'.join(g.upper() for g in grades)}), got "
                    f"{len(grade_cells)} grade cells in {cells[1:]!r}"
                )

            mx = _marks([max_tok], where)
            if mx is None:
                continue  # the maximum column is itself a gap marker
            max_raw = mx[0]

            pairs = _positional_marks(grade_cells, grades, where)
            if pairs is None:
                continue  # component offered, no boundary published — data

            lo, hi = _MAX_RAW_RANGE
            if not lo <= max_raw <= hi:
                raise ParseError(
                    f"{where}: implausible maximum raw mark {max_raw} — "
                    f"first column is probably not the maximum"
                )
            _check_monotonic([mark for _, mark in pairs], max_raw, where)

            for grade, mark in pairs:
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

def _syllabus_row_by_length(
    rest: list[str], where: str, *,
    astar_dashed: bool = False, alevel_max: int | None = None,
) -> tuple[str, int, list[tuple[str, int]]] | None:
    """A Level / AS row: the level is read off the row length.

    Six boundaries after the maximum is A Level (a*-e); five is AS (a-e).
    A dropped cell in an A Level row also leaves five, so a five-boundary
    row is only accepted as AS when the a* column is structurally absent:

      - `astar_dashed`  -- the row showed an explicit gap where a* would
        be (Cambridge writes '-' there for AS combinations in a mixed
        table); definitively AS.
      - `alevel_max` is None -- the document publishes no A Level rows at
        all, so it is an AS-only syllabus and every short row is AS.
      - otherwise the AS maximum must sit below the largest A Level total
        in the same document; a short row at or above it has lost a cell.

    Returns (level, max_weighted, [(grade, mark), ...]) or None for a gap.
    """
    nums = _marks(rest, where)
    if nums is None:
        return None

    if len(nums) == 1 + len(GRADES_WITH_STAR):
        return "A", nums[0], list(zip(GRADES_WITH_STAR, nums[1:]))
    if len(nums) != 1 + len(GRADES_NO_STAR):
        raise ParseError(
            f"{where}: expected max + 6 grades (A Level) or max + 5 "
            f"(AS), got {len(nums)} values {nums!r}"
        )

    max_weighted, marks = nums[0], nums[1:]
    if (not astar_dashed and alevel_max is not None
            and max_weighted >= alevel_max):
        raise ParseError(
            f"{where}: five grade boundaries but a weighted maximum "
            f"({max_weighted}) at or above this syllabus's A Level total "
            f"({alevel_max}) — a cell is missing, the grades would all "
            f"shift by one. Values: {nums!r}"
        )
    return "AS", max_weighted, list(zip(GRADES_NO_STAR, marks))


def _doc_alevel_max(doc) -> int | None:
    """Largest weighted maximum among unambiguous full A Level (a*-e,
    six-boundary) syllabus rows in the document. None when the document
    publishes none — an AS-only syllabus. Feeds the structural AS test in
    `_syllabus_row_by_length`; rows with a truncated combination or a
    dropped cell do not match the shape and so never pollute the value.
    """
    best: int | None = None
    for table in doc.tables:
        if not table.rows or max(len(r) for r in table.rows) < 2:
            continue
        for row in table.rows:
            cells = _cells(row)
            if len(cells) < 3:
                continue
            shape = _syllabus_row_shape(cells, allow_single=False)
            if shape is None:
                continue
            _opt, _combo, max_tok, grade_cells = shape
            if max_tok is None or not _INT.match(max_tok):
                continue
            vals = [c for c in grade_cells if c not in _GAP]
            if len(vals) == len(GRADES_WITH_STAR) and all(_INT.match(c) for c in vals):
                m = int(max_tok)
                best = m if best is None else max(best, m)
    return best


def _first_boundary(cells: list[str]) -> int | None:
    """The first integer in `cells`, skipping leading gap markers. None if
    the first non-gap cell is not an integer."""
    for c in cells:
        if c in _GAP:
            continue
        return int(c) if _INT.match(c) else None
    return None


def _syllabus_row_shape(
    cells: list[str], allow_single: bool = False,
) -> tuple[str | None, str, str | None, list[str]] | None:
    """Locate (option, combination, maximum, grade cells) in one data row.

    Shapes seen across A Level, O Level and IGCSE sessions:

        combination, max, <grades>                 most A Level / O Level
        option, max, combination, <grades>         A Level / O Level w/ option
        max, combination, <grades>                 IGCSE 2022-H1 2023
        option, combination, <grades>              IGCSE F/M 2022 (no max column)
        '-', max, combination, <grades>             O Level single-route
                                                     syllabuses with no
                                                     lettered option (2055,
                                                     3158) — same shape as
                                                     option/max/combination
                                                     but the option column
                                                     holds a gap marker
                                                     instead of a real code

    The option cell may be a plain code ('AY', 'BN1') or the parenthetical
    'AX (AX1)' form; `_option_code` normalises both.

    `maximum` is None only for the option/combination form, whose weighted
    maximum is stated in prose above the table rather than in a column.

    `allow_single` additionally accepts a one-component 'combination'
    (0580's '50', 9709's AS '50'/'58'/'59'). It is passed True only once
    the same table has yielded a real >=2-component row, so a
    label-stripped component row in a malformed table (9700 F/M 2024) is
    not mistaken for a syllabus row. The bare and max-leading single forms
    are further disambiguated from each other by requiring the maximum to
    dominate the top boundary.

    Returns None for a row that is not a syllabus data row.
    """
    if _COMBINATION.match(cells[0]):
        return None, cells[0], cells[1], cells[2:]

    opt = _option_code(cells[0])
    if (opt is not None and len(cells) >= 4
            and _COMBINATION.match(cells[2])):
        return opt, cells[2], cells[1], cells[3:]
    if (opt is not None and len(cells) >= 3
            and _COMBINATION.match(cells[1])):
        return opt, cells[1], None, cells[2:]
    if (_INT.match(cells[0]) and len(cells) >= 3
            and _COMBINATION.match(cells[1])):
        return None, cells[1], cells[0], cells[2:]

    # A single-route syllabus still prints the Option column, but with a
    # gap marker instead of a letter — there is no second option to
    # distinguish it from (2055, 3158). Same layout as the option/max/
    # combination shape above, just with no real option code.
    if (cells[0] in _GAP and len(cells) >= 4
            and _COMBINATION.match(cells[2])):
        return None, cells[2], cells[1], cells[3:]

    if not allow_single or len(cells) < 5:
        return None

    if (opt is not None and _INT.match(cells[1])
            and _SINGLE_COMPONENT.match(cells[2])):
        return opt, cells[2], cells[1], cells[3:]

    top = _first_boundary(cells[2:])
    if (_SINGLE_COMPONENT.match(cells[0]) and _INT.match(cells[1])
            and top is not None and int(cells[1]) >= top):
        return None, cells[0], cells[1], cells[2:]
    if (_INT.match(cells[0]) and _SINGLE_COMPONENT.match(cells[1])
            and top is not None and int(cells[0]) >= top):
        return None, cells[1], cells[0], cells[2:]
    return None


_PROSE_TIERED = re.compile(r"(\d{2,3})\s+for the\s+(Extended|Core)", re.IGNORECASE)
# The single-route form of the same F/M 2022 layout: no Core/Extended
# split, just one overall maximum stated in prose — 'The maximum total
# mark for this syllabus, after weighting has been applied, is 200.'
# (0400, 0625, ... every F/M 2022 IGCSE syllabus but 0580 uses this form.)
_PROSE_FLAT = re.compile(
    r"maximum total mark for this syllabus,?\s*"
    r"(?:after weighting has been applied,?\s*)?is\s+(\d{2,3})",
    re.IGNORECASE,
)


def _prose_weighted_maxima(doc) -> dict[str, int]:
    """Weighted maxima stated in prose, keyed 'core'/'extended', or under
    'flat' when the syllabus has only one route and thus one maximum.

    IGCSE F/M 2022's syllabus table carries no maximum column; the text
    above it states the maximum instead — either tiered ('... is 200 for
    the Extended option and 160 for the Core option') or, for a syllabus
    with no Core/Extended split, flat ('The maximum total mark for this
    syllabus ... is 200.').
    """
    corpus = doc.text + " " + " ".join(
        c for t in doc.tables for r in t.rows for c in r
    )
    out: dict[str, int] = {}
    for value, tier in _PROSE_TIERED.findall(corpus):
        out[tier.lower()] = int(value)
    if not out:
        m = _PROSE_FLAT.search(corpus)
        if m:
            out["flat"] = int(m.group(1))
    return out


def _syllabus_row_positional(
    max_tok: str | None,
    grade_cells: list[str],
    grades: tuple[str, ...],
    where: str,
    prose_maxima: dict[str, int] | None = None,
    max_missing: int = 1,
) -> tuple[str, int, list[tuple[str, int]]] | None:
    """IGCSE / O Level row: no AS, gap markers fill grades out of range.

    Grades map by column position against the qualification's full scale.
    When `max_tok` is None (IGCSE F/M 2022, no maximum column) the maximum
    comes from prose instead: a syllabus with a single entry route states
    one flat maximum ('flat' in `prose_maxima`) and that is used directly;
    otherwise the row is classed Core or Extended by whether its a*/a/b
    cells are gap markers, and the matching tiered maximum is used — a
    wrong tier guess is then caught by the caller's monotonic check
    against that maximum.

    Returns ('A', max_weighted, [(grade, mark), ...]) or None for a gap.
    """
    floor = len(grades) - max_missing
    if not floor <= len(grade_cells) <= len(grades):
        raise ParseError(
            f"{where}: expected max + up to {len(grades)} grade columns "
            f"({'/'.join(g.upper() for g in grades)}), got "
            f"{len(grade_cells)} grade cells in {grade_cells!r}"
        )

    pairs = _positional_marks(grade_cells, grades, where)
    if pairs is None:
        return None

    if max_tok is not None:
        mx = _marks([max_tok], where)
        if mx is None:
            return None
        return "A", mx[0], pairs

    if not prose_maxima:
        raise ParseError(
            f"{where}: syllabus row has no maximum column and no "
            f"weighted maximum was found in the surrounding text"
        )
    if "flat" in prose_maxima:
        return "A", prose_maxima["flat"], pairs
    tier = "core" if all(c in _GAP for c in grade_cells[:3]) else "extended"
    if tier not in prose_maxima:
        raise ParseError(
            f"{where}: row looks {tier} but prose gives only {prose_maxima!r}"
        )
    return "A", prose_maxima[tier], pairs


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

        IGCSE / O Level — two grades wider (a*-g / a*-e), gap markers in
        the columns outside range, no AS:
        ['11, 31', '160', '-', '-', '-', '82', '68', '55', '42', '29']
          comb      max    a*   a    b    c     d     e     f     g

        IGCSE 2022-H1 2023 — maximum leads, no Option column:
        ['160', '11, 31', '-', '-', '-', '91', '74', '57', '40', '23']
          max    comb      a*   a    b    c     d     e     f     g

        IGCSE F/M 2022 — option leads, NO maximum column (Core 160 /
        Extended 200 stated in prose, or a single flat maximum for a
        syllabus with only one route):
        ['AY', '12, 32', '-', '-', '-', '84', '67', '51', '35', '19']
          opt   comb      a*   a    b    c     d     e     f     g

        IGCSE (9-1) — same layouts as above, but the scale is 9 down to 1
        with no star grade (see GRADES_NUMERIC); which scale applies is
        read off the document text, not doc.level (see
        _uses_numeric_grading):
        ['AX', '160', '11, 31', '-', '-', '-', '-', '108', '92', '70', '49', '28']
          opt   max    comb        9    8    7    6     5     4     3    2    1

    `_syllabus_row_shape` picks the layout apart. Combinations are not
    always four components — '35, 55, 82' is three, and AS Mathematics is
    two. A one-component 'combination' (0580's '50', 9709's AS '50'/'58'/
    '59', or an option row like 'P1 ... 50') is a single-paper entry
    route; it is accepted only inside a table already shown to carry a
    real multi-component row, and its weighted maximum floor drops to the
    raw-mark floor because a one-paper weighted total legitimately equals
    that paper's raw maximum.
    """
    out: list[SyllabusThreshold] = []
    # (combination, grade) -> (mark, index into out, option came from a
    # parenthetical sub-code). The de-dup key is the combination, not the
    # option: one combination is listed under several option letters with
    # the same boundary, and load.py keys on combination too.
    seen: dict[tuple[str, str], tuple[int, int, bool]] = {}
    where_doc = f"{doc.syllabus_code} {doc.series} {doc.year}"
    level_name = getattr(doc, "level", None) or "A Level"
    positional = level_name in ("IGCSE", "O Level")
    numeric = _uses_numeric_grading(doc)
    sgrades = GRADES_NUMERIC if numeric else _syllabus_grades(level_name)
    max_missing = _max_missing_trailing(level_name)
    prose_maxima = _prose_weighted_maxima(doc) if positional else None
    alevel_max = None if positional else _doc_alevel_max(doc)

    for table in doc.tables:
        if not table.rows or max(len(r) for r in table.rows) < 2:
            continue

        # A table earns single-component trust once it is recognisably a
        # syllabus table -- it carries a real (>=2 component) combination,
        # or its header names the combination column. The header test lets
        # a genuinely single-component syllabus (9980 Project, 8041
        # Divinity) through while still rejecting a label-stripped
        # component table (9700 F/M 2024), whose header says 'maximum raw'.
        # 'Combination of components' is often split across wrapped header
        # cells, so the two words are matched separately.
        table_text = " ".join(c for r in table.rows for c in _cells(r)).lower()
        allow_single = (
            ("combination of" in table_text and "component" in table_text)
            or any(_COMBINATION.match(c) for r in table.rows for c in _cells(r))
        )

        for row in table.rows:
            cells = _cells(row)
            if len(cells) < 3:
                continue

            shape = _syllabus_row_shape(cells, allow_single)
            if shape is None:
                continue
            option, combination, max_tok, grade_cells = shape

            combination = _normalise_combination(combination)
            where = f"{where_doc} p{table.page} [{combination}]"
            single = "," not in combination
            option_is_sub = option is not None and bool(_SUBOPTION.match(cells[0]))

            if positional:
                parsed = _syllabus_row_positional(
                    max_tok, grade_cells, sgrades, where, prose_maxima,
                    max_missing=max_missing,
                )
            elif single:
                # A one-paper A Level route has no a* — a leading gap
                # marker just means "no a* column"; drop it and let the
                # length test read AS vs A off what remains.
                astar_dashed = bool(grade_cells and grade_cells[0] in _GAP)
                clean = [c for c in grade_cells if c not in _GAP]
                rest = ([max_tok] if max_tok is not None else []) + clean
                parsed = _syllabus_row_by_length(
                    rest, where, astar_dashed=astar_dashed, alevel_max=alevel_max
                )
            else:
                # A leading gap marker means the row has no a* column (an
                # A2 / AS combination, e.g. 9701 O/N 2023 'AX (AX2)'); drop
                # it so the length test classifies the row instead of
                # _marks bailing on the dash. Existing rows carry a number
                # here and are unaffected.
                astar_dashed = bool(grade_cells and grade_cells[0] in _GAP)
                gc = grade_cells[1:] if astar_dashed else grade_cells
                rest = ([max_tok] if max_tok is not None else []) + gc
                parsed = _syllabus_row_by_length(
                    rest, where, astar_dashed=astar_dashed, alevel_max=alevel_max
                )
            if parsed is None:
                continue
            level, max_weighted, pairs = parsed

            floor = (_SINGLE_COMPONENT_WEIGHTED_MIN if single
                     else _MAX_WEIGHTED_MIN)
            if max_weighted < floor:
                raise ParseError(
                    f"{where}: weighted maximum {max_weighted} is too small — "
                    f"this looks like a raw component mark, not a weighted "
                    f"total. Do not load it."
                )
            _check_monotonic([mark for _, mark in pairs], max_weighted, where)

            for grade, mark in pairs:
                key = (combination, grade)
                if key in seen:
                    prev_mark, j, prev_sub = seen[key]
                    if prev_mark != mark:
                        raise ParseError(
                            f"{where}: conflicting values for grade "
                            f"{grade}: {prev_mark} then {mark}"
                        )
                    # same boundary under another option label — keep a
                    # plain option code in preference to a sub-code.
                    if prev_sub and not option_is_sub and option is not None:
                        out[j].option_code = option
                        seen[key] = (mark, j, False)
                    continue
                seen[key] = (mark, len(out), option_is_sub)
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
