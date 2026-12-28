#!/usr/bin/env python3
"""Find a subject's photographs on Wikimedia Commons and write them into the sheet.

The gap this closes: photo_supply.py could judge a photograph set and fetch_photos.py could download
one a meta.json already named, but nothing could find a set for a subject. So every row added after
the hand-built episodes carried placeholder file names with no Commons page and could never compile,
which is why the shelf looked empty.

What it does: searches Commons for the subject's own terms, keeps only files whose licence the build
gate allows, drops anything too small for a vertical frame, and writes the survivors as rows in
content/seeds/photos.csv. It downloads nothing and judges nothing: photo_supply.py still decides
whether the set is good enough, and fetch_photos.py still does the downloading and the banned-figure
check at build time.

Usage:
  python3 tools/photo_fill.py --slug 61-uttarakhand-tunnel-rescue --query "Silkyara tunnel rescue"
  python3 tools/photo_fill.py --slug X --query "..." --want 8 --dry-run
"""
import csv
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from commons_api import ALLOW, MIN_SHORT_SIDE
import banned_media as BM

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "bharat-unfolded-photo-fill/1 (https://github.com/doofasad/bharat-unfolded)"}

POLITICAL = re.compile(r"(minister|chief minister|prime minister|president|governor|\bmla\b|\bmp\b|"
                       r"inaugurat|dedicat|foundation stone|flagging off)", re.I)
PHOTOS = os.path.join(ROOT, "content", "seeds", "photos.csv")
HEAD = ["slug", "file", "commons_page", "author", "licence", "subject", "publisher", "policy_url"]


def search(query, limit=20):
    params = {"action": "query", "generator": "search", "gsrsearch": "filetype:bitmap " + query,
              "gsrnamespace": "6", "gsrlimit": str(limit), "prop": "imageinfo",
              "iiprop": "url|size|extmetadata", "format": "json"}
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    pages = (data.get("query") or {}).get("pages") or []
    return list(pages.values()) if isinstance(pages, dict) else pages


def licence_of(info):
    meta = (info.get("extmetadata") or {})
    short = (meta.get("LicenseShortName") or {}).get("value", "")
    return re.sub(r"<[^>]+>", "", short).strip()


def author_of(info):
    meta = (info.get("extmetadata") or {})
    raw = (meta.get("Artist") or {}).get("value", "")
    return re.sub(r"<[^>]+>", "", raw).strip()[:80] or "Wikimedia Commons contributor"


def keep(page):
    info = (page.get("imageinfo") or [{}])[0]
    if not info.get("url"):
        return None
    if min(int(info.get("width") or 0), int(info.get("height") or 0)) < MIN_SHORT_SIDE:
        return None
    lic = licence_of(info)
    if not ALLOW.search(lic):
        return None
    title = page.get("title", "")
    # The owner's hardest rule: no political figure appears in a video. Checked here, at the point a
    # photograph is chosen, because a set of minister-at-the-inauguration photographs is what a search
    # for an Indian infrastructure subject returns first and none of it may be used.
    desc = ""
    try:
        desc = re.sub(r"<[^>]+>", "", ((info.get("extmetadata") or {}).get("ImageDescription") or {}).get("value", ""))
    except Exception:
        desc = ""
    if BM.banned_text_hit(title, desc):
        return None
    # banned_media names only the figures someone listed; the owner's rule is "no political figure".
    # A photograph whose own title is an office-holder at an inauguration is refused by role, which
    # does not need a list of every politician in the country to stay true.
    if POLITICAL.search(title) or POLITICAL.search(desc):
        return None
    name = title.split(":", 1)[-1].replace(" ", "_")
    return {"file": name,
            # The page URL is built from the file name, not from the title as returned: a title that
            # already arrives without its "File:" prefix produced a URL the compile gate rejected.
            "commons_page": "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(name, safe="()_,!\'"),
            "author": author_of(info), "licence": lic}


def main(argv):
    slug = argv[argv.index("--slug") + 1] if "--slug" in argv else ""
    query = argv[argv.index("--query") + 1] if "--query" in argv else ""
    want = int(argv[argv.index("--want") + 1]) if "--want" in argv else 8
    if not slug or not query:
        print(__doc__)
        return 2
    pages = search(query)
    print("%d file(s) returned for %r" % (len(pages), query))
    picked, seen = [], set()
    for page in pages:
        row = keep(page)
        if not row or row["file"] in seen:
            continue
        seen.add(row["file"])
        picked.append(row)
        if len(picked) >= want:
            break
    print("kept %d after licence and size" % len(picked))
    for row in picked:
        print("  %-55s %s" % (row["file"][:55], row["licence"]))
    if "--dry-run" in argv or not picked:
        return 0 if picked else 1
    rows = list(csv.DictReader(open(PHOTOS, encoding="utf-8"))) if os.path.isfile(PHOTOS) else []
    rows = [r for r in rows if r.get("slug") != slug]
    for row in picked:
        rows.append(dict(row, slug=slug, subject=query, publisher="", policy_url=""))
    with open(PHOTOS, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=HEAD)
        w.writeheader()
        w.writerows(rows)
    print("wrote %d photo row(s) for %s into content/seeds/photos.csv" % (len(picked), slug))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
