#!/usr/bin/env python3
"""Check one seed that arrived from the supply engine, and say which clause refused it.

Used by .github/workflows/0g-seed-pr.yml on every seed a producer opens as a pull request. No network:
seed_preflight does the fetching, this decides what the seed itself says.

  python3 tools/fuel_seed_check.py content/seeds/fuel/<slug>.json
  python3 tools/fuel_seed_check.py content/topics/<slug>.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_spec

# A seed written from this date on must end on a sourced countermeasure. Seeds added before it are
# grandfathered with a note: they were written under the older rule and refusing them would empty the
# tank. Main's ruling, 2 Jan 2027.
ENDING_FROM = "2027-01-02"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    try:
        seed = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print("REFUSED: %s is not readable JSON: %s" % (path, exc))
        return 1
    stale = gate_spec.stale(seed)
    if stale:
        print("STALE: %s" % stale)
        print("The producer rebuilds it against the current spec; nothing enters the queue.")
        return 1
    problem, arc = gate_spec.arc_problem(seed)
    if not arc:
        # Owner, 31 Dec 2026: a mechanism with no history is a valid explainer. The arc rule keeps its
        # place for a history; a seed that states ordered steps and sources every fact clears on shape.
        mproblem, mech = gate_spec.steps_problem(seed)
        if not mech:
            print("REFUSED: no documented change (%s) and no mechanism (%s)" % (problem, mproblem))
            return 1
        print("shape: mechanism, %d ordered steps, %d facts, every fact sourced twice"
              % (len(mech["steps"]), mech["facts"]))
        print("OK: spec %s, %d facts, mechanism accepted"
              % (seed.get("gate_spec_version") or "derived", mech["facts"]))
        if not note_ending(seed):
            return 1
        return 0
    print("arc: %s (%s) then %s (%s) - %s" % (arc["before"][:70], arc["before_year"],
                                              arc["after"][:70], arc["after_year"], arc["why"]))
    facts = seed.get("facts") or []
    if len(facts) < 3:
        print("REFUSED: needs at least three facts, has %d" % len(facts))
        return 1
    print("OK: spec %s, %d facts, arc accepted" % (seed.get("gate_spec_version") or "derived", len(facts)))
    if not note_ending(seed):
        return 1
    return 0


def note_ending(seed):
    """Whether the seed carries the ending beat. A note for the old seeds, a refusal for new ones.

    Owner, 31 Dec 2026: every episode now ends on its own countermeasure, a single sourced action rather
    than a list of hotlines. The seeds that predate that decision do not carry one, and refusing them
    would empty the tank; so for those this names the gap instead of closing it, and the count stays
    honest.

    Main, 2 Jan 2027: grandfathering the old ones is fair, letting new ones in without an ending is not.
    A seed added on or after ENDING_FROM with no sourced countermeasure is refused, so the rule binds
    from today even though the tank behind it was written under the older one. Returns True when the
    seed may enter.
    """
    counter = seed.get("counter") or {}
    action = str(counter.get("action") or "").strip()
    sources = [u for u in (counter.get("sources") or []) if str(u).strip()]
    if action and sources:
        print("ending: %s" % action[:90])
        if seed.get("scam_words"):
            print("scam words: %s" % str((seed.get("scam_words") or {}).get("phrase") or "")[:90])
        return True
    added = str((seed.get("row") or {}).get("added_on") or seed.get("added_on") or "").strip()
    if added >= ENDING_FROM:
        print("REFUSED: no sourced countermeasure, so this seed cannot end its episode.")
        print("A seed added on or after %s must end on one sourced action; see docs/FILTER_AUDIT.md."
              % ENDING_FROM)
        return False
    print("NOTE: no sourced countermeasure, so this seed cannot end its episode yet")
    strength = seed.get("source_strength") or {}
    if strength.get("level"):
        print("source strength: %s - %s" % (strength["level"], str(strength.get("why") or "")[:80]))
    return True


if __name__ == "__main__":
    sys.exit(main())
