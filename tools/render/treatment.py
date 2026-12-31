#!/usr/bin/env python3
"""The named treatments: a parameter set the renderer already controls, chosen per episode.

Owner, 31 Dec 2026. The conventions behind them are the ones the reference sites use, expressed as
parameters: one display face, letter-spaced caps for labels, type landing on a beat rather than fading,
motion that settles, a display face against a plain one. Nothing is fetched from those sites and nothing
is traced from their frames; style is not copyrightable and assets are.

An episode picks one and records it in episodes/NN/treatment.json, so a later reader can say which
treatment produced which frames.

  python3 tools/render/treatment.py list
  python3 tools/render/treatment.py set episodes/NN restrained
  python3 tools/render/treatment.py show episodes/NN
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIBRARY = os.path.join(ROOT, "content", "treatments.json")
DEFAULT = "amber"


def library():
    with open(LIBRARY, encoding="utf-8") as fh:
        return {t["id"]: t for t in json.load(fh).get("treatments", [])}


def load(name=None):
    lib = library()
    return lib.get(name or DEFAULT) or lib[DEFAULT]


def chosen(episode_dir):
    """The treatment for this episode: the one the run asked for, else the one recorded, else default."""
    forced = os.environ.get("BU_TREATMENT", "").strip()
    if forced:
        return forced
    try:
        with open(os.path.join(episode_dir, "treatment.json"), encoding="utf-8") as fh:
            return json.load(fh).get("id") or DEFAULT
    except (OSError, ValueError):
        return DEFAULT


def record(episode_dir, name=None):
    name = name or chosen(episode_dir)
    t = load(name)
    with open(os.path.join(episode_dir, "treatment.json"), "w", encoding="utf-8") as fh:
        json.dump({"id": t["id"], "name": t["name"], "why": t["why"],
                   "caption": t.get("caption", {}), "motion": t.get("motion", {})},
                  fh, ensure_ascii=False, indent=1)
    return t


def main(argv):
    if not argv or argv[0] not in ("list", "set", "show"):
        print(__doc__)
        return 2
    if argv[0] == "list":
        for t in library().values():
            print("%-12s %-18s %s" % (t["id"], t["name"], t["why"][:90]))
        return 0
    ep = argv[1]
    if argv[0] == "set":
        t = record(ep, argv[2] if len(argv) > 2 else None)
        print("treatment: %s recorded for %s" % (t["id"], ep))
        return 0
    print("treatment for %s: %s" % (ep, chosen(ep)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
