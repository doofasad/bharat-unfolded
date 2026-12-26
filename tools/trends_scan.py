#!/usr/bin/env python3
"""Weekly trend scan: Google Trends India, free, no key, no model call.

Writes content/trends.json, which tools/trends.py reads to reorder the draft queue. The scan does not
touch the queue itself, does not draft, and cannot make a subject eligible: a spiking subject that
fails a gate still fails it. What it buys is timing - our own subject, in the news this week, moves
above a subject nobody is searching for.

Source: https://trends.google.com/trending/rss?geo=IN . It is Google's own public feed, it needs no
key, and it returns roughly twenty terms a day with an approximate traffic figure.
"""
import datetime
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trends

ROOT = trends.ROOT
FEED = "https://trends.google.com/trending/rss?geo=IN"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
ITEM = re.compile(r"<item>(.*?)</item>", re.S)
TITLE = re.compile(r"<title>(.*?)</title>", re.S)
TRAFFIC = re.compile(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", re.S)


def fetch(url=FEED, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "bharat-unfolded-trends/1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def terms(xml):
    out = []
    for item in ITEM.findall(xml):
        t = TITLE.search(item)
        if not t:
            continue
        term = re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1)).strip()
        tr = TRAFFIC.search(item)
        traffic = 0
        if tr:
            digits = re.sub(r"[^0-9]", "", tr.group(1))
            traffic = int(digits) if digits else 0
        if term:
            out.append({"term": term, "traffic": traffic})
    return out


def shelf():
    with open(os.path.join(ROOT, "content", "queue.json"), encoding="utf-8") as fh:
        return [e for e in (json.load(fh).get("episodes") or [])
                if e.get("status") in ("proposed", "blocked")]


def scan(xml=None, write=True):
    xml = fetch() if xml is None else xml
    rows = shelf()
    kept, denied, matched = [], [], []
    for t in terms(xml):
        why = trends.denied(t["term"])
        if why:
            denied.append({"term": t["term"], "why": why, "traffic": t["traffic"]})
            continue
        kept.append(t)
        tw = trends._words(t["term"])
        for e in rows:
            if not tw:
                continue
            ew = trends._slug_words(e)
            if tw <= ew or len(tw & ew) >= max(1, len(tw) - 1):
                matched.append({"term": t["term"], "traffic": t["traffic"], "episode": e["dir"],
                                "status": e.get("status")})
    data = {
        "scanned_at": datetime.datetime.now(IST).isoformat(timespec="seconds"),
        "source": FEED,
        "terms": kept,
        "denied": denied,
        "matched": matched,
        "saturated": [],
        "note": ("Timing only. A match reorders the proposed rows; it cannot make a subject eligible. "
                 "'saturated' stays empty until there is a free source that counts how many channels "
                 "covered a subject, and nothing here guesses it."),
    }
    if write:
        path = os.path.join(ROOT, "content", "trends.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        rotate(write=True)
    return data


def rotate(write=False):
    """Move the opening pattern on, so the next script tries a shape the last one did not."""
    path = os.path.join(ROOT, "content", "hook_patterns.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    n = len(data.get("patterns") or [])
    if not n:
        return None
    data["current"] = (int(data.get("current") or 0) + 1) % n
    data["updated_at"] = datetime.datetime.now(IST).date().isoformat()
    if write:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
    return data["current"]


def main(argv):
    if "--rotate-only" in argv:
        print("current pattern index: %s" % rotate(write=True))
        return 0
    data = scan()
    print("terms kept: %d, denied: %d, matched to the shelf: %d"
          % (len(data["terms"]), len(data["denied"]), len(data["matched"])))
    for m in data["matched"]:
        print("  %s -> %s (%s)" % (m["term"], m["episode"], m["status"]))
    for d in data["denied"][:8]:
        print("  denied: %s (%s)" % (d["term"], d["why"]))
    print("hook pattern now: %s" % (trends.pattern()[:70]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
