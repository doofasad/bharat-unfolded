#!/usr/bin/env python3
"""Which narration segments have to be voiced again before a build can use the audio in the folder.

Kept out of voice.py so it can be tested without a voice, ffmpeg or a network: voice.py runs top to
bottom the moment it is imported, and this decision is the part that was wrong.

Two different faults, and they are not the same fault:

  stale      a manifest entry exists for this line and says different text. Someone changed text a
             manifest already recorded, so the script's approval no longer covers the audio, and the
             run stops unless --force says otherwise.
  no_record  an audio file exists and no manifest entry says which text made it. There is no evidence
             the file matches the script at all, so it is voiced again rather than kept.

The second case is why episode 13 failed twice on 25 Dec 2026. voice.py writes its manifest only after
the length band passes, so a run that dies at the voice step leaves its audio in the folder and no
record of the text behind it. The next run found seg0..seg7 already there, found no manifest, kept all
of them and measured 29.9 s of audio made from a 492-character script against a 549-character one. The
band caught it that night; had the old audio been longer, the video would have been rendered and posted
with a voice that did not match its script. voice.py now also writes the manifest before the band
check, so this cannot happen again by that route; this function is what refuses to trust audio that no
record vouches for.
"""
import os


def segment_plan(narr, segs, out):
    """Return (stale, no_record): the lines whose recorded text changed, and the unrecorded ones."""
    recorded = {i: seg.get("text") for i, seg in enumerate(segs) if i < len(narr)}
    # Both answers are about audio that is actually there. A line with no file is simply voiced: there
    # is nothing to keep and nothing to be wrong about, and refusing a run over it would be a gate
    # firing at an empty folder.
    stale = [i for i in range(len(narr))
             if os.path.exists(os.path.join(out, "seg%d.wav" % i))
             and i in recorded and recorded[i] != narr[i]]
    no_record = [i for i in range(len(narr))
                 if os.path.exists(os.path.join(out, "seg%d.wav" % i)) and i not in recorded]
    return stale, no_record
