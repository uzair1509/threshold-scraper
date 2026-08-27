"""
Load timetables and exam dates into Supabase.

One timetable row per (session, zone), then one exam_dates row per
component in it. Collector and parser do the fetching and reading; this
module only writes.

    python -m scraper.load_timetables            # every zone, both series
    python -m scraper.load_timetables --zone 4   # one zone
"""

import argparse
import os

from supabase import create_client

from . import config, timetables, parse_timetable

_sb = None


def sb():
    global _sb
    if _sb is None:
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_SERVICE_KEY")
        if not url or not key:
            raise SystemExit("Set SUPABASE_URL and SUPABASE_SERVICE_KEY (see .env)")
        _sb = create_client(url, key)
    return _sb


def _session_index() -> dict[tuple[str, int], int]:
    rows = sb().table("exam_sessions").select("id, series, year").execute().data
    return {(r["series"], r["year"]): r["id"] for r in rows}


def _component_index() -> dict[tuple[str, str], int]:
    rows = (
        sb().table("components")
        .select("id, syllabus_code, component_code")
        .execute().data
    )
    return {(r["syllabus_code"], r["component_code"]): r["id"] for r in rows}


def load_one(tt: timetables.Timetable, sessions, comps, allow) -> int:
    session_id = sessions.get((tt.series, tt.year))
    if session_id is None:
        print(f"  ! {tt.series} {tt.year} zone {tt.zone}: no such session, skipping")
        return 0

    path = timetables.download(tt)

    try:
        slots = parse_timetable.parse(path, allow)
    except parse_timetable.ParseError as e:
        print(f"  ! {tt.series} {tt.year} zone {tt.zone}: {e}")
        return 0

    # Upsert the timetable itself, then read back its id.
    sb().table("timetables").upsert(
        {"session_id": session_id, "zone": tt.zone, "url": tt.url},
        on_conflict="session_id,zone",
    ).execute()

    got = (
        sb().table("timetables")
        .select("id")
        .eq("session_id", session_id)
        .eq("zone", tt.zone)
        .execute().data
    )
    if not got:
        print(f"  ! {tt.zone}: timetable row missing after upsert")
        return 0
    timetable_id = got[0]["id"]

    rows, unmatched = [], []
    for s in slots:
        cid = comps.get((s.syllabus_code, s.component_code))
        if cid is None:
            unmatched.append(f"{s.syllabus_code}/{s.component_code}")
            continue
        rows.append({
            "timetable_id": timetable_id,
            "component_id": cid,
            "exam_date": s.exam_date.isoformat(),
            "sitting": s.sitting,
            "duration_min": s.duration_min,
        })

    if unmatched:
        # Usually a component Cambridge timetables but we never scraped
        # thresholds for. Worth seeing, not worth stopping over.
        print(f"    {len(unmatched)} not in components: {', '.join(unmatched[:8])}")

    if rows:
        sb().table("exam_dates").upsert(
            rows, on_conflict="timetable_id,component_id"
        ).execute()

    print(f"  {tt.series} {tt.year} zone {tt.zone}: {len(rows)} exams")
    return len(rows)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--zone", help="just one zone")
    p.add_argument("--all", action="store_true",
                   help="every syllabus, not just the allowlist")
    args = p.parse_args()

    print("Finding timetables...")
    found = timetables.collect_all()
    if args.zone:
        found = [t for t in found if t.zone == args.zone]

    if not found:
        raise SystemExit("No timetables found.")

    print(f"\n{len(found)} to load\n")

    sessions = _session_index()
    comps = _component_index()
    allow = None if args.all else config.SYLLABUS_ALLOWLIST

    total = sum(load_one(t, sessions, comps, allow) for t in found)
    print(f"\nLoaded {total} exam dates")

    count = sb().table("exam_dates").select("component_id", count="exact").execute()
    print(f"exam_dates now holds {count.count} rows")


if __name__ == "__main__":
    main()
