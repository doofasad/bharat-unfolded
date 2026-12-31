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
        return 0
    print("arc: %s (%s) then %s (%s) - %s" % (arc["before"][:70], arc["before_year"],
                                              arc["after"][:70], arc["after_year"], arc["why"]))
    facts = seed.get("facts") or []
    if len(facts) < 3:
        print("REFUSED: needs at least three facts, has %d" % len(facts))
        return 1
    print("OK: spec %s, %d facts, arc accepted" % (seed.get("gate_spec_version") or "derived", len(facts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
