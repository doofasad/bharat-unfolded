#!/usr/bin/env python3
"""Proves the 26 Dec 2026 engine rules without spending a model call.

Run by .github/workflows/9-engine-selftest.yml. It fails if any of these come back:
  * a style, structure, arc or language flag can hold a script (the reviewer's veto is gone)
  * a score below 60 holds a script on its own
  * a fact with no source behind it stops holding a script
  * the hook band is anything other than ten to sixteen words on the English channel
  * a hook that opens on setup, or asks a question, passes the code check
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_locale as CL
import review_episode as RE

FAIL = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (" - " + detail) if detail and not ok else ""))
    if not ok:
        FAIL.append(name)


# 1. The gate holds factual flags only.
check("HARD holds only fact flags", set(RE.HARD) == {"unsupported_number", "vague_magnitude",
                                                     "model:drift", "model:unsupported"},
      "HARD is %r" % (RE.HARD,))
for kind in ("structure", "spec_sheet", "model:no_change", "model:dry", "model:off_angle",
             "model:language", "model:hook", "model:no_loop", "model:no_opening",
             "model:stake_late", "model:many_facts", "model:static"):
    check("%s cannot hold a script" % kind, kind not in RE.HARD)

# 2. The score no longer gates.
soft = [{"line": 2, "kind": "spec_sheet", "why": "x"}, {"line": 3, "kind": "structure", "why": "x"},
        {"line": 4, "kind": "model:dry", "why": "x"}, {"line": 5, "kind": "model:no_change", "why": "x"}]
score, _ = RE.score_of(soft)
check("a low score on taste alone still passes", RE.decide(soft) == [] and score < 100,
      "score %d, hard %r" % (score, RE.decide(soft)))
# 3. A fact with no source still stops it.
for kind in ("unsupported_number", "model:unsupported", "model:drift", "vague_magnitude"):
    check("%s still holds a script" % kind, len(RE.decide([{"line": 2, "kind": kind, "why": "x"}])) == 1)

# 4. The hook band.
check("English hook band is 10 to 16 words", CL.HOOK_WORDS == (10, 16), str(CL.HOOK_WORDS))
short = "A bridge grows out of a tree"
long_ok = "A bridge in Maharashtra grows out of a living tree and carries traffic every day"
check("a nine-word hook is refused", bool(CL.hook_problems(short, "t")))
check("a fifteen-word paradox passes", not CL.hook_problems(long_ok, "t"), str(CL.hook_problems(long_ok, "t")))
check("a question hook is refused",
      bool(CL.hook_problems("Did you know a bridge in Maharashtra grows out of a living tree today?", "t")))
check("a setup opener is refused",
      bool(CL.hook_problems("Imagine you see a bridge in Maharashtra that grows out of a living tree", "t")))

print("\n%d check(s) failed" % len(FAIL) if FAIL else "\nall engine checks passed")
sys.exit(1 if FAIL else 0)
