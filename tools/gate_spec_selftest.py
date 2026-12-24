#!/usr/bin/env python3
"""The spec, the document and the gate code agree, and the rule does what it says.

Run by the draft workflow before the writer is paid, and by hand when the spec changes. Exit 1 on any
mismatch. Every case here is a worked example from the owner's 24 December 2026 approval.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_spec

FAILS = []


def check(name, ok, detail=""):
    if not ok:
        FAILS.append("%s%s" % (name, (": " + detail) if detail else ""))
    print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))


def main():
    spec = gate_spec.load()
    version = spec.get("version", "")
    check("spec has a version", bool(re.match(r"^\d{4}-\d{2}-\d{2}\.\d+$", version)), version)

    doc = open(gate_spec.DOC_PATH, encoding="utf-8").read()
    check("the document carries the same version", version in doc, version)

    for name in ("corroboration", "change", "year_extraction", "schema", "staleness"):
        check("spec has the %s section" % name, name in spec)

    # the gate code reads the spec, it does not carry its own copy of the rule
    vs = open(os.path.join(gate_spec.ROOT, "tools", "verify_sources.py"), encoding="utf-8").read()
    de = open(os.path.join(gate_spec.ROOT, "tools", "draft_episode.py"), encoding="utf-8").read()
    check("verify_sources imports gate_spec", "import gate_spec" in vs)
    check("verify_sources asks the spec for independence", "gate_spec.independent" in vs)
    check("verify_sources has no two-year test of its own", "len(years) >= 2" not in vs)
    check("draft_episode reads the arc from the spec", "gate_spec.arc_problem" in de)
    check("draft_episode no longer counts years in a claim", "len(years) >= 2" not in de)

    # the year rule: a count is not a year
    check("a count is not a year", gate_spec.year_of("119 residents brought a class-action lawsuit")[0] is None)
    check("'in 1854' is a year", gate_spec.year_of("the handle came off in 1854")[0] == 1854)
    check("a month and a year is a year", gate_spec.year_of("on 8 September 1854 the handle came off")[0] == 1854)
    check("a stated event_year wins", gate_spec.year_of("no year here", 1878)[0] == 1878)

    # independence
    a = {"url": "https://en.wikipedia.org/wiki/X", "publisher": "Wikipedia"}
    b = {"url": "https://en.wikipedia.org/wiki/Y", "publisher": "Wikipedia"}
    check("one domain is not two publishers", gate_spec.independent(a, b)[0] is False)
    w1 = {"url": "https://www.reuters.com/a", "publisher": "Reuters"}
    w2 = {"url": "https://www.afp.com/b", "publisher": "AFP"}
    check("two wires are not independent", gate_spec.independent(w1, w2)[0] is False)
    c = {"url": "https://www.cdc.gov/x", "publisher": "CDC"}
    check("a government record and a paper are independent", gate_spec.independent(c, a)[0] is True)

    # tiers
    check("a .gov host is a primary class", gate_spec.tier_of(c)[0] == "primary")
    check("a wiki is not", gate_spec.tier_of(a)[0] == "secondary")
    liar = {"url": "https://example-blog.test/x", "publisher": "Blog", "tier": "primary"}
    check("a stated primary outside the classes is refused", gate_spec.tier_of(liar)[0] == "secondary")

    # the arc: eight days is a change
    eight = {"slug": "x", "title_main": "Broad Street",
             "facts": [{"claim": "the outbreak began in August 1854"},
                       {"claim": "the handle was removed on 8 September 1854 and cases fell"}]}
    problem, arc = gate_spec.arc_problem(eight)
    check("an eight-day arc passes", bool(arc), problem)
    stated_back = {"slug": "y", "title_main": "Somewhere",
                   "arc": {"before": {"claim": "the line opened in 1998", "event_year": 1998},
                           "after": {"claim": "the line was closed in 1920", "event_year": 1920}}}
    problem, arc = gate_spec.arc_problem(stated_back)
    check("a stated arc with the after before the before fails", arc is None, problem)
    stated_ok = {"slug": "y2", "title_main": "Somewhere",
                 "arc": {"before": {"claim": "the line was surveyed in 1920", "event_year": 1920},
                         "after": {"claim": "the line opened in 1998", "event_year": 1998}}}
    problem, arc = gate_spec.arc_problem(stated_ok)
    check("a stated arc in the right order passes", bool(arc), problem)
    flat = {"slug": "z", "title_main": "Somewhere",
            "facts": [{"claim": "it opened in 1990"}, {"claim": "it opened in 2001"}]}
    problem, arc = gate_spec.arc_problem(flat)
    check("a later date with no state change fails", arc is None, problem)
    undated = {"slug": "w", "title_main": "Somewhere", "facts": [{"claim": "it opened"}]}
    problem, arc = gate_spec.arc_problem(undated)
    check("one dated fact is not an arc", arc is None, problem)

    # staleness
    check("a seed on another spec is stale", bool(gate_spec.stale({"gate_spec_version": "1999-01-01.1"})))
    check("a seed with no version is not stale", gate_spec.stale({}) == "")
    check("a seed on this spec is current", gate_spec.stale({"gate_spec_version": version}) == "")

    print()
    if FAILS:
        print("GATE SPEC SELFTEST: FAIL (%d)" % len(FAILS))
        return 1
    print("GATE SPEC SELFTEST: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
