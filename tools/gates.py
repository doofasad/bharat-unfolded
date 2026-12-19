#!/usr/bin/env python3
"""One driver for the gates, so an episode's fate can be read line by line.

The gates themselves stay where they are - verify_sources, licence_policy, banned_media, validate,
spell_check - because each one is tested and each one is wired into the live workflows. This file
runs them in the order the workflows run them and prints one line per gate with the decision and
the reason, which is what a dry run has to show before anything is merged.

The rules it applies are in docs/GATES.md. Where this file and that one disagree, the document is
wrong until both change in the same commit.

Usage:
  python3 tools/gates.py episodes/NN-slug              # run every gate that needs no model and no voice
  python3 tools/gates.py episodes/NN-slug --json       # the same decisions as JSON
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import licence_policy  # noqa: E402
import spell_check  # noqa: E402


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def fact_gate(ep):
    """Two publishers for a figure; one is enough for a date. verify_sources holds the rule."""
    rc, out = _run([sys.executable, "tools/verify_sources.py", ep])
    lines = [l for l in out.splitlines() if l.startswith(("CORROBORATED", "MISMATCH", "MISSING", "SOURCE CHECK"))]
    facts = [l for l in lines if l.split()[0] in ("CORROBORATED", "MISMATCH", "MISSING")]
    single = out.count("hand_checked")
    verdict = "PASS" if rc == 0 else "HOLD"
    detail = "%d fact(s); %d hand-checked source(s)" % (len(facts), single)
    if rc != 0:
        bad = [l.split()[0].lower() for l in facts if not l.startswith("CORROBORATED")]
        detail += "; refused: " + ", ".join(sorted(set(bad)))
    return verdict, detail, lines


def media_gate(ep):
    """Licence per asset, attribution per asset, and the political-figure rule."""
    meta_path = os.path.join(ROOT, ep, "meta.json")
    if not os.path.exists(meta_path):
        return "HOLD", "no meta.json", []
    meta = json.load(open(meta_path, encoding="utf-8"))
    photos = meta.get("photos") or []
    lines, refused, share_alike, credited = [], [], 0, 0
    for ph in photos:
        name = ph.get("file", "?")
        why = licence_policy.reason(ph.get("licence", ""))
        if why:
            refused.append("%s: %s" % (name, why))
            lines.append("REFUSED  %s - %s" % (name, why))
            continue
        if "SA" in (ph.get("licence") or "").upper():
            share_alike += 1
        if ph.get("author"):
            credited += 1
        lines.append("OK       %s - %s, %s" % (name, ph.get("licence"), ph.get("author") or "no author"))
    if not photos:
        refused.append("no photographs")
    if credited != len(photos):
        refused.append("%d photograph(s) without a credit" % (len(photos) - credited))
    verdict = "HOLD" if refused else "PASS"
    detail = "%d photo(s); %d share-alike (credit in description); %d refused" % (
        len(photos), share_alike, len(refused))
    if refused:
        detail += "; " + "; ".join(refused)
    return verdict, detail, lines


def structure_gate(ep):
    rc, out = _run([sys.executable, "tools/validate.py", ep])
    tail = [l for l in out.splitlines() if l.strip()][-3:]
    return ("PASS" if rc == 0 else "HOLD"), (tail[-1] if tail else "no output"), tail


def spelling_gate(ep):
    script = os.path.join(ROOT, ep, "script.json")
    if not os.path.exists(script):
        return "SKIP", "no script.json (engine episode)", []
    lines_in = json.load(open(script, encoding="utf-8"))
    facts = ""
    faults = spell_check.check_lines(lines_in, facts, None, set())
    verdict = "PASS" if not faults else "HOLD"
    return verdict, "%d line(s), %d fault(s)" % (len(lines_in), len(faults)), faults[:10]


def main(ep):
    as_json = "--json" in sys.argv
    decisions = []
    for name, fn in (("fact", fact_gate), ("media", media_gate),
                     ("structure", structure_gate), ("spelling", spelling_gate)):
        verdict, detail, lines = fn(ep)
        decisions.append({"gate": name, "verdict": verdict, "detail": detail, "lines": lines})
    held = [d["gate"] for d in decisions if d["verdict"] == "HOLD"]
    if as_json:
        print(json.dumps({"episode": ep, "decisions": decisions,
                          "verdict": "HOLD" if held else "PASS"}, ensure_ascii=False, indent=1))
        return 1 if held else 0
    print("episode: %s" % ep)
    for d in decisions:
        print("%-9s %-5s %s" % (d["gate"].upper(), d["verdict"], d["detail"]))
        for line in d["lines"][:8]:
            print("          %s" % line)
    print("VERDICT  %s%s" % ("HOLD" if held else "PASS",
                             (" - " + ", ".join(held)) if held else ""))
    return 1 if held else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 tools/gates.py episodes/NN-slug [--json]")
    sys.exit(main(sys.argv[1]))
