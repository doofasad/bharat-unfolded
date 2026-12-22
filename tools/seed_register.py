#!/usr/bin/env python3
"""The book register, as a pipeline input instead of a File nobody can read.

docs/seed-register-export.csv is the research register: 78 entries, 22 columns, each one documented
with up to four sources. docs/seed-myths-export.csv is the do-not-use list: 17 claims that are
refused with the reason. Both are committed, so the register is readable by every run and by anyone
who opens the repo.

This does not compile a seed. A register entry is research, not a seed sheet: it carries no
photographs, no licences and no quotes. tools/seed_from_sheet.py compiles content/seeds/*.csv into a
topic, and that is still the only way a story becomes draftable.

  python3 tools/seed_register.py list [--field medicine] [--limit 10]
  python3 tools/seed_register.py show 1
  python3 tools/seed_register.py myths
"""
import csv
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTER = os.path.join(ROOT, "docs", "seed-register-export.csv")
POSTED = os.path.join(ROOT, "docs", "seed-register-posted.csv")
MYTHS = os.path.join(ROOT, "docs", "seed-myths-export.csv")


def rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def posted():
    """Register entries already used. An entry that has posted cannot be proposed again, so the
    register carries the slug and the video it became rather than a note somewhere else."""
    return {r.get("n"): r for r in rows(POSTED)}


# The stranger test (owner, 22 Dec 2026): a subject has to matter to someone outside its own state, or
# it waits. A local commute story is not a national story because it is new. This is a soft filter: it
# never drops an entry, it writes the reason beside it so the person choosing sees the question.
LOCAL_ONLY = re.compile(r"\b(metro|local|city bus|commuter|suburban|inner.?city)\b", re.I)
BROADER = re.compile(r"\b(nation|national|country|world|every|millions|state|states|border|export|"
                     r"medicine|patients|children|farmers|soldiers|industry|economy|scientists)\b", re.I)


def stranger(entry):
    """(passes, reason) for the stranger test. A reason is always written, pass or fail."""
    lands = (entry.get("lands") or "").strip()
    outcome = (entry.get("outcome") or "") + " " + (entry.get("chain") or "")
    title = (entry.get("title") or "")
    if BROADER.search(outcome) or BROADER.search(title):
        return True, "the outcome reaches past its own city: %s" % (outcome.strip()[:70] or title[:70])
    if LOCAL_ONLY.search(title) and lands.lower() in ("a system", ""):
        return False, ("reads as a local story: it lands on %s and nothing in the outcome reaches a "
                       "stranger" % (lands or "no one named"))
    return True, "lands on %s" % (lands or "nothing named, which is worth a second look")


def check():
    bad = 0
    for r in rows(REGISTER):
        ok, why = stranger(r)
        if not ok:
            bad += 1
            print("%2s. WAIT  %-52s %s" % (r.get("n"), (r.get("title") or "")[:52], why))
    print("\n%d of %d entries wait on the stranger test" % (bad, len(rows(REGISTER))), file=sys.stderr)
    return 0


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else "list"
    if cmd == "check":
        return check()
    if cmd == "myths":
        for m in rows(MYTHS):
            print("%2s. %s\n    never use: %s" % (m.get("n"), m.get("reason_one_line"), m.get("claim_never_to_use")))
        return 0
    if cmd == "show":
        n = args[1]
        for r in rows(REGISTER):
            if r.get("n") == n:
                for k, v in r.items():
                    if v:
                        print("%-22s %s" % (k.upper() + ":", v))
                return 0
        print("no entry %s" % n, file=sys.stderr)
        return 1
    field = ""
    limit = 10
    if "--field" in args:
        field = args[args.index("--field") + 1].lower()
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    shown = 0
    used = posted()
    for r in rows(REGISTER):
        if field and r.get("field", "").lower() != field:
            continue
        if r.get("n") in used:
            continue
        print("%2s. %-58s %-10s %-10s %s" % (r.get("n"), r.get("title"), r.get("field"),
                                             r.get("lands"), r.get("words_approx_seconds")))
        shown += 1
        if shown >= limit:
            break
    print("\n%d of %d entries" % (shown, len(rows(REGISTER))), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
