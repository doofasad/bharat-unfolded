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


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else "list"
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
