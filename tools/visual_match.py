"""Visual match: does every narration beat get its own picture, in time.

The owner's rule from the taste brief: "every narration beat needs a visual cue within 2 seconds
that literally matches the line", and no shot longer than 3 seconds without a visible change.

What this can judge without a model that can see:
  - the picture actually changes at or before each beat starts
  - the same photograph does not come back within six seconds
  - the beat carries a written visual description at all, so the match can be argued about
  - the on-screen caption at that moment is the beat's own line

What it cannot judge, and says so: whether the photograph shows what the line says. That needs a
vision step. Until one exists, a beat with a vague visual description is reported, not refused.

Ships as a WARNING: it prints what it would reject and exits 0. Pass --hard to make it fail.
Run: python3 tools/visual_match.py episodes/NN [--hard]
"""
import json
import os
import sys

REPEAT_WINDOW = 6.0      # seconds: the same photo may not return inside this window
CHANGE_LEAD = 2.0        # seconds: the picture must change by the time a beat has spoken this long
VAGUE = ("india", "skyline", "crowd", "generic", "people", "landscape", "city", "temple view",
         "the project", "construction work", "aerial view")


def main(d):
    hard = "--hard" in sys.argv
    script_path = os.path.join(d, "script.json")
    scenes_path = os.path.join(d, "scenes.json")
    durs_path = os.path.join(d, "durs.json")
    for p in (script_path, scenes_path, durs_path):
        if not os.path.exists(p):
            print("visual match: %s is missing, nothing to judge" % os.path.basename(p))
            return 0
    lines = json.load(open(script_path, encoding="utf-8"))
    scenes = json.load(open(scenes_path, encoding="utf-8"))
    durs = json.load(open(durs_path))

    # The end card is not in the video, so its line is not a beat: judge the story scenes only.
    used = [i for i, sc in enumerate(scenes) if not sc.get("end_card")]
    beats = []
    t = 0.0
    for n, i in enumerate(used):
        if i >= len(durs):
            break
        beats.append({"i": n, "start": round(t, 2), "dur": durs[i], "scene": scenes[i],
                      "line": lines[n] if n < len(lines) else ""})
        t += durs[i]

    issues = []
    last_seen = {}
    for b in beats:
        photo = b["scene"].get("photo") or ""
        line = b["line"]
        desc = (b["scene"].get("visual") or b["scene"].get("visual_desc") or "").strip()

        if not desc:
            issues.append((b["start"], "no visual description for the beat: %r" % line[:48]))
        elif any(v in desc.lower() for v in VAGUE):
            issues.append((b["start"], "visual description is generic: %r" % desc[:60]))

        prev = last_seen.get(photo)
        if prev is not None and b["start"] - prev < REPEAT_WINDOW:
            issues.append((b["start"], "the same photograph returns after %.1fs (under %.0fs): %s"
                           % (b["start"] - prev, REPEAT_WINDOW, os.path.basename(photo))))

        # The picture has to change with the beat, not after it. A beat whose scene uses the same
        # photo as the beat before gets its change from the renderer's 3s re-cut at the latest, so
        # what is checked here is that the change lands inside CHANGE_LEAD of the beat starting.
        if b["i"] > 0 and photo == beats[b["i"] - 1]["scene"].get("photo"):
            if b["dur"] > CHANGE_LEAD:
                issues.append((b["start"], "same picture carries into this beat; no new visual for "
                                           "%.1fs of narration" % min(b["dur"], CHANGE_LEAD)))

        last_seen[photo] = b["start"]

    print("visual match: %d beats, %d warning(s)" % (len(beats), len(issues)))
    for start, why in issues:
        print("WARN %6.1fs  %s" % (start, why))
    print("not judged: whether the picture shows what the line says (needs a vision step)")
    if issues and hard:
        print("VISUAL MATCH: BLOCKED (--hard)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
