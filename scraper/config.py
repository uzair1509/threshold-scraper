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

# Every Cambridge AS & A Level syllabus that publishes a grade-threshold
# PDF (enumerated from the threshold index pages across all 14 sessions),
# plus a narrow IGCSE / O Level set.
#   IGCSE:   0580
#   O Level: 4024 (Mathematics D) 5070 (Chemistry) 2210 (Computer Science)
SYLLABUS_ALLOWLIST = {
    # A Level -- sciences / maths / social sciences (proven first)
    "9709", "9702", "9701", "9700", "9093", "9708",
    # A Level -- the rest of the AS & A Level directory
    "8021", "8022", "8027", "8028", "8041", "8238", "8281", "8291",
    "8386", "8665", "8673", "8675", "8680", "8681", "8682", "8683",
    "8684", "8685", "8686", "8687", "8689", "8695",
    "9084", "9231", "9239", "9274", "9395", "9396", "9479", "9481",
    "9482", "9483", "9484", "9487", "9488", "9489", "9607", "9609",
    "9618", "9626", "9631", "9676", "9680", "9686", "9687", "9689",
    "9693", "9694", "9695", "9696", "9699", "9705", "9706", "9715",
    "9716", "9717", "9718", "9719", "9844", "9868", "9897", "9898",
    "9980", "9990",
    # IGCSE
    "0580",
    # O Level
    "4024", "5070", "2210",
}

CACHE_DIR = "cache"
REQUEST_DELAY = 1.5      # seconds between requests — be a good citizen
USER_AGENT = "Threshold/0.1 (student project; contact: your-email@example.com)"
