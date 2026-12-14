#!/usr/bin/env python3
"""Checks for tools/refusals.py: three writer refusals park a subject, one seed refusal parks it,
and a corrected seed starts clean."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refusals

FAILS = []


def check(name, cond, detail=""):
    if cond:
        print("ok   %s" % name)
    else:
        FAILS.append(name)
        print("FAIL %s %s" % (name, detail))


def seed(root, slug, body="{}"):
    path = os.path.join(root, "content", "topics")
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, slug + ".json"), "w", encoding="utf-8") as f:
        f.write(body)


def main():
    root = tempfile.mkdtemp(prefix="refusals-")
    slug = "46-dholavira-reservoirs"
    seed(root, slug, '{"a": 1}')

    check("unknown subject is not parked", refusals.is_parked("99-unknown", root) is False)
    check("unknown subject has no attempts", refusals.attempts("99-unknown", root) == 0)

    out = refusals.record(slug, "review", "reviewer found a claim the facts do not support", root)
    check("first writer refusal counts", out["attempts"] == 1 and out["parked"] is False, str(out))
    check("one refusal does not park", refusals.is_parked(slug, root) is False)

    out = refusals.record(slug, "validate", "script broke a format rule", root)
    check("second refusal counts", out["attempts"] == 2 and out["parked"] is False, str(out))

    out = refusals.record(slug, "review", "still unsupported", root)
    check("third refusal parks", out["attempts"] == 3 and out["parked"] is True, str(out))
    check("parked reads back", refusals.is_parked(slug, root) is True)
    check("parked lists it", refusals.parked(root) == [slug], str(refusals.parked(root)))
    check("attempts survive", refusals.attempts(slug, root) == 3)

    state = json.load(open(os.path.join(root, "content", "refusals.json"), encoding="utf-8"))
    gates = [h["gate"] for h in state[slug]["history"]]
    check("history keeps every refusal in order", gates == ["review", "validate", "review"], str(gates))

    # A corrected sheet recompiles the topic file: new bytes, so the subject starts again.
    seed(root, slug, '{"a": 2}')
    check("a corrected seed lifts the park", refusals.is_parked(slug, root) is False)
    check("a corrected seed starts at zero", refusals.attempts(slug, root) == 0)
    out = refusals.record(slug, "review", "new seed, new script, still refused", root)
    check("after correction the count starts at one", out["attempts"] == 1 and out["parked"] is False, str(out))

    # A seed refusal is not the writer's variance: one is enough.
    other = "32-navi-mumbai-airport"
    seed(root, other, '{"b": 1}')
    out = refusals.record(other, "photos", "no licensed photo set", root)
    check("one seed refusal parks", out["attempts"] == 1 and out["parked"] is True, str(out))
    check("seed-parked reads back", refusals.is_parked(other, root) is True)

    # Infrastructure is not a refusal, and counting it would park a good subject over an outage.
    for gate in ("gemini_quota", "infrastructure", "reviewer_unavailable", ""):
        try:
            refusals.record(other, gate, "x", root)
            check("infrastructure gate %r is refused" % gate, False)
        except ValueError:
            check("infrastructure gate %r is refused" % gate, True)

    check("clear forgets the attempts", refusals.clear(slug, root) is True)
    check("cleared subject is not parked", refusals.is_parked(slug, root) is False)
    check("clearing an unknown subject says so", refusals.clear("99-unknown", root) is False)

    # A proposed row with no compiled topic has no seed bytes: parking it still works, and a later
    # compile (new bytes) lifts it.
    broken = "05-bogibeel-bridge"
    out = refusals.record(broken, "seed", "fewer than two publishers", root)
    check("a subject with no compiled seed parks", out["parked"] is True and out["seed_sha"] == "", str(out))
    seed(root, broken, '{"c": 1}')
    check("compiling the seed lifts it", refusals.is_parked(broken, root) is False)

    # History is capped so a repeatedly refused subject cannot grow the file without limit.
    seed(root, slug, '{"n": "cap"}')
    for i in range(15):
        refusals.record(slug, "review", "refused %d" % i, root)
    state = json.load(open(os.path.join(root, "content", "refusals.json"), encoding="utf-8"))
    check("history is capped at ten", len(state[slug]["history"]) == 10, str(len(state[slug]["history"])))

    print()
    if FAILS:
        print("%d check(s) failed: %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("all refusals checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
