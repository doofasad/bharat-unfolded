#!/usr/bin/env python3
"""Proves the voice step cannot keep audio that no record vouches for.

Episode 13, 25 Dec 2026: a run died at the voice step, leaving seg0..seg7.wav in the folder and no
manifest, because the manifest was written only after the length band passed. The retry found the
audio, found no manifest, kept all eight segments, measured 29.9 s of audio made from a 492-character
script against a 549-character one, and failed the band a second time. Had that old audio been longer,
the video would have rendered and posted with a voice that did not match its script.

tools/voice_plan.segment_plan is the decision voice.py makes before it keeps anything. This proves it
in every state a folder can be left in. Stdlib only, no voice, no network. Run:
python3 tools/voice_reuse_selftest.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from voice_plan import segment_plan                                        # noqa: E402

FAILS = []
OLD = ["An older line of the script, number %d." % i for i in range(8)]
NEW = ["A river spills over a barren plain, water everywhere.",
       "Work began, then the court stopped it over the families it would displace."] * 4


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def folder(tmp, segs_written, name):
    out = os.path.join(tmp, name)
    os.makedirs(out, exist_ok=True)
    for i in range(segs_written):
        open(os.path.join(out, "seg%d.wav" % i), "wb").write(b"RIFF")
    return out


def manifest(lines):
    return [{"text": t, "duration": 3.0} for t in lines]


with tempfile.TemporaryDirectory() as tmp:
    # 1. a fresh folder: nothing is stale, nothing is regenerated for want of a record
    out = folder(tmp, 0, "fresh")
    stale, no_record = segment_plan(NEW, [], out)
    check(stale == [] and no_record == [], "a fresh folder keeps nothing and regenerates nothing")

    # 2. audio with no manifest at all: the 25 Dec case, every segment is voiced again
    out = folder(tmp, 8, "no-manifest")
    stale, no_record = segment_plan(NEW, [], out)
    check(stale == [], "audio with no manifest is not reported as changed text")
    check(no_record == list(range(8)),
          "audio with no manifest is voiced again, all eight segments (the 25 Dec failure)")

    # 3. a manifest that records the old text: the script's approval no longer covers the audio
    stale, no_record = segment_plan(NEW, manifest(OLD), out)
    check(stale == list(range(8)), "a manifest of the old text is stale in every segment")
    check(no_record == [], "a stale segment is not also reported as unrecorded")

    # 4. a manifest that matches the script: everything is kept
    stale, no_record = segment_plan(NEW, manifest(NEW), out)
    check(stale == [] and no_record == [], "a matching manifest keeps every segment")

    # 5. a run that died part way through: the lines it never voiced are the ones voiced again
    out = folder(tmp, 3, "partial")
    stale, no_record = segment_plan(NEW, manifest(NEW[:3]), out)
    check(stale == [], "a partial manifest has no stale text")
    check(no_record == [], "a partial manifest whose audio all matches keeps what it has")

    out = folder(tmp, 5, "partial-unrecorded")
    stale, no_record = segment_plan(NEW, manifest(NEW[:3]), out)
    check(no_record == [3, 4], "audio beyond the manifest's record is voiced again, and only that")

    # 6. a line with no audio file is never stale, whatever the manifest says
    out = folder(tmp, 0, "empty")
    stale, no_record = segment_plan(NEW, manifest(OLD), out)
    check(stale == [] and no_record == [], "a line with no audio file is voiced, not called stale")

print()
if FAILS:
    print("FAILED: %d check(s)" % len(FAILS))
    for f in FAILS:
        print("  - " + f)
    sys.exit(1)
print("all checks pass: the voice step keeps audio only when a manifest entry says which text made it")
