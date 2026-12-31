"""Render one episode and run its gates, with a plain fallback when the style gates fail.

This is the step the daily post calls instead of the five separate steps it used to have. The
reason is his rule: a missing post is worse than a plain one. So the episode is rendered with the
motion inserts on, and if any gate refuses that cut, the bases are re-rendered with the inserts off
and the same chain runs again. The exit code is the plain attempt's, which means:

    inserts on  -> gates pass          exit 0, the post carries the inserts
    inserts on  -> a gate refuses      re-render plain; exit 0 if the plain cut passes
    plain       -> a gate refuses      exit 1, nothing is posted, exactly as before

    python3 tools/render/stage.py episodes/13-sardar-sarovar-dam
    python3 tools/render/stage.py episodes/13-sardar-sarovar-dam --self-test

--self-test forces the first attempt to fail so the fallback path can be proved without waiting for
a real gate failure. It is for testing the fallback, never for a post.
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GATE_FILE = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "gate")
GATE_OUT = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "gate_out.txt")


def _gate(name):
    try:
        with open(GATE_FILE, "w", encoding="utf-8") as fh:
            fh.write(name + "\n")
    except OSError:
        pass


def _run(args, env, name, capture=False):
    _gate(name)
    p = subprocess.run(args, cwd=ROOT, env=env, text=True,
                       stdout=subprocess.PIPE if capture else None,
                       stderr=subprocess.STDOUT if capture else None)
    if capture:
        out = p.stdout or ""
        try:
            with open(GATE_OUT, "w", encoding="utf-8") as fh:
                fh.write(out)
        except OSError:
            pass
        sys.stdout.write(out)
    return p.returncode


def attempt(ep, motion, self_test_fail=False):
    """One full pass: plan, render every story scene, overlays, gates, build. Returns failing gate."""
    env = dict(os.environ)
    env["BU_MOTION_INSERTS"] = "1" if motion else "0"
    py = sys.executable or "python3"

    if _run([py, "tools/visual_director.py", ep], env, "plan", capture=True) != 0:
        return "plan"
    # The reference shelf is a citation, not a step: it records which shelf entry a treatment or a
    # motion was taken from, and a missing citation must never cost a post, so its result is ignored.
    _run([py, "tools/reference_note.py", ep], env, "reference")
    # The aligner was only ever run by the standalone render workflow, so an episode posted by the
    # daily path carried captions on an even spread even when real word times were available. It
    # never fails the build: without an aligner the captions fall back exactly as they did before.
    if _run([py, "tools/render/align.py", ep, "--force"], env, "word times") != 0:
        print("STAGE: the aligner did not run; captions fall back to an even spread")
    # The three checks the standalone render workflow runs before the bases, and this path did not.
    # language_gate is the one that matters most: it is the English-only rule, and the path that posts
    # every day was not running it. Same order as 4-render.yml, and tools/path_parity.py keeps the two
    # lists honest from now on.
    for tool, label in (("tools/caption_check.py", "captions"),
                        ("tools/language_gate.py", "language"),
                        ("tools/names_gate.py", "names")):
        if _run([py, tool, ep], env, label, capture=True) != 0:
            return label
    scenes = json.load(open(os.path.join(ep, "scenes.json"), encoding="utf-8"))
    idx = [i for i, s in enumerate(scenes) if not s.get("end_card")]
    for i in idx:
        if _run([py, "tools/render/engine.py", ep, str(i)], env, "render") != 0:
            return "render"
    if _run([py, "tools/render/overlays.py", ep], env, "overlays") != 0:
        return "overlays"
    if self_test_fail:
        print("STAGE: self-test is forcing the first attempt to fail at motion")
        return "motion"
    if _run([py, "tools/motion_check.py", ep], env, "motion") != 0:
        return "motion"
    if _run([py, "tools/render/build.py", ep], env, "build") != 0:
        return "build"
    # The amber caption layer, burned here as well as in the standalone render workflow. Without this
    # step a cut rendered by the daily path carries no subtitle on its paper scenes, and the frame gate
    # blocks the episode on a cut that the same episode passes when the other workflow renders it. That
    # is what happened to 12-tehri-dam at 07:33 on 30 Dec 2026.
    script_txt = os.path.join(ep, "script.txt")
    try:
        with open(script_txt, "w", encoding="utf-8") as fh:
            for line in json.load(open(os.path.join(ep, "script.json"), encoding="utf-8")):
                fh.write((line.get("text", "") if isinstance(line, dict) else str(line)) + "\n")
    except (OSError, ValueError):
        pass
    amber = os.path.join(ep, "final_amber.mp4")
    if _run([py, "tools/render/captions_amber.py", os.path.join(ep, "build", "voice.wav"),
             os.path.join(ep, "final.mp4"), amber, "--script", script_txt,
             "--durs", os.path.join(ep, "durs.json")], env, "captions") == 0:
        os.replace(amber, os.path.join(ep, "final.mp4"))
        print("STAGE: amber captions burned")
    else:
        print("STAGE: the amber caption pass failed; the cut keeps the picture as assembled")
    if _run([py, "tools/quality_gate.py", ep], env, "quality", capture=True) != 0:
        return "quality"
    if _run([py, "tools/frame_gate.py", ep], env, "frame", capture=True) != 0:
        return "frame"
    try:
        os.remove(GATE_FILE)
    except OSError:
        pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    ep = a.episode

    cfg = {}
    try:
        cfg = json.load(open(os.path.join(ROOT, "content", "production_config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        pass
    want = bool(cfg.get("enable_motion_inserts"))

    if want:
        bad = attempt(ep, True, self_test_fail=a.self_test)
        if bad is None:
            print("STAGE: inserts ON, gates passed. This cut carries the style.")
            return 0
        print("STAGE: inserts ON failed at %s. Re-rendering plain so the post is not missed." % bad)

    bad = attempt(ep, False)
    if bad is None:
        print("STAGE: plain cut, gates passed. This cut carries no inserts." if want
              else "STAGE: inserts OFF by config, gates passed.")
        return 0
    print("STAGE: plain cut failed at %s. Nothing is posted." % bad)
    return 1


if __name__ == "__main__":
    sys.exit(main())
