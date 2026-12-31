"""Fail an episode before it renders if any caption would run past the safe area.

The 16 Dec 2026 upload drew every caption as a box; the 20 Dec caption test found the other way a
caption can be wrong: with no size that fits two lines, the fitter used to draw the whole card at
the full size in one line, off both edges of a 1080 frame, and nothing in the pipeline noticed.
This measures every card the renderer will draw and refuses the build when one does not fit.

Usage: python3 tools/caption_check.py episodes/NN-slug [--script script.json]
Exit:  0 every caption fits, 1 at least one does not
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from engine import bharat_engine as E  # noqa: E402
import channel_locale as CL  # noqa: E402


def cards_for(d, name="script.json"):
    path = os.path.join(d, name)
    if not os.path.exists(path):
        return None
    lines = json.load(open(path, encoding="utf-8"))
    if isinstance(lines, dict):
        # An episode.json is a dict, not a list of lines. Measuring it as a list raised KeyError: 0 on
        # 89's first build, which stopped the render before it started. Measure the cards the renderer
        # will actually draw, drawn beats included.
        cards = E.cards_for_episode(lines)
        if lines.get("drawn_cards"):
            # a drawn episode captions one word at a time, so the unit measured is the word
            words = []
            for c in cards:
                words.extend([w.upper() for w in c.split()])
            return words
        return cards
    if lines and isinstance(lines[0], dict):
        lines = [x.get("text", "") for x in lines]
    return E.cards_from_script(lines)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    d = argv[0]
    cards = cards_for(d)
    if cards is None:
        cards = cards_for(d, "episode.json")
    if not cards:
        print("caption check: no script to measure in %s" % d)
        return 0
    bad = 0
    print("caption check: %d card(s), %s, starting %d px, floor %d px, safe width %d px"
          % (len(cards), CL.LANG, E.CAP_PX, E.CAP_MIN, int(E.W * E.CAP_SAFE)))
    for c in cards:
        ok, widest, size, lines = E.caption_fits(c)
        if ok:
            print("  %3d px  %2d line(s)  %4d px  %s" % (size, len(lines), widest, c))
        else:
            bad += 1
            print("  FAIL  does not fit two lines above %d px: %s" % (E.CAP_MIN, c))
    print("CAPTIONS: %s" % ("BLOCKED" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
