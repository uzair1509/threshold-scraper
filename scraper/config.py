"""
Which session index pages to scrape.

Cambridge publishes one page per session per qualification, and each page
links out to one PDF per syllabus. The PDF filenames carry an arbitrary
numeric prefix (761524-biology-9700-...), so URLs cannot be constructed —
the index page has to be read.

History available as of Aug 2026: March 2022 onwards. Fourteen sessions,
not thirty. Anything claiming deeper history is wrong.
"""

BASE = "https://www.cambridgeinternational.org"

AS_A_LEVEL = f"{BASE}/programmes-and-qualifications/cambridge-advanced/cambridge-international-as-and-a-levels/grade-threshold-tables"
IGCSE = f"{BASE}/programmes-and-qualifications/cambridge-upper-secondary/cambridge-igcse/grade-threshold-tables"
O_LEVEL = f"{BASE}/programmes-and-qualifications/cambridge-upper-secondary/cambridge-o-level/grade-threshold-tables"

# (url_slug, series, year) — series matches the schema's check constraint
SESSIONS = [
    ("june-2026",     "M/J", 2026),
    ("march-2026",    "F/M", 2026),
    ("november-2025", "O/N", 2025),
    ("june-2025",     "M/J", 2025),
    ("march-2025",    "F/M", 2025),
    ("november-2024", "O/N", 2024),
    ("june-2024",     "M/J", 2024),
    ("march-2024",    "F/M", 2024),
    ("november-2023", "O/N", 2023),
    ("june-2023",     "M/J", 2023),
    ("march-2023",    "F/M", 2023),
    ("november-2022", "O/N", 2022),
    ("june2022",      "M/J", 2022),   # note: no hyphen, Cambridge's typo not ours
    ("march-2022",    "F/M", 2022),
]

QUALIFICATIONS = {
    "A Level": AS_A_LEVEL,
    "IGCSE": IGCSE,
    "O Level": O_LEVEL,
}

# Start narrow. Widen once the parser is proven.
#   A Level: 9709 9702 9701 9700 9093 9708
#   IGCSE:   0580
#   O Level: 4024 (Mathematics D) 5070 (Chemistry) 2210 (Computer Science)
SYLLABUS_ALLOWLIST = {
    "9709", "9702", "9701", "9700", "9093", "9708",
    "0580",
    "4024", "5070", "2210",
}

CACHE_DIR = "cache"
REQUEST_DELAY = 1.5      # seconds between requests — be a good citizen
USER_AGENT = "Threshold/0.1 (student project; contact: your-email@example.com)"
