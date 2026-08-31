"""
Package init.

Force stdout/stderr to UTF-8. pdfplumber already hands back real
Unicode -- Cambridge's PDFs use an en-dash (U+2013) in date ranges and
headings, and extract.py preserves it. The loss happens at print():
on Windows the interpreter's console encoding is cp1252, so emitting
that en-dash writes byte 0x96, which the OEM console (or a redirect)
reads back as U+00FB. That is how the range "01/03/2026-30/04/2026"
reaches the terminal as "01/03/2026u-circumflex-30/04/2026".

Reconfiguring here fixes every entry point at once -- run.py, dump_tt.py,
parse_timetable.py -- since they all import the package first.
"""

import sys

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8")
