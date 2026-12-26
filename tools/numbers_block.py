#!/usr/bin/env python3
"""The day-to-day numbers, as plain lines, for the Telegram message the pipeline already sends.

Owner's ask, 26 Dec 2026: the changing numbers go to Telegram, "not to Vercel". So there is no page,
no dashboard and no markdown: this returns plain text lines that ride along with the line the pipeline
already sends, and Telegram shows them as written.

What it reports, and why each one is the one that matters:
  posted so far        the count the owner actually cares about
  ready to make        topic files that pass the gate - the only number that means "we can shoot"
  runway               ready divided by one a day, which is the number that says how soon it stops
  blocked, split       a blocked row WITH a topic file is a built episode one fault away from ready;
                       a blocked row without one is a subject, not an episode. Two very different
                       kinds of debt, so they are never added together
  credits              Sarvam is prepaid and finite; Gemini is a free tier with no balance to read

Usage:
  python3 tools/numbers_block.py            # the block, one line each
  python3 tools/numbers_block.py --json     # the same numbers as data
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
QUEUE = os.path.join(ROOT, "content", "queue.json")
TOPICS = os.path.join(ROOT, "content", "topics")
DASHBOARD_URL = "https://doofasad.github.io/bharat-unfolded/"
READINESS = os.path.join(ROOT, "content", "readiness.json")


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def numbers():
    q = _load(QUEUE, {}) or {}
    eps = q.get("episodes") or []
    have = {f[:-5] for f in os.listdir(TOPICS) if f.endswith(".json")} if os.path.isdir(TOPICS) else set()
    try:
        import refusals
        parked = lambda slug: refusals.is_parked(slug)
    except Exception:
        parked = lambda slug: False

    posted = sum(1 for e in eps if e.get("status") == "posted")
    ready = [e for e in eps if e.get("status") == "proposed"
             and os.path.basename(e["dir"]) in have
             and not parked(os.path.basename(e["dir"]))
             and not e.get("shelved")]
    blocked = [e for e in eps if e.get("status") == "blocked"]
    blocked_with = sum(1 for e in blocked if os.path.basename(e["dir"]) in have)

    credits = ""
    try:
        import credits_line as cl
        m = cl.money()
        days = cl.runway(m)[0] or 0
        credits = "%.2f credits left, about %d episodes" % (float(m.get("left") or 0), int(days or 0))
    except Exception as exc:
        credits = "not readable here (%s)" % type(exc).__name__

    return {"posted": posted, "ready": len(ready), "runway_days": len(ready),
            "blocked_with_topic": blocked_with, "blocked_without_topic": len(blocked) - blocked_with,
            "blocked_total": len(blocked), "sarvam": credits,
            "gemini": "free tier, no balance to read"}


def write(data=None):
    """Write the same numbers to content/readiness.json, which the dashboard reads.

    The page must not do this arithmetic itself: it counts proposed rows, and a proposed row without
    a topic file cannot be drafted, so the page's own count said eight days when the truth was zero.
    One file, written by the pipeline, read by the page, so the two cannot disagree.
    """
    d = numbers() if data is None else data
    d = dict(d, updated_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    with open(READINESS, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return d


def block(data=None):
    d = numbers() if data is None else data
    return [
        "Posted so far: %d" % d["posted"],
        "Ready to make: %d (topic file that passes the gate)" % d["ready"],
        "Runway: %d day%s at one a day" % (d["runway_days"], "" if d["runway_days"] == 1 else "s"),
        "Blocked: %d with a topic file, %d without" % (d["blocked_with_topic"],
                                                       d["blocked_without_topic"]),
        "Sarvam: %s" % d["sarvam"],
        "Gemini: %s" % d["gemini"],
        # The page, on its own line and unwrapped: Telegram shows a bare URL as plain text, and he asked
        # for it in the message so he can open the dashboard straight from Telegram (26 Dec 2026).
        DASHBOARD_URL,
    ]


def main(argv):
    if "--write" in argv:
        print(json.dumps(write(), indent=1))
        return 0
    if "--json" in argv:
        print(json.dumps(numbers(), indent=1))
        return 0
    for line in block():
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
