#!/usr/bin/env python3
"""The trend input: a timing signal and a craft signal, free sources only.

The owner's standing mandate, 26 Dec 2026: research regularly what people like and what is trending,
update the prompts and tools accordingly, views are the goal. Two things come out of that and only
two, because a series is not a news feed:

  * Timing. Google Trends India, weekly, for subjects already on our shelf that are spiking. A spiking
    subject moves up the queue. It never enters the series on its own, and it never passes a gate it
    would otherwise fail: content/trends.json can reorder the proposed rows and nothing else.
  * Craft. Which opening pattern is working. The scan rotates content/hook_patterns.json and the
    writer prompt takes the pattern at the top.

What is refused outright, because it would break the series: cricket, weather, and celebrity or film
news. Politics is refused too, on the owner's standing rule that no political figure appears in a
video. Those terms are still written to trends.json under "denied", so the refusal is visible and
auditable rather than silent.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRENDS = os.path.join(ROOT, "content", "trends.json")
PATTERNS = os.path.join(ROOT, "content", "hook_patterns.json")

# A subject match, never a category match: "kolkata metro" is our subject, "metro" alone is a
# category and would match half the shelf.
DENY = {
    "cricket": re.compile(r"\b(ipl|cricket|cricketer|wicket|t20|test match|odi|bcci|rcb|mi|csk|kkr)\b", re.I),
    "weather": re.compile(r"\b(rain|rains|rainfall|cyclone|storm|monsoon|heatwave|heat wave|fog|cold wave|"
                          r"temperature|weather|flood|floods|landslide)\b", re.I),
    "celebrity": re.compile(r"\b(actor|actress|film|movie|movies|bollywood|tollywood|kollywood|box office|"
                            r"trailer|teaser|song|singer|serial|web series|celebrity|wedding|divorce)\b", re.I),
    "politics": re.compile(r"\b(election|elections|minister|chief minister|mla|mp|parliament|party|bjp|"
                           r"congress|aap|dmk|aiadmk|tmc|modi|rahul|kejriwal|stalin|mamata)\b", re.I),
}
STOP = {"the", "a", "an", "of", "and", "in", "on", "at", "to", "for", "is", "was", "its", "this",
        "that", "with", "from", "by", "how", "why", "new", "india", "indian", "shorts", "bharat",
        "unfolded", "s", "first", "now"}


def _words(text):
    return {w for w in re.split(r"[^a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in STOP}


def _slug_words(ep):
    return _words(os.path.basename(ep.get("dir", "")) + " " + (ep.get("title") or ""))


def denied(term):
    """The reason this term may not enter the series, or None."""
    for name, rx in DENY.items():
        if rx.search(term or ""):
            return name
    return None


def load(path=TRENDS):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh) or {}
    except (OSError, ValueError):
        return {}


def boost(ep, data=None):
    """How far a spiking subject moves this row up. Zero is the normal case.

    It is a tie-break, not a score: a matched subject sorts above an unmatched one and nothing more.
    Two matched rows are ordered by their term's traffic, so the bigger spike goes first.
    """
    data = load() if data is None else data
    words = _slug_words(ep)
    best = 0
    for item in data.get("matched") or []:
        term_words = _words(item.get("term", ""))
        if not term_words:
            continue
        if term_words <= words or len(term_words & words) >= max(1, len(term_words) - 1):
            best = max(best, int(item.get("traffic") or 0))
    return best


def order(rows):
    """Proposed rows, spiking subjects first, queue order otherwise."""
    data = load()
    if not data.get("matched"):
        return rows
    return sorted(rows, key=lambda e: -boost(e, data))


def pattern():
    """The opening pattern the scan says is working, or empty when there is none."""
    try:
        with open(PATTERNS, encoding="utf-8") as fh:
            data = json.load(fh) or {}
    except (OSError, ValueError):
        return ""
    patterns = data.get("patterns") or []
    if not patterns:
        return ""
    top = data.get("current") or 0
    item = patterns[top % len(patterns)]
    return str(item.get("shape", "")).strip()
