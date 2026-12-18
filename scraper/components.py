"""
Component-code naming, shared by every loader.

Lives here rather than in load.py because load.py connects to Supabase at
import time and raises SystemExit when the env vars are missing; anything
that only needs the naming rule (the timetable loader, the tests) should
not inherit that.
"""

import re

# Component-code shape. The SEQUENTIAL vs PAPER+VARIANT decision is the
# regex from src/lib/combinations.js in the client (isSequentialComponent),
# ported not reinvented — a 0X code is a standalone component, never
# "<paper><variant>". That distinction is the whole fix: the old code did
# int(code[0]) / int(code[1]) unconditionally and wrote name
# "Paper 0 variant N" for every 01-09 component in the A-Level load. 0X
# codes are pervasive in O Level / IGCSE (speaking tests, coursework,
# portfolios, orals), so it had to be fixed before this load.
_SEQUENTIAL_CODE = re.compile(r"^0[0-9]$")          # 01-09: a standalone component
_PAPER_VARIANT_CODE = re.compile(r"^[1-9][0-9]$")   # NM: paper N, zonal variant M


def component_fields(code: str) -> dict:
    """paper_number / variant / name for a Cambridge component code.

      01-09  standalone component (speaking test, coursework, portfolio,
             oral). There is no "Paper 0" and 02/03/04 within one syllabus
             are different components, not variants of one paper — so
             name is BLANK; the client builds the label from the code
             itself via paperLabel(). paper_number / variant keep the
             positional digits only to stay byte-identical to the rows the
             2026-09-02 cleanup left in place (name='', paper_number 0,
             variant = 2nd digit) — nothing reads them for a 0X code.
      N0     paper N with no zonal variant (50, 60)  -> "Paper N"
      NM     paper N, zonal variant M                -> "Paper N variant M"

    `name` is never NULL (the column is NOT NULL); an unrecognised shape
    — letter suffix, single digit, 3+ digits, none of which occur in
    Cambridge's data per the harvest — degrades to "Paper <code>" rather
    than crashing the load on int('A').
    """
    s = str(code)
    paper = int(s[0]) if s[:1].isdigit() else None
    variant = int(s[1]) if len(s) > 1 and s[1].isdigit() else None

    if _SEQUENTIAL_CODE.match(s):
        return {"paper_number": paper, "variant": variant, "name": ""}
    if variant:  # NM — a real zonal variant (variant 0 falls through)
        return {"paper_number": paper, "variant": variant,
                "name": f"Paper {paper} variant {variant}"}
    # N0, single digit, or unrecognised: a paper with no zonal variant
    return {"paper_number": paper, "variant": variant,
            "name": f"Paper {paper}" if paper is not None else f"Paper {s}"}
