"""
Threshold records -> Supabase.

Runs with the service_role key, which bypasses RLS. That is correct here
(this is a trusted local script writing reference data) and catastrophic
anywhere near a browser.

Everything is idempotent: re-running the whole scraper produces the same
database, so a crash halfway through costs you nothing.

NOTE ON SYLLABUS THRESHOLDS
---------------------------
Syllabus boundaries are published per COMBINATION of components sat, not
per subject. 9709 M/J 2026 has a* at 222 for '12, 32, 42, 52' and 234 for
'13, 33, 53, 63'. Any upsert keyed on (syllabus, session, grade) alone
collapses ten combinations into six rows and keeps whichever wrote last —
silently, with plausible numbers. The conflict target below therefore
includes `components`, and the matching database constraint must too.
"""

import os
import re
from collections import defaultdict

from supabase import create_client

_url = os.environ.get("SUPABASE_URL")
_key = os.environ.get("SUPABASE_SERVICE_KEY")

if not _url or not _key:
    raise SystemExit(
        "Set SUPABASE_URL and SUPABASE_SERVICE_KEY in your environment.\n"
        "The service key is in Settings > API. Never commit it."
    )

sb = create_client(_url, _key)


# --- id lookups, cached ------------------------------------------------

_session_ids: dict[tuple[str, int], int] = {}
_component_ids: dict[tuple[str, str], int] = {}


def session_id(series: str, year: int) -> int:
    key = (series, year)
    if key not in _session_ids:
        r = (sb.table("exam_sessions").select("id")
             .eq("series", series).eq("year", year).execute())
        if not r.data:
            raise KeyError(f"No exam_session for {series} {year}")
        _session_ids[key] = r.data[0]["id"]
    return _session_ids[key]


def component_id(syllabus_code: str, component_code: str) -> int | None:
    key = (syllabus_code, component_code)
    if key not in _component_ids:
        r = (sb.table("components").select("id")
             .eq("syllabus_code", syllabus_code)
             .eq("component_code", component_code).execute())
        _component_ids[key] = r.data[0]["id"] if r.data else None
    return _component_ids[key]


# --- writes ------------------------------------------------------------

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


def _component_fields(code: str) -> dict:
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


_KNOWN_LEVELS = {"A Level", "AS Level", "O Level", "IGCSE"}
_TITLE_PREFIX = re.compile(r"^Cambridge (International )?(IGCSE|O Level|AS & A Level|A Level)\s+", re.I)


def ensure_syllabuses(entries) -> int:
    """Create any syllabus the index links but the DB lacks.

    `components.syllabus_code` and `syllabus_thresholds.syllabus_code` are
    foreign keys onto `syllabuses.code`, so the parent row has to exist
    first. The A-Level load never needed this — all 71 A-Level syllabuses
    were in the schema seed — but O Level / IGCSE are not, so the code
    that assumed a pre-seeded table is the reason this step exists.

    `entries` is an iterable of (code, title, level). Existing rows are
    left untouched; only genuinely-missing codes are inserted. Titles are
    stripped of the "Cambridge IGCSE / O Level" prefix some index pages
    carry so they read like the seeded ones ("Biology", not "Cambridge
    IGCSE Biology").
    """
    want = {}
    for code, title, level in entries:
        code = str(code)
        if level not in _KNOWN_LEVELS:
            raise ValueError(f"{code}: unexpected level {level!r}")
        clean = _TITLE_PREFIX.sub("", (title or "").strip()).strip() or code
        want.setdefault(code, (clean, level))

    existing = {r["code"] for r in
                sb.table("syllabuses").select("code")
                  .in_("code", list(want)).execute().data}

    payload = [{"code": c, "title": t, "level": lv}
               for c, (t, lv) in want.items() if c not in existing]

    if payload:
        sb.table("syllabuses").insert(payload).execute()
    return len(payload)


def ensure_components(rows) -> int:
    """Create any component the PDFs mention but the DB lacks.

    The PDFs are authoritative for max_raw_mark — that's why components
    sourced this way land with verified = true, while the seeded guesses
    stay false until checked.

    Existing components are left untouched (the guard below), so this
    never rewrites a name the client-side cleanup already fixed.

    max_weighted_mark is deliberately NOT set here. A component's raw
    maximum is not its contribution to the weighted syllabus total: a
    75-mark P1 does not carry 75 of the 250. Writing the raw max into
    that column would make it look populated while being wrong, which is
    worse than leaving it null.
    """
    wanted = {}
    for r in rows:
        wanted[(r.syllabus_code, r.component_code)] = r.max_raw_mark

    payload = []
    for (syl, comp), max_mark in wanted.items():
        if component_id(syl, comp) is not None:
            continue
        payload.append({
            "syllabus_code": syl,
            "component_code": comp,
            **_component_fields(comp),
            "max_raw_mark": max_mark,
            "verified": True,
        })

    if payload:
        sb.table("components").upsert(
            payload, on_conflict="syllabus_code,component_code"
        ).execute()
        _component_ids.clear()

    return len(payload)


def verify_max_raw_marks(rows) -> int:
    """Correct seeded guesses against the PDFs, and flag disagreements.

    Components seeded by hand carry verified = false and a guessed
    max_raw_mark. The PDFs are authoritative, so where they differ the
    PDF wins — but a difference is worth printing, because it usually
    means the seed was wrong about which paper is which.
    """
    wanted = {}
    for r in rows:
        wanted[(r.syllabus_code, r.component_code)] = r.max_raw_mark

    updated = 0
    for (syl, comp), max_mark in wanted.items():
        r = (sb.table("components")
             .select("id, max_raw_mark, verified")
             .eq("syllabus_code", syl)
             .eq("component_code", comp).execute())
        if not r.data:
            continue
        row = r.data[0]
        if row.get("verified") and row.get("max_raw_mark") == max_mark:
            continue
        if row.get("max_raw_mark") not in (None, max_mark):
            print(f"  ! {syl}/{comp}: seeded max {row['max_raw_mark']}, "
                  f"PDF says {max_mark} — using the PDF")
        (sb.table("components")
         .update({"max_raw_mark": max_mark, "verified": True})
         .eq("id", row["id"]).execute())
        updated += 1

    return updated


