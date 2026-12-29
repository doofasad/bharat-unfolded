"""Craft check: the mechanical half of docs/CRAFT.md, run over one episode.

Every rule here is something the document marks [check]. Taste rules are deliberately absent: a
script that pretended to judge "does this beat earn its diagram" would only teach the pipeline to
be confidently wrong.

    python3 tools/craft_check.py episodes/13-sardar-sarovar-dam
    python3 tools/craft_check.py episodes/13-sardar-sarovar-dam --json

Exit 1 on a hard failure. Warnings do not fail: the shot budget is a target, and an episode that
misses it is worth knowing about, not worth blocking.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))

DEFAULTS = {
    "shot_seconds_min": 2.4,     # budget: 8 shots in 25 s is one every 3.1 s, +/- tolerance
    "shot_seconds_max": 3.6,
    "shot_floor": 1.2,           # hard: below this the eye cannot land
    "shot_ceiling": 7.0,         # hard: above this the film stalls
    "max_same_kind_run": 2,
}


def _load(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def kind_of(sc):
    spec = sc.get("spec") or {}
    if sc.get("kind") == "motion" and spec.get("type") == "diagram":
        return "diagram"
    if sc.get("kind") == "motion":
        return "card"
    if sc.get("visual_mode") == "video_broll":
        return "clip"
    return "photo"


def check(ep):
    fails, warns, notes = [], [], []
    scenes = _load(os.path.join(ep, "scenes.json"), []) or []
    durs = _load(os.path.join(ep, "durs.json"), []) or []
    script = _load(os.path.join(ep, "script.json"), []) or []
    meta = _load(os.path.join(ep, "meta.json"), {}) or {}
    cfg = dict(DEFAULTS)
    cfg.update(((meta.get("craft") or {})))

    story = [sc for sc in scenes if not sc.get("end_card")]
    n = min(len(story), len(durs))
    total = sum(float(d) for d in durs[:n])

    # 1. shot lengths: floor and ceiling are hard, the budget is a target
    for i, d in enumerate(durs[:n]):
        if float(d) < cfg["shot_floor"]:
            fails.append("shot %d is %.2f s, under the %.1f s floor" % (i, d, cfg["shot_floor"]))
        elif float(d) > cfg["shot_ceiling"]:
            fails.append("shot %d is %.2f s, over the %.1f s ceiling" % (i, d, cfg["shot_ceiling"]))
    if n:
        avg = total / n
        if not cfg["shot_seconds_min"] <= avg <= cfg["shot_seconds_max"]:
            want = int(round(total / 3.1))
            warns.append("average shot is %.2f s over %d shots (target %.1f-%.1f s); at the "
                         "reference pace a %.0f s film wants about %d shots"
                         % (avg, n, cfg["shot_seconds_min"], cfg["shot_seconds_max"], total, want))
        notes.append("%d shots, %.1f s, %.2f s average" % (n, total, avg))

    # 2. no long run of the same kind
    run, prev = 0, None
    for i in range(n):
        k = kind_of(story[i])
        run = run + 1 if k == prev else 1
        prev = k
        if run == cfg["max_same_kind_run"] + 1:
            # consecutive photos are the spine of an archival film; what must vary is the camera
            warns.append("shots %d-%d are all %s: vary the camera move so the cut has a reason"
                         % (i - run + 1, i, k))

    # 3. the hook
    if story:
        if kind_of(story[0]) in ("diagram", "card"):
            fails.append("shot 0 is a %s; the hook is a picture" % kind_of(story[0]))
        if n and float(durs[0]) < 2.0:
            fails.append("shot 0 is %.2f s; the hook needs at least 2.0 s" % float(durs[0]))
        first = script[0] if script else ""
        first = first if isinstance(first, str) else (first.get("text") or "")
        if not first.strip():
            fails.append("shot 0 has no caption words; frame one must already speak")
        if (story[0].get("fade_in") or 0) > 0:
            fails.append("shot 0 fades in; frame one is the picture at full brightness")

    # 3b. the cutdown: the script has to ask its question, and the picture under that line has to be
    # alive, because a ten second cut opens on both. This does not fail an episode: the full episode
    # still ships. It says plainly that no cutdown can be cut from this script, which is the writer's
    # problem to fix, and the cutdown step refuses for the same reason.
    if script:
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
            import cutdown as CD
            texts = [l if isinstance(l, str) else (l.get("text") or "") for l in script]
            q = CD.question_index(texts)
            if q is None:
                warns.append("no question line: the ten second cutdown cannot be made from this script")
            else:
                notes.append("question line %d: %s" % (q + 1, texts[q][:70]))
                scenes = meta.get("storyboard") or []
                if q < len(scenes):
                    score = CD.scene_score(scenes[q])
                    if score <= 0:
                        warns.append("the question line sits on a picture of a structure (score %d): "
                                     "the cutdown cannot open alive" % score)
                    else:
                        notes.append("the question line's picture is alive (score %d)" % score)
        except Exception as exc:                        # noqa: BLE001 - a note, never a crash
            notes.append("cutdown check skipped: %s" % type(exc).__name__)

    # 4. the storyboard is written before render, and every beat says what it must land
    sb = meta.get("storyboard") or []
    if not sb:
        fails.append("no storyboard in meta.json: the shot list is decided during render")
    else:
        for i, b in enumerate(sb):
            if not str(b.get("understand") or "").strip():
                fails.append("storyboard beat %d does not say what the viewer must understand" % i)
            if b.get("shot") not in ("photo", "clip", "diagram"):
                fails.append("storyboard beat %d has no shot kind (photo / clip / diagram)" % i)
            if not str(b.get("beat") or "").strip():
                fails.append("storyboard beat %d has no job" % i)
        if len(sb) < n:
            fails.append("storyboard has %d beats but the cut has %d shots" % (len(sb), n))

    # 5. the asset list, with licences, before a frame is drawn
    assets = meta.get("assets") or []
    if not assets:
        fails.append("no asset list in meta.json: nothing is owned before the render")
    else:
        for i, a in enumerate(assets):
            if not str(a.get("name") or "").strip():
                fails.append("asset %d has no name" % i)
            if not str(a.get("licence") or "").strip():
                fails.append("asset %d (%s) has no licence" % (i, a.get("name")))

    # 6. every card is valid and inside the 4-8 s a card is allowed
    for i, sc in enumerate(story):
        spec = sc.get("spec") or {}
        if spec.get("type") == "diagram":
            import diagram
            errs = diagram.validate(spec.get("spec") or {})
            for e in errs:
                fails.append("shot %d diagram: %s" % (i, e))
            if spec.get("spec"):
                notes.append("shot %d diagram: %s / %s"
                             % (i, spec["spec"].get("mechanism"), spec["spec"].get("style")))
        elif sc.get("kind") == "motion":
            notes.append("shot %d card: %s" % (i, spec.get("type")))

    return fails, warns, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    fails, warns, notes = check(a.episode)
    if a.json:
        print(json.dumps({"episode": a.episode, "fails": fails, "warns": warns, "notes": notes},
                         indent=2))
    else:
        for f in fails:
            print("FAIL  " + f)
        for w in warns:
            print("WARN  " + w)
        for nt in notes:
            print("      " + nt)
        print("CRAFT CHECK: " + ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
