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

# (series, year) — series matches the schema's check constraint. The URL
# slug is derived per qualification by session_slug() below: Cambridge's
# three threshold directories don't always agree on how a given session is
# spelled, so the slug can't be computed once and shared across levels.
SESSIONS = [
    ("M/J", 2026),
    ("F/M", 2026),
    ("O/N", 2025),
    ("M/J", 2025),
    ("F/M", 2025),
    ("O/N", 2024),
    ("M/J", 2024),
    ("F/M", 2024),
    ("O/N", 2023),
    ("M/J", 2023),
    ("F/M", 2023),
    ("O/N", 2022),
    ("M/J", 2022),
    ("F/M", 2022),
]

_MONTH = {"M/J": "june", "F/M": "march", "O/N": "november"}

# Sessions where a qualification's own directory doesn't follow the
# "{month}-{year}" default below. Both are Cambridge's own inconsistency,
# not derivable from a rule:
#   - M/J 2022: A Level and O Level publish it as "june2022" (no hyphen);
#     IGCSE publishes the same session at the hyphenated default instead.
#   - O/N 2024: O Level alone shortens November to "nov-2024"; A Level and
#     IGCSE use the "november-2024" default for that same session.
_SLUG_OVERRIDES = {
    ("A Level", "M/J", 2022): "june2022",
    ("O Level", "M/J", 2022): "june2022",
    ("O Level", "O/N", 2024): "nov-2024",
}


def session_slug(level: str, series: str, year: int) -> str:
    override = _SLUG_OVERRIDES.get((level, series, year))
    if override:
        return override
    return f"{_MONTH[series]}-{year}"

QUALIFICATIONS = {
    "A Level": AS_A_LEVEL,
    "IGCSE": IGCSE,
    "O Level": O_LEVEL,
}

# Every Cambridge AS & A Level, IGCSE and O Level syllabus that publishes
# a grade-threshold PDF, enumerated from the threshold index pages across
# all 14 sessions (each level's full directory, not a hand-picked subset).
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
    # IGCSE -- full directory, including the 9-1-graded syllabuses that
    # parse.py previously could not read. 28 of these are on the 9-1
    # scale, not 27 as originally counted by hand: 0970, 0971, 0972,
    # 0973, 0976, 0977, 0978, 0979, 0980, 0983, 0984, 0985, 0986, 0987,
    # 0989, 0990, 0991, 0992, 0993, 0994, 0995, 7156, 7159, 7160, 7164,
    # 7180, 7184, and 0772 (Cambridge IGCSE (9-1) English (as an
    # Additional Language)) -- 0772 sits outside the 0970-0995/71xx
    # ranges the original count was based on, and was only found because
    # it surfaced structurally (via parse._uses_numeric_grading's "(9-1)"
    # title marker) during the 2026-09-07 close-out load of the
    # remaining non-numeric syllabuses. Which syllabuses use this scale
    # is NOT reliably enumerable by code range or by this list -- see the
    # note above GRADES_NUMERIC in parse.py.
    "0262", "0400", "0408", "0409", "0410", "0411", "0413", "0417",
    "0427", "0444", "0445", "0448", "0450", "0452", "0454", "0455",
    "0457", "0460", "0470", "0471", "0472", "0474", "0475", "0478",
    "0480", "0488", "0490", "0493", "0495", "0499", "0500", "0501",
    "0502", "0504", "0505", "0508", "0509", "0510", "0511", "0513",
    "0518", "0520", "0523", "0524", "0525", "0530", "0531", "0535",
    "0538", "0539", "0544", "0546", "0547", "0548", "0549", "0580",
    "0600", "0606", "0607", "0610", "0620", "0625", "0648", "0652",
    "0653", "0654", "0680", "0695", "0696", "0697", "0698", "0772",
    "0970", "0971", "0972", "0973", "0976", "0977", "0978", "0979",
    "0980", "0983", "0984", "0985", "0986", "0987", "0989", "0990",
    "0991", "0992", "0993", "0994", "0995",
    "7156", "7159", "7160", "7164", "7180", "7184",
    # O Level -- full directory
    "1120", "1123", "2010", "2035", "2047", "2048", "2055", "2058",
    "2059", "2068", "2069", "2147", "2210", "2217", "2251", "2281",
    "3015", "3158", "3180", "3204", "3205", "3226", "3247", "3248",
    "4024", "4037", "4040", "5014", "5038", "5054", "5070", "5090",
    "5129", "5180", "6043", "6065", "6090", "6130", "7094", "7096",
    "7100", "7115", "7707",
    # First seen in the M/J 2027 timetables (7081 is the recoded 7115; 0264 and
    # 0774 the recoded 0450 and 0986; the rest are new). 0523 was already listed.
    "7081", "0264", "0774", "0266", "0479", "0716", "9866",
}

CACHE_DIR = "cache"
REQUEST_DELAY = 1.5      # seconds between requests — be a good citizen
USER_AGENT = "Threshold/0.1 (student project; contact: your-email@example.com)"
