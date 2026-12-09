#!/usr/bin/env python3
"""Compile the seed sheet into topic seeds the daily job can draft from.

The sheet is three tables, kept as CSV in content/seeds/ (and mirrored into
content/seeds.xlsx so it opens in Excel or Google Sheets):

  episodes.csv  slug,status,pillar,title,title_main,title_sub,angle,stamp,added_by,added_on
  facts.csv     slug,claim,value,unit,short,src1_url,src1_publisher,src2_url,src2_publisher
  photos.csv    slug,file,commons_page,author,licence

status is "idea" (not runnable yet) or "ready" (runnable). Any row that is ready and
passes the checks below becomes content/topics/<slug>.json. Rows already used, already
queued, or already failed are left alone so a rebuild never re-runs an episode.

Usage:
  python3 tools/seed_from_sheet.py                 compile ready rows
  python3 tools/seed_from_sheet.py --strict        exit 1 if any row is invalid
  python3 tools/seed_from_sheet.py --xlsx          write content/seeds.xlsx from the CSVs
  python3 tools/seed_from_sheet.py --from-xlsx     read content/seeds.xlsx instead of the CSVs
"""
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = os.path.join(ROOT, "content", "seeds")
TOPICS = os.path.join(ROOT, "content", "topics")
QUEUE = os.path.join(ROOT, "content", "queue.json")
XLSX = os.path.join(ROOT, "content", "seeds.xlsx")
MUSIC = {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"}
ALLOWED_LICENCE = ("cc0", "cc by", "public domain", "godl")
SLUG = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
TABLES = {"episodes": "episodes.csv", "facts": "facts.csv", "photos": "photos.csv"}


def read_csv(name):
    path = os.path.join(SEEDS, TABLES[name])
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def read_xlsx():
    from openpyxl import load_workbook
    wb = load_workbook(XLSX, read_only=True, data_only=True)
    out = {}
    for name in TABLES:
        if name not in wb.sheetnames:
            out[name] = []
            continue
        rows = list(wb[name].iter_rows(values_only=True))
        if not rows:
            out[name] = []
            continue
        head = [str(h or "").strip() for h in rows[0]]
        out[name] = [dict(zip(head, [("" if c is None else str(c)).strip() for c in r])) for r in rows[1:]]
    return out


def write_xlsx():
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for name in TABLES:
        rows = read_csv(name)
        ws = wb.create_sheet(name)
        head = list(rows[0].keys()) if rows else []
        if head:
            ws.append(head)
            for row in rows:
                ws.append([row.get(h, "") for h in head])
            for i, col in enumerate(head, start=1):
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(12, min(45, len(col) + 8))
            ws.freeze_panes = "A2"
    wb.save(XLSX)
    print("wrote", XLSX)


def used_slugs():
    used = set()
    if os.path.exists(QUEUE):
        for entry in json.load(open(QUEUE, encoding="utf-8"))["episodes"]:
            used.add(os.path.basename(entry["dir"].rstrip("/")))
    if os.path.isdir(TOPICS):
        for name in os.listdir(TOPICS):
            if not name.endswith(".json"):
                continue
            try:
                seed = json.load(open(os.path.join(TOPICS, name), encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if seed.get("used") or seed.get("slug") in used:
                used.add(seed.get("slug"))
    return used


def check_episode(row, facts, photos):
    bad = []
    slug = row["slug"]
    if not SLUG.match(slug):
        bad.append("%s: slug must look like 03-atal-tunnel" % slug)
    for key in ("title", "title_main", "pillar", "angle"):
        if not row.get(key):
            bad.append("%s: missing %s" % (slug, key))
    if len(facts) < 3:
        bad.append("%s: needs at least 3 facts, has %d" % (slug, len(facts)))
    if len(photos) < 2:
        bad.append("%s: needs at least 2 photos, has %d" % (slug, len(photos)))
    for f in facts:
        if not f.get("claim"):
            bad.append("%s: a fact row has no claim" % slug)
        urls = [f.get("src1_url", ""), f.get("src2_url", "")]
        pubs = [f.get("src1_publisher", ""), f.get("src2_publisher", "")]
        if any(not u.startswith("https://") for u in urls):
            bad.append("%s: every fact needs two https source URLs: %s" % (slug, f.get("claim", "")[:60]))
        if len(set(urls)) < 2:
            bad.append("%s: the two sources must be different URLs: %s" % (slug, f.get("claim", "")[:60]))
        if any(not p for p in pubs) or len({p.lower() for p in pubs}) < 2:
            bad.append("%s: the two sources must be different publishers: %s" % (slug, f.get("claim", "")[:60]))
        if any("example.com" in u for u in urls):
            bad.append("%s: placeholder source URL left in: %s" % (slug, f.get("claim", "")[:60]))
    files = set()
    for p in photos:
        if not p.get("file") or not re.search(r"\.(jpe?g|png)$", p["file"], re.I):
            bad.append("%s: photo needs a .jpg or .png file name" % slug)
        if p.get("file") in files:
            bad.append("%s: duplicate photo file %s" % (slug, p.get("file")))
        files.add(p.get("file"))
        if not p.get("commons_page", "").startswith("https://commons.wikimedia.org/wiki/File:"):
            bad.append("%s: photo %s needs its Wikimedia Commons page" % (slug, p.get("file")))
        if not p.get("author"):
            bad.append("%s: photo %s needs an author" % (slug, p.get("file")))
        if not p.get("licence") or not p["licence"].lower().startswith(ALLOWED_LICENCE):
            bad.append("%s: photo %s licence must be CC0, CC BY, CC BY-SA, public domain or GODL, got '%s'"
                       % (slug, p.get("file"), p.get("licence")))
    return bad


def main():
    if "--xlsx" in sys.argv:
        write_xlsx()
        return 0
    strict = "--strict" in sys.argv
    if os.path.exists(XLSX) and "--from-xlsx" in sys.argv:
        tables = read_xlsx()
        print("reading content/seeds.xlsx")
    else:
        tables = {name: read_csv(name) for name in TABLES}

    by_slug = {}
    for row in tables["episodes"]:
        if row.get("slug"):
            by_slug.setdefault(row["slug"], {"row": row, "facts": [], "photos": []})
    for row in tables["facts"]:
        if row.get("slug") in by_slug:
            by_slug[row["slug"]]["facts"].append(row)
    for row in tables["photos"]:
        if row.get("slug") in by_slug:
            by_slug[row["slug"]]["photos"].append(row)

    done = used_slugs()
    problems = []
    compiled = 0
    ideas = 0
    for slug, item in sorted(by_slug.items()):
        row = item["row"]
        status = (row.get("status") or "").lower()
        if status not in ("ready", "idea"):
            problems.append("%s: status must be idea or ready, got '%s'" % (slug, row.get("status")))
            continue
        if status == "idea":
            ideas += 1
            continue
        if slug in done:
            continue
        bad = check_episode(row, item["facts"], item["photos"])
        if bad:
            problems.extend(bad)
            continue
        seed = {
            "slug": slug,
            "title": row["title"],
            "title_main": row["title_main"],
            "title_sub": row.get("title_sub", ""),
            "angle": row["angle"],
            "stamp": row.get("stamp", ""),
            "format": "E",
            "facts": [
                {
                    "claim": f["claim"],
                    "value": f.get("value", ""),
                    "unit": f.get("unit", ""),
                    "short": f.get("short", ""),
                    "sources": [
                        {"url": f["src1_url"], "publisher": f["src1_publisher"], "quote": f.get("src1_quote", "")},
                        {"url": f["src2_url"], "publisher": f["src2_publisher"], "quote": f.get("src2_quote", "")},
                    ],
                }
                for f in item["facts"]
            ],
            "photos": [
                {"file": p["file"], "page": p["commons_page"], "author": p["author"],
                 "licence": p["licence"], "source": "Wikimedia Commons"}
                for p in item["photos"]
            ],
            "music": MUSIC,
            "used": False,
        }
        os.makedirs(TOPICS, exist_ok=True)
        with open(os.path.join(TOPICS, slug + ".json"), "w", encoding="utf-8") as fh:
            json.dump(seed, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        compiled += 1
        print("compiled content/topics/%s.json" % slug)

    print("compiled %d ready seed(s), %d idea row(s), %d problem(s)" % (compiled, ideas, len(problems)))
    for p in problems:
        print("PROBLEM:", p)
    if problems and strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
