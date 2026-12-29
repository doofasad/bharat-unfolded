#!/usr/bin/env python3
"""Which photograph belongs under the question line.

A ten second cut opens on the script's question, so the picture under that line has to be alive: a
person, an animal or water. When the line's own photograph matches the words but shows a structure,
the cutdown cannot open alive and the full episode cannot be cut. This picks the alternative.

The judgement of "alive" is tools/render/cutdown.py's, so the picker and the cutter cannot disagree
about what a living picture is.
"""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
import cutdown as CD                                    # noqa: E402


def score_of(photo):
    return CD.scene_score({"photo": (photo or {}).get("file") or "",
                           "description": (photo or {}).get("subject") or ""})


def alive_alternative(current, photos):
    """The liveliest photograph in the set when the current one is a structure, else None."""
    if score_of(current) > 0:
        return None
    ranked = sorted((photos or []), key=lambda p: -score_of(p))
    if not ranked:
        return None
    best = ranked[0]
    if best is current or score_of(best) <= 0:
        return None
    return best


def selftest():
    dam = {"file": "power_house_of_tehri_dam.jpg", "subject": "the powerhouse"}
    lake = {"file": "lake_created_by_tehri_dam_on_river_bagir.jpg", "subject": "the lake"}
    aerial = {"file": "aerial_view_of_dam.jpg", "subject": "an aerial view"}
    assert alive_alternative(lake, [dam, lake]) is None, "a living picture is left alone"
    assert alive_alternative(dam, [dam, lake]) is lake, "a structure is replaced by the living picture"
    assert alive_alternative(aerial, [aerial, dam]) is None, "nothing alive means nothing to swap in"
    print("cutdown rank selftest: a living picture stays, a structure is replaced by the liveliest "
          "picture in the set, and a set with nothing alive is left alone")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)
