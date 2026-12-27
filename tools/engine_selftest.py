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

# 5. Episode numbers are unique, except the two legacy pairs both sides of which are already posted.
import collections
import json
import os
q = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "content", "queue.json"), encoding="utf-8"))
nums = collections.Counter(os.path.basename(e["dir"]).split("-")[0]
                           for e in q.get("episodes", []) if os.path.basename(e["dir"])[:2].isdigit())
LEGACY = {"01", "09"}          # 01-chenab/01-penicillin and 09-vizhinjam/09-broad-street, all posted
collisions = {k: v for k, v in nums.items() if v > 1 and k not in LEGACY}
check("no two queue rows share an episode number", not collisions, str(collisions))

# 6. The after states what happened, as a sentence.
import arc_language
for label in ("A dam and a canal network carrying that water to those districts",
              "An all-weather road under the pass, through two tunnels",
              "The first measurement of the cosmic microwave background, the afterglow of the Big Bang, "
              "and a Nobel in 1978"):
    check("a label is refused as change_after", bool(arc_language.after_problem(label)), label[:40])
check("a because clause is refused as change_after",
      bool(arc_language.after_problem("Those families now farm on Sagar island, because half of "
                                      "Ghoramara has gone into the water.")))
for sentence in ("Half of Ghoramara went into the water, and at least five villages on Sagar island "
                 "took in the families that farmed it.",
                 "It kept returning science data for about eight years, far beyond the six months it "
                 "was built for."):
    check("a sentence passes as change_after", not arc_language.after_problem(sentence), sentence[:40])

print("\n%d check(s) failed" % len(FAIL) if FAIL else "\nall engine checks passed")
sys.exit(1 if FAIL else 0)
