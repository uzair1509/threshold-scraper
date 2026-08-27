from scraper import timetables, extract

tts = timetables.collect_all()
tt = next(t for t in tts if t.zone == "4")
path = timetables.download(tt)

import pdfplumber
with pdfplumber.open(path) as pdf:
    for i, page in enumerate(pdf.pages, 1):
        for table in page.extract_tables():
            head = table[0] if table else []
            print(f"--- page {i}, {len(table)} rows")
            print(f"    {head}")
            for row in table[1:4]:
                print(f"    {row}")
            print()
