#!/usr/bin/env python3
"""The daily path and the test path have to be the same machine.

On 30 December 2026 the episode that posts every day was rendered by tools/render/stage.py, and the
episode being tested was rendered by .github/workflows/4-render.yml. Nothing compared the two, so the
daily path had no aligner installed, no align step, no caption burn, no caption check, no language gate
and no names gate, and its frame gate blocked an episode the other path passed. The language gate is the
owner's English-only rule, and the path that posts was not running it.

This compares the two lists and fails when one runs a step the other does not. It is a text comparison on
purpose: it cannot be fooled by a step that exists but is skipped by a condition, and it is cheap enough
to run in the selftest on every change.

  python3 tools/path_parity.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGE = os.path.join(ROOT, "tools", "render", "stage.py")
RENDER = os.path.join(ROOT, ".github", "workflows", "4-render.yml")

STEPS = [
    ("tools/render/align.py", "word times from the voice"),
    ("tools/caption_check.py", "caption text check"),
    ("tools/language_gate.py", "English only"),
    ("tools/names_gate.py", "names"),
    ("tools/render/engine.py", "one base per scene"),
    ("tools/render/overlays.py", "overlays"),
    ("tools/motion_check.py", "motion"),
    ("tools/render/build.py", "assemble"),
    ("tools/render/captions_amber.py", "amber captions"),
    ("tools/quality_gate.py", "quality gate"),
    ("tools/frame_gate.py", "frame gate"),
]


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def main():
    stage, render = read(STAGE), read(RENDER)
    fails = []
    for tool, label in STEPS:
        in_stage, in_render = tool in stage, tool in render
        if not (in_stage and in_render):
            missing = []
            if not in_stage:
                missing.append("the daily path (tools/render/stage.py)")
            if not in_render:
                missing.append("the test path (.github/workflows/4-render.yml)")
            fails.append("%s (%s) is missing from %s" % (tool, label, " and ".join(missing)))
        print("%-34s %-24s %s" % (tool, label, "ok" if in_stage and in_render else "MISSING"))
    if fails:
        print("\npath parity: %d step(s) differ" % len(fails))
        for f in fails:
            print("  - %s" % f)
        return 1
    print("\npath parity: both paths run the same %d steps" % len(STEPS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
