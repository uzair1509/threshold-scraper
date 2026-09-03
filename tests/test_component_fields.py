"""
Regression test for load._component_fields — the component-code -> (paper,
variant, name) mapping.

This is the exact logic that wrote "Paper 0 variant N" / paper_number 0 for
every 01-09 component in the A-Level load, and crashed (int('A')) on a
letter-suffixed code. It must stay in lock-step with the client's
src/lib/combinations.js (isSequentialComponent / variantOf / paperLabel).

Run: python tests/test_component_fields.py   (no pytest, no DB needed)
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SUPABASE_URL", "http://localhost:0")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-only-not-used")

from scraper.load import _component_fields  # noqa: E402


# --- the client, transcribed from src/lib/combinations.js ---------------

def js_is_sequential(code):
    return re.match(r"^0[0-9]$", str(code)) is not None

def js_variant_of(code):
    s = str(code)
    if js_is_sequential(s):
        return None
    return None if s[-1] == "0" else s[-1]

def js_paper_label(code):
    s = str(code)
    if not re.match(r"^[0-9]{2}$", s):
        return f"Paper {s}" if s else ""
    if js_is_sequential(s):
        return f"Paper {int(s)}"
    v = js_variant_of(s)
    return f"Paper {s[0]}" if v is None else f"Paper {s[0]}, variant {v}"


# --- cases ------------------------------------------------------------------

EXPECT = {
    # sequential: BLANK name (the "Paper 0 variant N" bug is what we're
    # killing); paper_number/variant keep the positional digits to match
    # the rows the 2026-09-02 cleanup left in place. name is never NULL
    # (the column is NOT NULL).
    "01": {"paper_number": 0, "variant": 1, "name": ""},
    "02": {"paper_number": 0, "variant": 2, "name": ""},
    "09": {"paper_number": 0, "variant": 9, "name": ""},
    # no-variant papers
    "50": {"paper_number": 5, "variant": 0, "name": "Paper 5"},
    "60": {"paper_number": 6, "variant": 0, "name": "Paper 6"},
    # paper + zonal variant
    "11": {"paper_number": 1, "variant": 1, "name": "Paper 1 variant 1"},
    "32": {"paper_number": 3, "variant": 2, "name": "Paper 3 variant 2"},
    "69": {"paper_number": 6, "variant": 9, "name": "Paper 6 variant 9"},
    # shapes that don't occur in Cambridge data — must not crash on int('A')
    "1A": {"paper_number": 1, "variant": None, "name": "Paper 1"},
    "7": {"paper_number": 7, "variant": None, "name": "Paper 7"},
    "123": {"paper_number": 1, "variant": 2, "name": "Paper 1 variant 2"},
}

# every 2-digit code Cambridge actually uses, A Level + O Level + IGCSE
REAL_CODES = [
    "01", "02", "03", "04", "05",
    "11", "12", "13", "14", "15", "17",
    "21", "22", "23", "24", "25", "27",
    "31", "32", "33", "34", "35", "36", "37", "38",
    "41", "42", "43", "44", "45",
    "50", "51", "52", "53", "54", "55", "58", "59",
    "60", "61", "62", "63", "65", "68", "69",
]

BAD_NAME = re.compile(r"^Paper [0-9]+ variant [0-9]+$")


def main():
    failures = []

    for code, want in EXPECT.items():
        got = _component_fields(code)
        if got != want:
            failures.append(f"{code!r}: got {got}, want {want}")

    for code in REAL_CODES:
        got = _component_fields(code)

        # 0. name is never NULL (the column is NOT NULL)
        if got["name"] is None:
            failures.append(f"{code!r}: name is None — violates the NOT NULL column")

        # 1. no "Paper 0 ..." label ever
        if got["name"] and got["name"].startswith("Paper 0"):
            failures.append(f"{code!r}: name {got['name']!r} — the Paper 0 bug is back")

        # 2. a sequential code carries a BLANK name (no fabricated label)
        if js_is_sequential(code) and got["name"] != "":
            failures.append(f"{code!r}: sequential but name={got['name']!r} (want '')")

        # 3. a written "Paper N variant M" name must be a real paper+variant code
        if got["name"] and BAD_NAME.match(got["name"]):
            if not re.match(r"^[1-9][0-9]$", code) or got["name"].split()[1] == "0":
                failures.append(f"{code!r}: malformed generic name {got['name']!r}")

        # 4. detection must agree with the client's regex, not drift
        client_sequential = js_is_sequential(code)
        scraper_sequential = got["name"] == "" and str(code).startswith("0")
        if client_sequential != scraper_sequential:
            failures.append(f"{code!r}: sequential detection drift vs client")

        # 5. for a real 2-digit non-sequential code the stored name must
        #    describe the same paper the client shows (client adds a comma)
        if not client_sequential and re.match(r"^[1-9][0-9]$", code):
            client = js_paper_label(code).replace(", variant ", " variant ")
            if got["name"] != client:
                failures.append(f"{code!r}: name {got['name']!r} != client {client!r}")

    if failures:
        print(f"FAIL ({len(failures)}):")
        for f in failures:
            print("  " + f)
        raise SystemExit(1)
    print(f"OK — {len(EXPECT)} explicit cases + {len(REAL_CODES)} real codes, "
          f"consistent with combinations.js")


if __name__ == "__main__":
    main()