def load_component_thresholds(rows) -> int:
    payload = []
    skipped = 0

    for r in rows:
        cid = component_id(r.syllabus_code, r.component_code)
        if cid is None:
            skipped += 1
            continue
        payload.append({
            "component_id": cid,
            "session_id": session_id(r.series, r.year),
            "grade": r.grade,
            "raw_mark": r.raw_mark,
        })

    if skipped:
        print(f"  ! {skipped} rows had no matching component")

    for chunk in _chunks(payload, 500):
        sb.table("component_thresholds").upsert(
            chunk, on_conflict="component_id,session_id,grade"
        ).execute()

    return len(payload)


def load_syllabus_thresholds(rows) -> int:
    """Upsert keyed on the COMBINATION as well as the session and grade.

    Requires this constraint on the table:

        alter table syllabus_thresholds
          add constraint syllabus_thresholds_combination_key
          unique (syllabus_code, session_id, components, grade);

    and `components` must be NOT NULL — Postgres treats NULLs as distinct
    in a unique index, so a nullable column gives no protection.
    """
    payload = [{
        "syllabus_code": r.syllabus_code,
        "session_id": session_id(r.series, r.year),
        "components": r.components,
        "grade": r.grade,
        "weighted_mark": r.weighted_mark,
        "max_weighted_mark": r.max_weighted_mark,
        "level": r.level,
        "option_code": r.option_code,
    } for r in rows]

    _assert_no_collisions(payload)

    for chunk in _chunks(payload, 500):
        sb.table("syllabus_thresholds").upsert(
            chunk, on_conflict="syllabus_code,session_id,components,grade"
        ).execute()

    return len(payload)


def _assert_no_collisions(payload) -> None:
    """Two different marks under one key means the key is too coarse.

    This is the check that would have caught the original bug before it
    reached the database rather than after.
    """
    seen: dict[tuple, int] = {}
    for row in payload:
        key = (row["syllabus_code"], row["session_id"],
               row["components"], row["grade"])
        prior = seen.get(key)
        if prior is not None and prior != row["weighted_mark"]:
            raise ValueError(
                f"Key collision: {key} has both {prior} and "
                f"{row['weighted_mark']}. The conflict target is too "
                f"coarse — do not load."
            )
        seen[key] = row["weighted_mark"]


def _fetch_all(table: str, columns: str, order_by: tuple[str, ...]) -> list[dict]:
    """Every row from `table`, not just PostgREST's first page.

    A bare .select() is capped server-side (1000 rows by default), so
    anything counting rows off one has to page or it silently describes
    only that first page. coverage_report did exactly that: it reported
    9702 at 153 level-A rows when the table held 504, and dropped 9702's
    40 AS rows entirely because they sat past the cap. Ordering by a
    unique key keeps rows from shifting between page requests.
    """
    page = 1000
    start = 0
    rows: list[dict] = []
    while True:
        q = sb.table(table).select(columns, count="exact")
        for col in order_by:
            q = q.order(col)
        chunk = q.range(start, start + page - 1).execute()
        rows.extend(chunk.data)
        total = chunk.count
        if not chunk.data or (total is not None and len(rows) >= total):
            return rows
        start += page


def coverage_report() -> None:
    """What you actually have. Run after every load."""
    rows = _fetch_all(
        "component_thresholds",
        "component_id, components(syllabus_code)",
        ("component_id", "session_id", "grade"),
    )

    by_syl = defaultdict(int)
    for row in rows:
        c = row.get("components") or {}
        by_syl[c.get("syllabus_code", "?")] += 1

    print("\nBoundaries loaded:")
    for syl, n in sorted(by_syl.items()):
        print(f"  {syl}: {n}")
    print(f"  total: {sum(by_syl.values())}")

    srows = _fetch_all(
        "syllabus_thresholds",
        "syllabus_code, level, components, max_weighted_mark",
        ("syllabus_code", "session_id", "components", "grade"),
    )

    print("\nSyllabus rows:")
    by_level = defaultdict(int)
    for row in srows:
        by_level[(row.get("syllabus_code"), row.get("level"))] += 1
    for (syl, level), n in sorted(by_level.items(), key=lambda x: (x[0][0] or "", x[0][1] or "")):
        print(f"  {syl} {level}: {n}")

    # Scale guard: raw component marks must never appear here. A
    # single-component 'combination' (a one-paper entry route) is exempt —
    # its weighted maximum legitimately equals that paper's raw maximum,
    # which is below 90. Only a multi-component row under 90 is suspect.
    maxima = sorted({row.get("max_weighted_mark") for row in srows if row.get("max_weighted_mark")})
    print(f"  distinct weighted maxima: {maxima}")
    multi_low = {
        row.get("max_weighted_mark")
        for row in srows
        if row.get("max_weighted_mark")
        and row.get("max_weighted_mark") < 90
        and "," in (row.get("components") or "")
    }
    if multi_low:
        print(f"  ! multi-component weighted maxima below 90 {sorted(multi_low)} — "
              f"raw marks leaked into the weighted table; investigate before "
              f"trusting the predictor")


def _chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]
