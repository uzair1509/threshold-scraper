"""
Load PapaCambridge's official CAIE examination documents into paper_links.

The database contract is the same as scraper/load_papers.py:
    unique(component_id, session_id, kind)

No HTTP requests are made here.
"""

import os
from collections import defaultdict

from supabase import create_client

from . import papacambridge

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
    rows = (
        sb()
        .table("components")
        .select("id, syllabus_code, component_code")
        .execute()
        .data
    )
    return {(r["syllabus_code"], r["component_code"]): r["id"] for r in rows}


def _components_by_syllabus() -> dict[str, list[int]]:
    rows = sb().table("components").select("id, syllabus_code").execute().data
    out = defaultdict(list)
    for r in rows:
        out[r["syllabus_code"]].append(r["id"])
    return out


def _session_index() -> dict[tuple[str, int], int]:
    rows = sb().table("exam_sessions").select("id, series, year").execute().data
    return {(r["series"], r["year"]): r["id"] for r in rows}


def load(links: list[papacambridge.PaperLink]) -> int:
    comps = _component_index()
    by_syllabus = _components_by_syllabus()
    sessions = _session_index()

    rows = []
    unmatched = []

    for link in links:
        session_id = sessions.get((link.series, link.year))
        if session_id is None:
            unmatched.append(
                f"{link.syllabus_code} {link.series}{link.year}: "
                "no such session"
            )
            continue

        if link.kind == "er":
            # Examiner reports cover a whole session, so preserve the existing
            # UI convention by attaching the report to every component.
            targets = by_syllabus.get(link.syllabus_code, [])
            if not targets:
                unmatched.append(f"{link.syllabus_code}: no components")
                continue

            for cid in targets:
                rows.append({
                    "component_id": cid,
                    "session_id": session_id,
                    "kind": link.kind,
                    "url": link.url,
                })
            continue

        if link.component_code is None:
            unmatched.append(
                f"{link.syllabus_code}/{link.year}/{link.kind}: "
                "document has no component"
            )
            continue

        cid = comps.get((link.syllabus_code, link.component_code))
        if cid is None:
            unmatched.append(
                f"{link.syllabus_code}/{link.component_code}: "
                f"no such component ({link.kind})"
            )
            continue

        rows.append({
            "component_id": cid,
            "session_id": session_id,
            "kind": link.kind,
            "url": link.url,
        })

    if unmatched:
        print(f"\n{len(unmatched)} documents could not be matched:")
        for item in unmatched[:50]:
            print(f"  {item}")
        if len(unmatched) > 50:
            print(f"  ... and {len(unmatched) - 50} more")

    if not rows:
        return 0

    # The existing paper_links schema uses this real unique key.
    for chunk in _chunks(rows, 500):
        sb().table("paper_links").upsert(
            chunk,
            on_conflict="component_id,session_id,kind",
        ).execute()

    return len(rows)


def _chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def main():
    print("Collecting official Cambridge documents from PapaCambridge...")
    links = papacambridge.collect_all()
    print(f"\n{len(links)} official documents found")

    n = load(links)
    print(f"Loaded {n} paper links")

    counts = (
        sb()
        .table("paper_links")
        .select("kind", count="exact")
        .execute()
    )
    print(f"paper_links now holds {counts.count} rows")


if __name__ == "__main__":
    main()
