"""
Shared Supabase read helpers.

Kept free of any import-time connection so every loader (and the tests)
can use it.
"""


def fetch_all(client, table: str, columns: str,
              order_by: tuple[str, ...] = ("id",)) -> list[dict]:
    """Every row from `table`, not just PostgREST's first page.

    A bare .select() is capped server-side (1000 rows by default) with no
    error, so anything building an index or counting rows off one silently
    describes only that first page. This has bitten three times:
      - coverage_report reported 9702 at 153 level-A rows when the table
        held 504, and dropped 9702's 40 AS rows entirely;
      - the timetable loader's component index saw 1000 of 1623 rows, so
        existing components looked missing and their exam dates were
        skipped;
      - the papers loaders had the same index.
    Ordering by a unique key keeps rows from shifting between page
    requests.
    """
    page = 1000
    start = 0
    rows: list[dict] = []
    while True:
        q = client.table(table).select(columns, count="exact")
        for col in order_by:
            q = q.order(col)
        chunk = q.range(start, start + page - 1).execute()
        rows.extend(chunk.data)
        total = chunk.count
        if not chunk.data or (total is not None and len(rows) >= total):
            return rows
        start += page
