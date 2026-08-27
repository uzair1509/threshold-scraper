"""
Write collected paper links into paper_links.

Examiner reports cover a whole session rather than one component, so they
are attached to every component of that syllabus in that session â€” that
way the UI can show all three documents on one row without a special case.
"""

import os
from collections import defaultdict

from supabase import create_client

from . import papers

_sb = None


def sb():
    global _sb
    if _sb is None:
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_SERVICE_KEY")
        if not url or not key:
            raise SystemExit(
                "Set SUPABASE_URL and SUPABASE_SERVICE_KEY (see .env)"
            )
        _sb = create_client(url, key)
    return _sb


def _component_index() -> dict[tuple[str, str], int]:
    """(syllabus_code, component_code) -> component id"""
    rows = sb().table("components").select("id, syllabus_code, component_code").execute().data
    return {(r["syllabus_code"], r["component_code"]): r["id"] for r in rows}


def _components_by_syllabus() -> dict[str, list[int]]:
    rows = sb().table("components").select("id, syllabus_code").execute().data
    out = defaultdict(list)
    for r in rows:
        out[r["syllabus_code"]].append(r["id"])
    return out


def _session_index() -> dict[tuple[str, int], int]:
    """(series, year) -> session id"""
    rows = sb().table("exam_sessions").select("id, series, year").execute().data
    return {(r["series"], r["year"]): r["id"] for r in rows}


def load(links: list[papers.PaperLink]) -> int:
    comps = _component_index()
    by_syllabus = _components_by_syllabus()
    sessions = _session_index()

    rows = []
    unmatched = []

    for l in links:
        session_id = sessions.get((l.series, l.year))
        if session_id is None:
            unmatched.append(f"{l.syllabus_code} {l.series}{l.year}: no such session")
            continue

        if l.kind == "er":
            # One report per session â€” attach to every component so the UI
            # can show it alongside any paper from that session.
            targets = by_syllabus.get(l.syllabus_code, [])
            if not targets:
                unmatched.append(f"{l.syllabus_code}: no components")
            for cid in targets:
                rows.append({
                    "component_id": cid,
                    "session_id": session_id,
                    "kind": l.kind,
                    "url": l.url,
                })
            continue

        cid = comps.get((l.syllabus_code, l.component_code))
        if cid is None:
            unmatched.append(
                f"{l.syllabus_code}/{l.component_code}: no such component"
            )
            continue

        rows.append({
            "component_id": cid,
            "session_id": session_id,
            "kind": l.kind,
            "url": l.url,
        })

    if unmatched:
        print(f"\n{len(unmatched)} links could not be matched:")
        for u in unmatched[:20]:
            print(f"  {u}")

    if not rows:
        return 0

    # Upsert so re-running is safe.
    sb().table("paper_links").upsert(
        rows, on_conflict="component_id,session_id,kind"
    ).execute()
    return len(rows)


def main():
    print("Collecting past papers...")
    links = papers.collect_all()
    print(f"\n{len(links)} documents found")

    n = load(links)
    print(f"Loaded {n} paper links")

    counts = sb().table("paper_links").select("kind", count="exact").execute()
    print(f"paper_links now holds {counts.count} rows")


if __name__ == "__main__":
    main()


