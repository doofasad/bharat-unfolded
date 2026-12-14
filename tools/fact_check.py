"""Fact check: every number in the script must come from a verified fact with a source.

The owner's rule from the taste brief, kept as its own gate and separate from any score: a number,
date or name that is not in the verified facts is a hard fail, and a misstated fact is too. This
gate answers one question per number: which verified fact says this, and who published it.

It is deliberately narrow. It refuses a number it cannot trace rather than reasoning about whether
the number is plausible, because a wrong date on a history channel is worse than a missing video.

Rollout: it ships as a warning (exit 0, prints what it would refuse). Pass --hard to block.
Run: python3 tools/fact_check.py episodes/NN [--hard]
"""
import json
import os
import re
import sys

DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")


def norm(v):
    s = str(v).translate(DEVANAGARI)
    s = s.replace(",", "").replace(" ", "")
    return s


def numbers_in(text):
    """Every number the line says: digits, and English or Devanagari digits mixed in Hindi."""
    out = []
    for m in re.finditer(r"\d+(?:[.,]\d+)?", text.translate(DEVANAGARI)):
        out.append(m.group(0).replace(",", ""))
    return out


def load_seed(d):
    slug = os.path.basename(os.path.normpath(d))
    for p in (os.path.join("content", "topics", slug + ".json"),
              os.path.join(d, "meta.json")):
        if os.path.exists(p):
            obj = json.load(open(p, encoding="utf-8"))
            if obj.get("facts"):
                return obj, p
    return None, None


def main(d):
    hard = "--hard" in sys.argv
    seed, seed_path = load_seed(d)
    script_path = os.path.join(d, "script.json")
    if not seed or not os.path.exists(script_path):
        print("fact check: no seed facts or no script for %s, nothing to check" % d)
        return 0
    lines = json.load(open(script_path, encoding="utf-8"))

    facts = []
    for i, f in enumerate(seed.get("facts") or []):
        pubs = [s for s in (f.get("sources") or []) if (s.get("url") or "").startswith("http")]
        facts.append({"id": "f%d" % (i + 1), "value": norm(f.get("value", "")),
                      "unit": f.get("unit", ""), "claim": f.get("claim", ""),
                      "publishers": sorted({(s.get("publisher") or s.get("url")) for s in pubs}),
                      "urls": [s.get("url") for s in pubs]})

    refusals, ok = [], 0
    for n, line in enumerate(lines, 1):
        for num in numbers_in(line):
            # A fact's number can live in its value field or inside its claim ("between 1003 and
            # 1010"). Both are the same verified fact with the same sources, so both count; what
            # does not count is a number that appears nowhere in the verified facts.
            def says(f, num):
                if f["value"] and (f["value"] == num or f["value"].startswith(num + ".")
                                   or num == f["value"].split(".")[0]):
                    return True
                return re.search(r"(?<![\d.])" + re.escape(num) + r"(?![\d])", f["claim"] or "") is not None
            hit = [f for f in facts if says(f, num)]
            if not hit:
                refusals.append("line %d: %s has no verified fact (no fact says this number)" % (n, num))
                continue
            f = hit[0]
            if len(f["publishers"]) < 2:
                refusals.append("line %d: %s rests on %d publisher(s) only (%s)"
                                % (n, num, len(f["publishers"]), ", ".join(f["publishers"]) or "none"))
                continue
            ok += 1

    print("fact check: %d number(s) traced, %d refused" % (ok, len(refusals)))
    for r in refusals:
        print("REFUSE " + r)
    if refusals and hard:
        print("FACT CHECK: BLOCKED (--hard)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
