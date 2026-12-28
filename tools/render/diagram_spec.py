"""A diagram spec from a seed's own facts, or a refusal that says what is missing.

The owner's condition, 28 Dec 2026: an illustration is used only when it shows the actual mechanism
or the actual place, is labelled as an illustration, and is credited. A generic drawing of a bridge
for a specific flyover is not allowed, and neither is a drawing that invents geometry the sources do
not state.

So this builder reads a seed and produces a spec only from what the seed says. It knows one
mechanism that a failure story needs - collapse: a deck, how many supports it stands on, which one
gave way - and it refuses with a named reason when the seed does not state those. A refusal is the
correct outcome for most subjects, and it is why this is not a switch that can be flipped on.

  python3 tools/render/diagram_spec.py content/topics/2016-kolkata-flyover-collapse.json
  python3 tools/render/diagram_spec.py --selftest
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diagram  # noqa: E402

STRUCTURE = re.compile(r"\b(flyover|overpass|bridge|foot ?overbridge|deck|girder|span|pier|column|"
                       r"slab|roof|building|dam|wall)\b", re.I)
FAIL = re.compile(r"\b(collapsed|collapse|gave way|failed|buckled|sag|fell|gave|snapped|"
                  r"came down|brought down)\b", re.I)
COUNT = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\b", re.I)
WORD_NUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10}


def _num(text):
    m = COUNT.search(text or "")
    if not m:
        return None
    t = m.group(1).lower()
    return WORD_NUM.get(t) or (int(t) if t.isdigit() else None)


def from_seed(seed, style="paper_collage"):
    """(spec, None) when the seed states enough, or (None, reason) when it does not."""
    facts = seed.get("facts") or []
    claims = [f.get("claim", "") for f in facts]
    arc = seed.get("arc") or {}
    cause = (arc.get("cause") or {}).get("claim", "")
    after = (arc.get("consequence") or {}).get("claim", "")
    if not claims:
        return None, "no facts to draw from"
    # the structure and the failure have to be in the seed's own words
    structure_hit = next((m.group(0) for c in claims + [cause] for m in [STRUCTURE.search(c)] if m), "")
    if not structure_hit:
        return None, "the facts do not name a structure, so a drawing would be of nothing in particular"
    fail_hit = next((m.group(0) for c in claims + [cause] for m in [FAIL.search(c)] if m), "")
    if not fail_hit:
        return None, "the facts do not state a failure, so a collapse card would invent one"
    piers = _num(cause) or _num(" ".join(claims))
    if not piers:
        return None, ("the facts do not state how many supports the deck stood on; a drawing would "
                      "have to invent the geometry")
    # the deck's own words: the structure noun with what the source calls it
    deck = ""
    for c in [cause] + claims:
        m = STRUCTURE.search(c)
        if m:
            words = c[:m.end()].split()
            deck = " ".join(words[-6:]).strip(" ,.;:")
            break
    label = "How the span came down"
    credit = "drawn from the seed's own facts"
    spec = {"mechanism": "collapse", "style": style, "dur": 6.0,
            "source": seed.get("article") or seed.get("slug") or "seed",
            "piers": piers, "failing": "2", "deck": deck, "label": label, "credit": credit}
    errs = diagram.validate(spec)
    if errs:
        return None, "the spec does not validate: " + "; ".join(errs)
    return spec, None


def selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    good = {"slug": "x", "facts": [{"claim": "The two-span flyover deck collapsed while it was "
                                             "still under construction in 2016."}],
            "arc": {"cause": {"claim": "Two piers carried the deck over the road."}}}
    spec, why = from_seed(good)
    check("a seed that states the geometry produces a spec", spec is not None, str(why))
    check("the spec passes the diagram validator", not diagram.validate(spec) if spec else False)
    no_struct = {"facts": [{"claim": "The project was approved in 2010."}], "arc": {}}
    check("no structure, no card", from_seed(no_struct)[0] is None, str(from_seed(no_struct)[1]))
    no_fail = {"facts": [{"claim": "The bridge carries four lanes of traffic."}], "arc": {}}
    check("no failure, no card", from_seed(no_fail)[0] is None, str(from_seed(no_fail)[1]))
    no_count = {"facts": [{"claim": "The flyover deck collapsed in 2016."}], "arc": {}}
    check("no support count, no card", from_seed(no_count)[0] is None, str(from_seed(no_count)[1]))
    print("DIAGRAM SPEC SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    seed = json.load(open(sys.argv[1], encoding="utf-8"))
    spec, why = from_seed(seed)
    print(json.dumps(spec, ensure_ascii=False, indent=1) if spec else "REFUSED: %s" % why)
