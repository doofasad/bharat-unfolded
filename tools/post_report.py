#!/usr/bin/env python3
"""One line saying what just posted, in what language, and on whose release.

On 23 December 2026 the pipeline posted a Hindi episode on a channel that has been English since
20 December, and the run's report could not say why that was allowed. It was allowed: the owner had
released every video already produced ("Don't hold on the videos which are already produced",
22 December), and that release is recorded in content/post-hold.json. The report simply never said
so, so the next reader had to go and dig it out, or worse, assume a rule had been broken.

  Posted 37-brihadeeswara-temple · script Hindi · release: owner, 2026-12-22, "Don't hold on the
  videos which are already produced"

Usage: python3 tools/post_report.py episodes/37-brihadeeswara-temple
Exit: 0 always; this line must never be able to fail a post that already happened.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLD = os.path.join(ROOT, "content", "post-hold.json")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
QUOTED = re.compile(r'"([^"]{12,})"')
RELAYED = re.compile(r"relayed[^\"]*\"([^\"]{12,})\"")


def language(episode_dir):
    path = os.path.join(episode_dir, "script.json")
    try:
        with open(path, encoding="utf-8") as f:
            script = json.load(f)
    except (OSError, ValueError):
        return "unknown (no readable script)"
    lines = [str(x) for x in (script if isinstance(script, list) else script.values())]
    return "Hindi" if any(DEVANAGARI.search(l) for l in lines) else "English"


def release(episode_dir):
    """On whose say-so this episode could post, read from the hold file itself."""
    slug = os.path.basename(str(episode_dir).rstrip("/"))
    try:
        with open(HOLD, encoding="utf-8") as f:
            hold = json.load(f)
    except (OSError, ValueError):
        return "no hold file, so no recorded hold"
    if slug in (hold.get("episodes") or {}):
        return "STILL HELD: %s" % (hold["episodes"][slug] or "")[:120]
    for date, text in (hold.get("released") or {}).items():
        if slug not in str(text):
            continue
        # The release is the words relayed to the pipeline, not the old hold reason quoted before it.
        relayed = RELAYED.search(str(text))
        quoted = relayed or (QUOTED.findall(str(text)) or [None])[-1]
        words = ' "%s"' % (quoted.group(1) if hasattr(quoted, "group") else quoted) if quoted else ""
        return "owner, %s,%s" % (date, words)
    return "no hold was ever recorded for it"


def main():
    episode = sys.argv[1] if len(sys.argv) > 1 else ""
    if not episode:
        print("post report: no episode given")
        return 0
    slug = os.path.basename(str(episode).rstrip("/"))
    print("Posted %s \u00b7 script %s \u00b7 release: %s" % (slug, language(episode), release(episode)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
