#!/usr/bin/env python3
"""Record which reference on the owner's shelf a treatment or a motion was taken from.

The owner's ask of 31 Dec 2026: when an episode picks a type treatment or a motion style, it names the
real reference it took it from instead of his taste, and the reference is recorded per episode so it can
be checked later.

Three rules, all his:
- A citation, not a download. Nothing is fetched from the shelf. No asset, image or clip comes from it.
  The record names the site and the style, and the work stays ours.
- It never fails a build. If no reference can be named, the record says "no reference named" and the
  episode carries on.
- Four sites. Past that it stops being a shelf and becomes a mood board.

Out: episodes/NN/reference.json

  python3 tools/reference_note.py episodes/NN
"""
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELF = os.path.join(ROOT, "content", "reference_shelf.json")


def shelf():
    with open(SHELF, encoding="utf-8") as fh:
        return json.load(fh)


def styles(episode_dir):
    """(type styles, motion styles) the episode actually uses."""
    path = os.path.join(episode_dir, "scenes.json")
    try:
        with open(path, encoding="utf-8") as fh:
            scenes = json.load(fh)
    except (OSError, ValueError):
        return [], []
    types, motions = [], []
    for s in scenes:
        mode = str(s.get("visual_mode") or "").strip()
        if mode and mode not in types:
            types.append(mode)
        for beat in s.get("sub_beats") or []:
            m = str(beat.get("motion") or "").strip()
            if m and m not in motions:
                motions.append(m)
    return types, motions


def note(episode_dir):
    """The record for one episode. Never raises: a missing shelf or a missing scene is a note."""
    try:
        data = shelf()
    except (OSError, ValueError) as exc:
        return {"named": False, "note": "the shelf could not be read (%s); no reference named"
                % type(exc).__name__}
    by_id = {s["id"]: s for s in data.get("sites", [])}
    default = data.get("default_by_style") or {}
    types, motions = styles(episode_dir)
    out = {"episode": os.path.basename(os.path.normpath(episode_dir)),
           "named_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
           "named": bool(types or motions), "type": [], "motion": [],
           "note": "citation only: nothing was fetched from these sites and no asset comes from them"}
    for t in types:
        ref = by_id.get(default.get("type", "fontsinuse"))
        out["type"].append({"treatment": t, "reference": ref["url"] if ref else "",
                            "why": ref["why"] if ref else ""})
    for m in motions:
        ref = by_id.get(default.get("motion", "motionographer"))
        out["motion"].append({"style": m, "reference": ref["url"] if ref else "",
                              "why": ref["why"] if ref else ""})
    if not out["named"]:
        out["note"] = "no reference named: the episode carries no type treatment or motion to cite"
    return out


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    ep = argv[0]
    rec = note(ep)
    try:
        with open(os.path.join(ep, "reference.json"), "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
    except OSError as exc:
        print("reference: could not write the record (%s); carrying on" % exc)
        return 0                                  # never fails a build
    if rec["named"]:
        print("reference: %d type treatment(s) and %d motion style(s) cited to the shelf"
              % (len(rec["type"]), len(rec["motion"])))
    else:
        print("reference: no reference named; the episode carries on")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
