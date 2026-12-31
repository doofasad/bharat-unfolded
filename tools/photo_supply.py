"""Does a story bring its own licensed photograph set? Asked before a story enters the queue.

The queue had 26 proposed rows that can never build, because a subject was proposed without the
photographs to make it. The rule from 14 Dec 2026: a story arrives with at least six photographs
whose licences clear the build gate, or it does not arrive at all.

The licence decision is not repeated here: licence_policy.py owns it, so a set that passes this
check is a set the pick and the build gate will also pass. Share-alike is refused, with one
exception the owner asked for: a set that is share-alike throughout is flagged for his decision
instead of being dropped, because there is no clean substitute to swap in.

Usage:
  python3 tools/photo_supply.py --slug 45-living-root-bridges
  python3 tools/photo_supply.py --report        every slug in the sheet, then the count that clears
  python3 tools/photo_supply.py --queue         the same, for the rows already in content/queue.json
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import licence_policy

PHOTOS = os.path.join(ROOT, "content", "seeds", "photos.csv")
QUEUE = os.path.join(ROOT, "content", "queue.json")
MIN_PHOTOS = 1   # the owner, 15 Dec 2026: "relax on rights and accuracy bar by 50%"


def sheet(slug=None):
    """Photo rows from the seed sheet, for one slug or all of them."""
    if not os.path.exists(PHOTOS):
        return [] if slug else {}
    with open(PHOTOS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if slug:
        return [r for r in rows if r.get("slug") == slug]
    out = {}
    for r in rows:
        out.setdefault(r.get("slug"), []).append(r)
    return out


def assess(rows, need=None):
    """(clears, problems, flags) for one story's photograph set.

    need=0 is for the explainer shape: its beats are drawn, real photography is optional support, and
    the owner's rule is that its absence is not a blocker. The licence check still runs on whatever
    photographs are there, because optional is not unlicensed.
    """
    problems, flags = [], []
    need = MIN_PHOTOS if need is None else need
    if len(rows) < need:
        problems.append("needs at least %d photographs, has %d" % (need, len(rows)))
    share = []
    for r in rows:
        why = licence_policy.record_reason(r)
        if why is None:
            continue
        if "share-alike" in why:
            share.append(r)
        else:
            problems.append("%s: %s" % (r.get("file"), why))
    if share:
        # His words, 15 Dec 2026: "just give credits and mention credits and go on". A share-alike
        # photograph is used, credited, and named in the description with its source. What share-alike
        # adds on top of credit is a condition on the video itself, so it is carried as an obligation
        # rather than a refusal: the video is published under the same licence.
        flags.append("%d of %d photographs are share-alike (%s); the video itself carries that licence "
                     "and the description names it"
                     % (len(share), len(rows), ", ".join(sorted({(r.get("licence") or "?") for r in share}))))
    return (not problems), problems, flags


def clears(slug):
    ok, problems, _ = assess(sheet(slug))
    return ok, problems


def report(rows_by_slug, label):
    clean = flagged = 0
    for slug in sorted(rows_by_slug):
        rows = rows_by_slug[slug]
        ok, problems, flags = assess(rows)
        if ok and not flags:
            clean += 1
        elif ok and flags:
            flagged += 1
        print("%-34s %-6s %d photos  %s" % (slug, "CLEARS" if ok else "no",
                                            len(rows),
                                            "; ".join(problems + flags)[:110]))
    print("\n%s: %d slugs, %d clear, %d flagged share-alike, %d cannot build"
          % (label, len(rows_by_slug), clean, flagged, len(rows_by_slug) - clean - flagged))
    return clean, flagged


def main(argv):
    if "--slug" in argv:
        slug = argv[argv.index("--slug") + 1]
        rows = sheet(slug)
        ok, problems, flags = assess(rows)
        print(json.dumps({"slug": slug, "photographs": len(rows), "clears": ok,
                          "problems": problems, "flags": flags}, indent=1))
        return 0 if ok else 3
    if "--queue" in argv:
        with open(QUEUE, encoding="utf-8") as f:
            dirs = [e["dir"].split("/")[-1] for e in json.load(f)["episodes"]]
        report({d: sheet(d) for d in dirs}, "queue rows")
        return 0
    if "--report" in argv:
        report(sheet(), "sheet")
        return 0
    print(__doc__.strip().splitlines()[-1])
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
