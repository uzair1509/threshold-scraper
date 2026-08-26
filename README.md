# Threshold scraper

Pulls Cambridge grade threshold tables into the Supabase schema.

Source is Cambridge's own site, published openly — no login, no mirrors,
nothing legally grey.

## Setup

```bash
pip install -r requirements.txt

export SUPABASE_URL="https://xxxx.supabase.co"
export SUPABASE_SERVICE_KEY="eyJ..."   # Settings > API > service_role
```

The service key bypasses RLS. That's right for a trusted local script and
wrong everywhere else — it must never reach the React project.

## Workflow

**1. Look at the PDFs before writing any parsing rules.**

```bash
python -m scraper.run --inspect 9709
```

Downloads three Pure Mathematics threshold PDFs and prints the extracted
tables. This is the step people skip, and it's why their parsers are
built on assumptions instead of observations.

**2. Write `scraper/parse.py`.**

Two functions, both currently raising `NotImplementedError`. The
docstrings list the five decisions the PDFs will force on you. This is
your part — it's the layer with the domain knowledge in it, and the layer
someone will ask you about.

**3. Dry run.**

```bash
python -m scraper.run --dry-run
```

Parses everything, writes nothing. Aim for under 10% document failures
before loading; above that the parser is wrong, not the PDFs.

**4. Load.**

```bash
python -m scraper.run
python -m scraper.run --levels "A Level" IGCSE "O Level"
```

Everything upserts, so re-running is safe and a crash halfway costs
nothing.

## Layout

| File | Does | Yours? |
|---|---|---|
| `config.py` | Session URLs, allowlist, politeness delay | tweak freely |
| `fetch.py` | Index scraping, PDF download, disk cache | no |
| `extract.py` | PDF → raw table rows | no |
| `parse.py` | Raw rows → threshold records | **yes** |
| `load.py` | Records → Supabase, coverage report | no |
| `run.py` | CLI | no |

## Facts worth knowing

**History goes back to March 2022 — fourteen sessions.** Not 2015. The
mockup copy says otherwise and needs fixing. Fourteen is enough for a
distribution but it's a small sample, and your predictor's confidence
language should reflect that.

**PDF URLs can't be constructed.** Each carries an arbitrary numeric
prefix (`761524-biology-9700-june-2026-...`), so the index page has to be
read. That's the entire reason this is a scraper.

**Component thresholds run a–e. A\* is syllabus-level, on the weighted
total.** Two different tables, two different scales. Mixing them is the
most damaging bug available to you here.

**Cambridge documents the weighting mechanism themselves** — the page is
"Converting component marks into syllabus grades" under Support and
training → Support for teachers. Read it before writing
`summarisePrediction()`.

**Components created by the scraper land with `verified = true`,** because
the PDFs are authoritative for max marks. The ones seeded from the schema
stay `false` until you check them against a syllabus document.

## Being a good citizen

1.5s between requests, everything cached, ~200 requests for a full A Level
run. Put a real contact address in `config.USER_AGENT` — if you're
scraping someone's site, they should be able to reach you.
