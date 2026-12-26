#!/usr/bin/env python3
"""Dump one subject's dated fact pack, and what the arc assembler makes of it.

This exists because the before-state rule was being widened by guessing at keywords. On 26 Dec 2026
Bhopal reached the arc with 16 dated events and 14 carried facts and was refused twice with "nothing
dated before the cause in 1984 describes how the thing stood", and there was no way to see which
sentences the assembler was actually looking at. A rule written against the article's real wording
beats a longer word list.

Read-only: it resolves the page, builds the fact pack and prints it. It writes no seed, spends no
candidate and marks nothing used.

  python3 tools/fuel_diagnose.py "Bhopal disaster"
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuel_engine as E                                                  # noqa: E402
import fuel_facts as FF                                                  # noqa: E402
import fuel_sources as FS                                                # noqa: E402

subject = " ".join(sys.argv[1:]).strip() or "Bhopal disaster"
resolved = FS.resolve_page(subject)
print("resolved: %r -> %r" % (resolved.get("query"), resolved.get("page")))
if not resolved.get("page"):
    sys.exit("no page")
art = FS.article(resolved["page"])
print("article: %s (%d references)" % (art["title"], len(FF.references(art["wikitext"]))))

facts = FF.build(art, max_refs=16)
print("facts: %d" % len(facts))
for f in facts:
    cls = f.get("consequence") or (None, "", 0)
    print(json.dumps({
        "year": f.get("year"),
        "year_derived": bool(f.get("year_derived")),
        "cause": bool(f.get("cause")),
        "consequence": cls[0],
        "toll": f.get("toll") or 0,
        "corroborated": bool(f.get("corroborated", True)),
        "condition_state": E.condition_state(f) if f.get("year") else None,
        "claim": (f.get("claim") or "")[:200],
    }, ensure_ascii=False))

head = art["title"].split("(")[0].strip()
print()
print("dated facts in order:")
for f in sorted([f for f in facts if f.get("year")], key=lambda f: f["year"]):
    print("  %s %s | %s" % (f["year"], "C" if f.get("cause") else " ", (f.get("claim") or "")[:150]))

print()
try:
    a = E.arc(facts, subject=head)
    print("ARC: cause %s [%s]" % (a["cause"]["claim"][:120], a["cause"]["year"]))
    print("     before %s [%s]" % (a["before"]["claim"][:120], a["before"]["year"]))
    print("     consequence %s [%s]" % (a["consequence"]["claim"][:120], a["consequence"]["year"]))
except E.Discard as d:
    print("DISCARD: %s" % d)
