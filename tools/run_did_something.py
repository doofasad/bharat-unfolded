#!/usr/bin/env python3
"""Did the run actually do anything? A green tick is not an answer.

The owner's point, 2 Jan 2027: a green run that did nothing is worse than a red one, because it
costs a day before anyone notices. That morning five separate leftovers each produced a green run
that had neither written a script nor recorded why not - the dashboard contract, a block that lifted
itself, a precheck with no change in the seed, two gate names the ledger did not know, and the arc
rule outliving the mechanism rule. Every one of them looked like success from the outside.

So the end of the chain asserts one of three things for the episode it picked:
  * a script exists in episodes/<slug>/script.json, or
  * a refusal was recorded today for that slug, or
  * the row is blocked in the queue with a reason.
When none of the three holds the run did nothing, and this exits non-zero so it cannot pass as work.

A run that picked no episode at all is a different case: there was nothing to draft, the pick step
says so in the summary, and this stays quiet.

Usage: python3 tools/run_did_something.py <slug> [--today YYYY-MM-DD]
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(path, default):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def verdict(slug, today):
    if not slug:
        return True, "no episode was picked, so there was nothing to do"
    # The owner's addition, 2 Jan 2027: a file the run is expected to write and does not write is a
    # failure, not a skipped step. The refusal ledger and the status file are both written by steps
    # that died silently three times that morning, and each death looked like a clean run.
    for path in ("content/refusals.json", "dashboard/public/status.json"):
        if not os.path.isfile(os.path.join(ROOT, path)):
            return False, "%s is missing; the run was expected to write it" % path
    script = os.path.isfile(os.path.join(ROOT, "episodes", slug, "script.json"))
    history = (_load("content/refusals.json", {}) or {}).get(slug, {}).get("history") or []
    refused = any(str(h.get("at") or "").startswith(today) for h in history if isinstance(h, dict))
    parked, reason = False, ""
    for row in (_load("content/queue.json", {}) or {}).get("episodes") or []:
        if str(row.get("dir") or "").endswith("/" + slug):
            parked = row.get("status") == "blocked" and bool(str(row.get("reason") or "").strip())
            reason = str(row.get("reason") or "")
            break
    if script or refused or parked:
        return True, ("script=%s refusal today=%s blocked with a reason=%s%s"
                      % (script, refused, parked, (" (%s)" % reason[:80]) if parked else ""))
    return False, ("no script, no refusal recorded today, and not blocked with a reason - "
                   "the run went green and did nothing")


def main(argv):
    slug = ""
    today = datetime.date.today().isoformat()
    for i, a in enumerate(argv):
        if a == "--today" and i + 1 < len(argv):
            today = argv[i + 1]
        elif not a.startswith("--"):
            slug = os.path.basename(a.strip().rstrip("/"))
    ok, why = verdict(slug, today)
    print(("RUN DID SOMETHING: " if ok else "RUN DID NOTHING: ") + why,
          file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
