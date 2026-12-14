#!/usr/bin/env python3
"""How much clearing, unbuilt supply the four-pillar slate still holds.

His rule, 14 Dec 2026: the slate is the source of stories, not a proposer that invents them. Seeds
are built from the slate in supply order, and when the clearing list falls below five unbuilt
subjects the pipeline says so, because at one seed a day that is the point where intake has to be
refilled rather than discovered empty at the pick.

A subject counts as built once its slug is in content/queue.json at all: proposed, built or blocked
are all "taken". Only rows whose photograph count clears six and which no episode row claims are
counted as supply still on the shelf.

Usage:
  python3 tools/slate_health.py            print the count and the next subjects to build
  python3 tools/slate_health.py --quiet    exit 1 when the shelf is below five, printing one line
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLATE = os.path.join(ROOT, "docs", "slate.csv")
QUEUE = os.path.join(ROOT, "content", "queue.json")
FLOOR = 5


def rows():
    try:
        with open(SLATE, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def taken():
    try:
        with open(QUEUE, encoding="utf-8") as f:
            q = json.load(f)
    except (OSError, ValueError):
        return set()
    names = {str(e.get("dir", "")).split("/")[-1] for e in q.get("episodes", [])}
    # A slate row also counts as taken when the sheet records which episode it became.
    return names


def main(argv):
    have = taken()
    slate = rows()
    clearing = [r for r in slate if r.get("gate") == "clears"]
    def on_the_shelf(r):
        return r["slug"] not in have and not (r.get("episode") or "").strip()
    free = [r for r in clearing if on_the_shelf(r)]
    free.sort(key=lambda r: -int(r.get("photos") or 0))
    if "--quiet" in argv:
        if len(free) < FLOOR:
            print("slate supply is down to %d unbuilt clearing subject%s; refill the slate"
                  % (len(free), "" if len(free) == 1 else "s"))
            return 1
        return 0
    print("slate: %d subjects, %d clear the gate, %d of those are not yet in the queue"
          % (len(slate), len(clearing), len(free)))
    for r in free[:10]:
        print("  %-34s %-18s %-3s photos" % (r["slug"], r["pillar"], r["photos"]))
    if len(free) < FLOOR:
        print("\nBelow the floor of %d: tell the owner the shelf needs refilling." % FLOOR)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
