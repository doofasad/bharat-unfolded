#!/usr/bin/env python3
"""Selftest: the title gate reads a figure as one number.

On 28 Dec 2026 the toll reader matched the last group of "Rs 2,963.66 crore" and
refused Tehri's angle for not carrying a toll of 66, a number no fact in the seed
contained. A gate that invents a figure refuses true things, which is the same failure
as accepting false ones, so the grouped decimal is pinned here.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import title_gate as T  # noqa: E402

SEED = {
    "title": "Tehri Dam",
    "angle": "The tallest dam in India, at nearly three times its original cost",
    "facts": [
        {"claim": "The cost went from Rs 2,963.66 crore in March 1994 to an approved "
                  "Rs 8,392.45 crore in 2010.", "value": "8,392.45", "unit": "crore rupees",
         "sources": [{"url": "https://example.org/a", "publisher": "A"},
                     {"url": "https://example.org/b", "publisher": "B"}]},
        {"claim": "At 260.5 metres it is the tallest dam in India.", "value": "260.5",
         "unit": "metres",
         "sources": [{"url": "https://example.org/c", "publisher": "C"},
                     {"url": "https://example.org/d", "publisher": "D"}]},
    ],
    "photos": [{"file": "x.jpg", "commons_page": "https://commons.wikimedia.org/wiki/File:X.jpg",
                "author": "A", "licence": "CC BY 4.0"}],
    "music": {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"},
}

CASES = []


def main():
    bad = 0

    def case(name, got, want):
        nonlocal bad
        ok = got == want
        print(("ok   " if ok else "FAIL ") + name)
        if not ok:
            print("     got %r, wanted %r" % (got, want))
            bad += 1

    case("a grouped decimal is one figure",
         T._numbers("Rs 2,963.66 crore"), {"2963.66"})
    problem, _ = T.check("Tehri Dam", SEED["angle"], SEED)
    case("an angle without the cost is refused for the real figure, not its tail",
         problem, "the angle does not carry the toll of 2,963.66")
    problem2, _ = T.check("Tehri Dam", "The tallest dam in India, at nearly three times its original "
                                       "Rs 2,963.66 crore", SEED)
    case("an angle carrying the real figure is not refused on the toll",
         (problem2 or "").startswith("the angle does not carry the toll"), False)
    # The owner's 29 Dec 2026 call: the title carries the search phrase word for word, names
    # included, while the narration stays nameless. A title that drops the phrase is refused.
    phrase_seed = dict(SEED, search_phrase="vande bharat train")
    got, _ = T.check("Vande Bharat Train: why it cannot run at full speed", SEED["angle"], phrase_seed)
    case("a title carrying the search phrase is not refused for it",
         (got or "").startswith("the title does not carry the search phrase"), False)
    got2, _ = T.check("The train that cannot run at full speed", SEED["angle"], phrase_seed)
    case("a title that drops the search phrase is refused",
         bool(got2) and "search phrase" in got2, True)

    print("TITLE GATE SELFTEST: " + ("PASS" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
