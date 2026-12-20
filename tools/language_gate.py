"""Fail an English episode if any character a viewer can see is Devanagari, or if it carries a Hindi
audio segment.

The owner's rule on 20 Dec 2026 was "No hindi at all", and it took one angry message to find out how
many places Hindi can reach the screen from: a credit prefix, a cached outro, an overlay string, a
title card. So this reads every string that ends up in the episode and every audio segment that ends
up in the mix, and refuses the build rather than letting one through.

Usage: python3 tools/language_gate.py episodes/NN-slug
Exit:  0 clean, 1 something Hindi is in the episode, 2 no episode
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_locale as CL  # noqa: E402

DEVA = re.compile(r"[\u0900-\u097F]")
FIELDS = ("title", "title_main", "title_sub", "angle", "stamp", "credit", "caption", "card", "text")


def walk(obj, path, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            walk(v, path + "." + str(k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk(v, "%s[%d]" % (path, i), out)
    else:
        out.append((path, obj))


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    d = argv[0]
    if not os.path.isdir(d):
        print("no such episode: %s" % d)
        return 2
    if not CL.EN:
        print("language gate: channel is %s, nothing to check" % CL.LANG)
        return 0

    bad = []
    checked = 0
    for name in ("script.json", "meta.json", "scenes.json"):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            continue
        data = json.load(open(p, encoding="utf-8"))
        found = []
        walk(data, name, found)
        for path, value in found:
            if not isinstance(value, str):
                continue
            if path.endswith("sources") or ".sources[" in path:
                continue          # a quoted source sentence may be in another language
            checked += 1
            if DEVA.search(value):
                bad.append("%s %s carries Devanagari: %s" % (name, path, value[:120]))

    # audio: an English episode has narration segments and nothing else. A cached Hindi end card
    # shows up as a segment the manifest marks end_card, or as a file one past the narration count.
    mp = os.path.join(d, "voice_manifest.json")
    if os.path.exists(mp):
        man = json.load(open(mp, encoding="utf-8"))
        for seg in man.get("segments", []):
            checked += 1
            if seg.get("kind") == "end_card":
                bad.append("voice manifest still carries the Hindi end card: %s" % seg.get("text", "")[:60])
            if DEVA.search(seg.get("text", "")):
                bad.append("voice segment text carries Devanagari: %s" % seg.get("text", "")[:60])
    durs = os.path.join(d, "durs.json")
    if os.path.exists(durs) and os.path.exists(os.path.join(d, "script.json")):
        script = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
        n = len([x for x in script if x.strip()])
        segs = len(json.load(open(durs, encoding="utf-8")))
        checked += 1
        if segs > n:
            bad.append("durs.json has %d segments for %d script lines: an extra one is the Hindi end card"
                       % (segs, n))

    print("language gate: %d string(s) checked, %s" % (checked, CL.LANG))
    for b in bad:
        print("FAIL:", b)
    print("LANGUAGE: %s" % ("BLOCKED" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
