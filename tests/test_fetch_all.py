"""
Regression test for dbutil.fetch_all: it must keep paging past PostgREST's
1000-row cap. A bare .select() silently returned 1000 of 1623 components.

Run: python tests/test_fetch_all.py   (no pytest, no DB needed)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper.dbutil import fetch_all  # noqa: E402


class _Result:
    def __init__(self, data, count):
        self.data, self.count = data, count


class _Query:
    def __init__(self, rows):
        self.rows, self._start, self._end = rows, 0, None

    def select(self, *_a, **_k):
        return self

    def order(self, *_a, **_k):
        return self

    def range(self, start, end):
        self._start, self._end = start, end
        return self

    def execute(self):
        # The server caps a page at 1000 rows whatever range is asked for.
        end = min(self._end, self._start + 999)
        return _Result(self.rows[self._start:end + 1], len(self.rows))


class _Client:
    def __init__(self, rows):
        self.rows = rows

    def table(self, _name):
        return _Query(self.rows)


def check(n):
    rows = [{"id": i} for i in range(n)]
    got = fetch_all(_Client(rows), "components", "id")
    assert got == rows, f"n={n}: got {len(got)} rows"


for n in (0, 1, 999, 1000, 1001, 1623, 2500):
    check(n)
print("OK - fetch_all returns every row at 0, 1, 999, 1000, 1001, 1623, 2500")
