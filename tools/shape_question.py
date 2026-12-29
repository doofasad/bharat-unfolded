#!/usr/bin/env python3
"""The channel's shape, after 29 Dec 2026: a question about the world with a surprising answer.

The chief of staff's call, made on the channel's own numbers: the three uploads that worked were
"why don't we eat hippos", "try to tickle yourself" and a fishing trap. Not one is a disaster. The
tank had spent a month learning to write collapses, and collapses are what the channel is worst at.

So a subject no longer has to be a disaster, a collapse or a failure. It has to be a question whose
answer is genuinely surprising and can be said in one sentence. A thing being held back by something
invisible is a perfectly good story.

What this checks, and nothing else:

  a question    the subject poses one. It comes from the search phrase the episode is built on.
  an answer     one sentence that answers it, specific enough to be wrong: it carries a figure, a
                named constraint, or a named mechanism. "It is very fast" is not an answer.
  surprise      the answer is not the thing's own description. If the answer merely says what the
                subject is, there was no question worth asking.
  a before      the article documents what was true before, so there is a change to show.

Nothing here judges taste, and nothing here loosens the fact rules: every claim still needs two
publishers, and the licence rule is untouched. This decides shape only.

Usage: python3 tools/shape_question.py --selftest
"""
import re, sys

SPECIFIC = re.compile(r"(\d[\d,.]*\s*(?:km|kph|kmph|km/h|metres?|m\b|feet|ft|tonnes?|years?|"
                      r"crore|lakh|million|percent|%|times|hours?|minutes?|seconds?|"
                      r"people|persons|villagers|workers|families|homes|killed|died|injured|lives))|"
                      r"\b(because|so that|which means|is limited|is capped|only|cannot|"
                      r"no longer|instead of)\b", re.I)
OBVIOUS = re.compile(r"^(it is|they are|this is)\s+\w+\s*\.?$", re.I)


def _claim(fact):
    return str((fact or {}).get("claim") or "").strip()


def check(subject, phrase, facts):
    """(ok, why, answer) for the question shape."""
    facts = [f for f in (facts or []) if _claim(f)]
    if not phrase:
        return False, "no search phrase, so there is no question the episode is built on", ""
    if not facts:
        return False, "no facts to answer with", ""
    # the answer: the most specific claim, preferring one that is corroborated and dated
    ranked = sorted(facts, key=lambda f: (bool(SPECIFIC.search(_claim(f))),
                                          bool(f.get("corroborated", True)),
                                          int(f.get("year") or 0)), reverse=True)
    answer = _claim(ranked[0])
    if not SPECIFIC.search(answer):
        return False, ("no answer specific enough to be wrong: every claim reads as description "
                       "rather than a fact that could be checked"), ""
    if OBVIOUS.match(answer):
        return False, "the answer restates what the subject is", ""
    if len(answer.split()) > 40:
        return False, "the answer does not fit in one sentence", answer
    before = [f for f in facts if f.get("before") or (f.get("year") and f.get("year") < (ranked[0].get("year") or 9999))]
    if not before:
        return False, "no documented before-state, so there is no change to show", answer
    return True, "question shape: %r, answered by %r" % (phrase, answer[:70]), answer


def selftest():
    vande = [
        {"claim": "The Vande Bharat Express was built to run at 180 km/h.", "year": 2019,
         "corroborated": True, "before": True},
        {"claim": "Most of the network it runs on is limited to 130 km/h by its curves and turnouts.",
         "year": 2026, "corroborated": True},
    ]
    ok, why, answer = check("Vande Bharat Express", "vande bharat train", vande)
    assert ok, why
    assert "130 km/h" in answer, answer

    flat = [{"claim": "It is a train in India.", "year": 2020, "corroborated": True, "before": True}]
    assert not check("a train", "vande bharat train", flat)[0], "a description is not an answer"

    obvious = [{"claim": "It is a train.", "year": 2020, "corroborated": True, "before": True}]
    assert not check("a train", "vande bharat train", obvious)[0]

    no_phrase = [{"claim": "It runs at 130 km/h because of the curves.", "year": 2026, "before": True}]
    assert not check("x", "", no_phrase)[0], "no phrase means no question"

    no_before = [{"claim": "It is limited to 130 km/h by the curves.", "year": 2026}]
    assert not check("x", "x train", no_before)[0], "no before-state means no change to show"

    # a disaster still passes: this shape is wider, not a replacement
    disaster = [
        {"claim": "The tip had been tipped over the spring for years.", "year": 1965, "before": True},
        {"claim": "The slide killed 144 people, most of them children in the school.", "year": 1966,
         "corroborated": True},
    ]
    assert check("Aberfan", "aberdam disaster", disaster)[0], "a disaster still fits the new shape"
    print("question shape selftest: a specific answer passes, a description does not, no phrase or "
          "no before-state refuses, and a disaster still fits")
    return 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else (print(__doc__) or 2))
