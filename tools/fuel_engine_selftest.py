"""The engine changes this pipeline made must survive a fold-back from the producer.

The fuel engine is written elsewhere and arrives as a tarball. Twice on 24 Dec 2026 a tarball cut from
a copy that predated the pipeline's change reverted it silently - the used-list went back to recording
only that a slug was spent, not why, which is exactly the state the owner asked to end. A comment does
not stop that. This does: it fails, and the fuel-daily workflow runs it before the engine.

  python3 tools/fuel_engine_selftest.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuel_engine as E

fails = []


def check(name, ok, detail=""):
    print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


# 1. mark_used takes a reason and records it
tmp = tempfile.mkdtemp(prefix="fuel-selftest-")
saved = E.CANDIDATES_USED
E.CANDIDATES_USED = os.path.join(tmp, "candidates-used.json")
try:
    E.mark_used(tmp, ["a-slug"], {"a-slug": "rejected: no sourced cause"})
    E.mark_used(tmp, ["b-slug"], {"b-slug": "written: a seed"})
    got = json.load(open(E.CANDIDATES_USED, encoding="utf-8"))
    check("mark_used records a slug", got.get("slugs") == ["a-slug", "b-slug"], str(got.get("slugs")))
    why = got.get("why") or {}
    check("mark_used records why a slug was spent",
          (why.get("a-slug") or {}).get("reason") == "rejected: no sourced cause", str(why.get("a-slug")))
    check("mark_used records a written seed differently",
          (why.get("b-slug") or {}).get("reason") == "written: a seed", str(why.get("b-slug")))
    check("mark_used dates the reason", bool((why.get("a-slug") or {}).get("at")))
    # calling it again must not duplicate a slug
    E.mark_used(tmp, ["a-slug"], {"a-slug": "rejected: no sourced cause"})
    again = json.load(open(E.CANDIDATES_USED, encoding="utf-8"))
    check("mark_used is idempotent", again.get("slugs") == ["a-slug", "b-slug"], str(again.get("slugs")))
finally:
    E.CANDIDATES_USED = saved

# 2. the arc rules the owner set must be in the engine at all
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuel_engine.py"), encoding="utf-8").read()
check("the engine has a warning-ignored shape", "warning" in src.lower())

print("FUEL ENGINE SELFTEST: %s" % ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
