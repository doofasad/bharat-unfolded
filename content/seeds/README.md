# The seed sheet

Three tables that describe future episodes. Fill them however you like (GitHub's web
editor, Excel, Google Sheets, or by asking ChatGPT, Claude or Gemini for rows); the same
checks run on every row whoever wrote it.

- `episodes.csv` one row per episode: slug, status, pillar, title, title_main, title_sub, angle, stamp, added_by, added_on
- `facts.csv` one row per fact: slug, claim, value, unit, short, then two sources with publisher, URL and an optional exact quote
- `photos.csv` one row per photo: slug, file, commons_page, author, licence, subject

`status` is `idea` while you are collecting topics and `ready` when the row is complete
enough to build. Only `ready` rows become episodes.

How a row becomes a video:
1. `python3 tools/seed_from_sheet.py` checks the rows and writes `content/topics/<slug>.json`.
2. The daily workflow drafts the nine Hindi lines from those facts (the model may only use the
   figures in the row), then checks the sources live with `tools/verify_sources.py`.
3. Fact gate, photo licence check, voice, render, motion gate, quality gate, frame gate.
4. Only then does it post.

`python3 tools/seed_from_sheet.py --xlsx` writes `content/seeds.xlsx` with the same three
tables as tabs, for editing in Excel or Google Sheets. Commit the CSVs, not the workbook,
if you edit in Excel: keep the CSV the single source of truth.

`python3 tools/queue.py status` prints how many days of runway are left.
