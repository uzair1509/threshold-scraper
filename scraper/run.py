"""
Orchestrator.

    python -m scraper.run --inspect 9709     # look at the PDFs first
    python -m scraper.run --dry-run          # parse, don't write
    python -m scraper.run                    # full load
"""

import argparse
import sys

from . import config, fetch, extract


def cmd_inspect(syllabus_code: str, limit: int) -> None:
    """Download a few PDFs for one syllabus and print the extracted tables.

    Do this before writing anything in parse.py.
    """
    print(f"Finding {syllabus_code} documents...")
    docs = [d for d in fetch.collect_all(["A Level"])
            if d.syllabus_code == syllabus_code][:limit]

    if not docs:
        print(f"None found. Is {syllabus_code} in SYLLABUS_ALLOWLIST?")
        return

    for d in docs:
        path = fetch.download(d)
        raw = extract.extract(path, d.syllabus_code, d.series, d.year, d.level)
        extract.dump(raw)


def cmd_load(dry_run: bool, levels: list[str]) -> None:
    from . import parse

    print("Collecting documents...")
    docs = fetch.collect_all(levels)
    print(f"{len(docs)} documents total\n")

    comp_rows, syl_rows, failures = [], [], []

    for i, d in enumerate(docs, 1):
        label = f"{d.syllabus_code} {d.series}{d.year}"
        try:
            path = fetch.download(d)
            raw = extract.extract(path, d.syllabus_code, d.series, d.year, d.level)
            c = parse.parse_components(raw)
            s = parse.parse_syllabus(raw)
            comp_rows.extend(c)
            syl_rows.extend(s)
            print(f"[{i}/{len(docs)}] {label}: {len(c)} component, {len(s)} syllabus")
        except NotImplementedError:
            print("\nparse.py is still a stub. Write it, then re-run.")
            print("Start with: python -m scraper.run --inspect 9709")
            sys.exit(1)
        except Exception as e:
            failures.append((label, repr(e)))
            print(f"[{i}/{len(docs)}] {label}: FAILED {e}")

    print(f"\nParsed {len(comp_rows)} component and {len(syl_rows)} syllabus rows")

    if failures:
        print(f"\n{len(failures)} documents failed:")
        for label, err in failures[:20]:
            print(f"  {label}: {err}")
        # A high failure rate means the parser is wrong, not that the
        # PDFs are weird. Fix it before loading a partial dataset.
        rate = len(failures) / max(len(docs), 1)
        if rate > 0.1:
            print(f"\n{rate:.0%} failure rate — too high. Not loading.")
            sys.exit(1)

    if dry_run:
        print("\nDry run, nothing written.")
        return

    from . import load
    new_syllabuses = load.ensure_syllabuses(
        (d.syllabus_code, d.title, d.level) for d in docs
    )
    if new_syllabuses:
        print(f"Created {new_syllabuses} syllabuses from the index")
    created = load.ensure_components(comp_rows)
    if created:
        print(f"Created {created} components from PDF data")
    print(f"Loaded {load.load_component_thresholds(comp_rows)} component thresholds")
    print(f"Loaded {load.load_syllabus_thresholds(syl_rows)} syllabus thresholds")
    load.coverage_report()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--inspect", metavar="CODE",
                   help="print extracted tables for one syllabus and exit")
    p.add_argument("--limit", type=int, default=3,
                   help="how many documents to inspect (default 3)")
    p.add_argument("--dry-run", action="store_true",
                   help="parse everything but write nothing")
    p.add_argument("--levels", nargs="+", default=["A Level"],
                   choices=list(config.QUALIFICATIONS))
    args = p.parse_args()

    if args.inspect:
        cmd_inspect(args.inspect, args.limit)
    else:
        cmd_load(args.dry_run, args.levels)


if __name__ == "__main__":
    main()
