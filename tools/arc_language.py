#!/usr/bin/env python3
"""One rule, one place: `change_over_time.after` states what happened, as a sentence.

Found on 27 Dec 2026, reading a hooks carousel. When the after is written as a label for the outcome
- "A dam and a canal network carrying that water to those districts" - the title builder has no
sentence to read, so it improvises one, and the improvised sentence is where a title goes wrong. The
builder is not at fault; the field it was handed is.

The rule, from the owner: the after must state what happened, with the consequence as its first
clause. Not a noun phrase naming the outcome, and not a subordinate or "because" clause carrying the
consequence.

What this checks, without a parser:
  * at least six words, so a label cannot pass as a sentence
  * no "because", which is the shape that puts the consequence in the second clause
  * a finite verb: one of the common ones below, or an -ed word, or an auxiliary. A participle
    ("carrying", "naming") does not count, which is exactly how the labels read.
"""
import re

VERBS = (
    "was", "were", "is", "are", "has", "had", "have", "kept", "came", "went", "won", "grew",
    "took", "rose", "fell", "stopped", "started", "began", "became", "built", "bored", "opened",
    "closed", "died", "killed", "moved", "left", "reached", "turned", "carried", "sent",
    "returned", "ran", "made", "put", "sank", "flooded", "washed", "trained", "held", "lost",
    "gained", "sold", "bought", "paid", "cut", "dug", "laid", "found", "saw", "heard", "struck",
    "brought", "broke", "keeps", "goes", "comes", "wins", "grows", "takes", "rises", "falls",
    "stops", "starts", "begins", "becomes", "builds", "opens", "closes", "dies", "moves", "leaves",
)
_BECAUSE = re.compile(r"\bbecause\b", re.I)
_ED = re.compile(r"\b[a-z]{4,}ed\b", re.I)


def after_problem(text):
    """Why the after is not a sentence stating what happened, or None when it is one."""
    t = " ".join(str(text or "").split())
    if not t:
        return "the after is empty"
    words = t.split()
    if len(words) < 6:
        return "the after is %d words, a label rather than a sentence: %s" % (len(words), t)
    if _BECAUSE.search(t):
        return ("the after carries its consequence in a because clause, so the first clause is not "
                "what happened: %s" % t)
    low = " " + t.lower() + " "
    if not any(" %s " % v in low for v in VERBS) and not _ED.search(t):
        return ("the after names the outcome instead of stating it - no verb, so it reads as a "
                "label: %s" % t)
    return None
