"""
PDF -> raw table rows. No interpretation here.

This layer only gets text and tables out of the file. Deciding what a row
*means* is parse.py's job, and that separation is deliberate: extraction
breaks when Cambridge changes their PDF layout, parsing breaks when they
change their reporting conventions, and you want to know which one hit you.
"""

from dataclasses import dataclass

import pdfplumber


@dataclass
class RawTable:
    page: int
    rows: list[list[str]]


@dataclass
class RawDoc:
    syllabus_code: str
    series: str
    year: int
    text: str
    tables: list[RawTable]
    level: str | None = None   # 'A Level' | 'IGCSE' | 'O Level' — picks the grade scale


def _clean(cell) -> str:
    if cell is None:
        return ""
    return " ".join(str(cell).split())


def extract(path: str, syllabus_code: str, series: str, year: int,
            level: str | None = None) -> RawDoc:
    text_parts = []
    tables = []

    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text_parts.append(page.extract_text() or "")

            for tbl in page.extract_tables():
                rows = [[_clean(c) for c in row] for row in tbl]
                rows = [r for r in rows if any(c for c in r)]
                if rows:
                    tables.append(RawTable(page=i, rows=rows))

    return RawDoc(
        syllabus_code=syllabus_code,
        series=series,
        year=year,
        text="\n".join(text_parts),
        tables=tables,
        level=level,
    )


def dump(doc: RawDoc, limit: int = 3) -> None:
    """Print what came out, so you can see the shape before writing the parser.

    Run this FIRST on a few PDFs. Do not write parsing rules against a
    format you have not looked at.
    """
    print(f"\n=== {doc.syllabus_code} {doc.series} {doc.year} ===")
    print(f"{len(doc.tables)} tables\n")
    for t in doc.tables[:limit]:
        print(f"-- page {t.page}, {len(t.rows)} rows")
        for row in t.rows[:12]:
            print("   ", row)
        if len(t.rows) > 12:
            print(f"    ... {len(t.rows) - 12} more")
        print()
