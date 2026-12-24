"""The opening shape of a seed: the small cause and the large consequence, in one sentence.

A seed carries one sentence (its `angle`) that briefs the writer, and a title that has to make
someone stop scrolling. Both are built from the two sourced ends of the change, and neither may
invent a word the sources do not carry. What changed on 24 Dec 2026: the angle now states the cause
and the consequence as a person would say them, and the title leads with the consequence instead of
opening on a date.

The shapes live in content/fuel/hooks.json and are taken in turn, so the seeds do not all open the
same way.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "content", "fuel", "hooks.json")

DATE_LEAD = re.compile(
    r"^(?:in|by|on|during|after|before|from|since|until|as of|around|at)\s+"
    r"(?:the\s+)?(?:year\s+)?(?:\d{1,2}\s+\w+\s+)?\d{4}[,\s]+", re.I)
TAIL = {"was", "were", "is", "are", "the", "a", "an", "and", "that", "which", "of", "to", "in",
        "by", "for", "with", "as", "at", "on", "from", "but", "or", "when", "while", "its", "his",
        "her", "their", "it"}
WEAK_HEAD = re.compile(r"^(it|this|that|these|those|there|they|he|she)\b", re.I)


def load():
    try:
        with open(HOOKS, encoding="utf-8") as f:
            return json.load(f).get("shapes") or []
    except (OSError, ValueError):
        return []


def say(claim, limit=120):
    """A clause a person could say out loud, cut only at a clause boundary the source supports.

    Leading date phrases are dropped (the year is carried separately), parentheticals go, and the
    cut is made at a comma rather than mid-phrase. No words are added.
    """
    s = re.sub(r"\([^)]*\)", "", claim or "")
    s = DATE_LEAD.sub("", s.strip())
    s = s.split(";")[0]
    s = re.sub(r"\s+", " ", s).strip().rstrip(".")
    if len(s) > limit:
        cut = s[:limit]
        s = cut[:cut.rfind(",")] if "," in cut else cut.rsplit(" ", 1)[0]
    words = s.split()
    while words and words[-1].lower().strip(",") in TAIL:
        words.pop()
    s = " ".join(words).rstrip(",;:")
    return s


def cap(text):
    return text[:1].upper() + text[1:] if text else text


def low(text):
    if not text:
        return text
    first = text.split()[0]
    if re.match(r"^[A-Z][a-z]", first) or first.isupper():   # a name stays a name
        return text
    return text[:1].lower() + text[1:]


def head(claim, limit=46):
    """The consequence as a short title head: the clause up to its first comma, no filler opening."""
    s = say(claim, limit + 20)
    if WEAK_HEAD.match(s):
        s = re.sub(r"^\w+\s+", "", s)
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0]
    return s


def render(shape, before, after, y0, y1):
    """The angle: the small cause and the large consequence in one sentence."""
    cause, effect = say(before), say(after)
    years = y1 - y0
    template = shape.get("template") or "{cause}, and {effect}."
    if years <= 0:
        template = "{cause}, and {effect}."
    text = template.format(
        cause=cap(low(cause)), effect=low(effect), before=cause, after=effect,
        y0=y0, y1=y1, years=years)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    if text and text[0].islower():
        text = cap(text)
    return text


def pick(state):
    """(index, shape) for this seed, advancing the rotation."""
    shapes = load()
    if not shapes:
        return 0, {"id": "cause-and-effect", "template": "{cause}, and {effect}."}
    index = int((state or {}).get("hook_index") or 0) % len(shapes)
    return index, shapes[index]


WEAK_EFFECT = re.compile(r"\b(was used|were used|was reported|were reported|was held|were held|"
                         r"it was|was made|were made|is used|are used)\b", re.I)


DEATH_CLAUSE = re.compile(r"[^,;]*\b(killed|died|dead|deaths|perished|victims?)\b[^,;]*", re.I)
HURT_CLAUSE = re.compile(r"[^,;]*\b(injured|wounded|hurt|poisoned|blinded)\b[^,;]*", re.I)


def toll_clause(claim):
    """The clause of a consequence that carries the human cost, without the rest of the sentence."""
    for pattern in (DEATH_CLAUSE, HURT_CLAUSE):
        m = pattern.search(claim or "")
        if m:
            return m.group(0).strip(" .;,")
    return ""


def title(subject, before, after):
    """Lead with the consequence, keep it under 90 characters, keep the series suffix."""
    subject = (subject or "").split("(")[0].strip().rstrip(":") or "A small cause"
    suffix = " | Bharat Unfolded #Shorts"
    room = max(20, 90 - len(suffix) - 2)
    toll = toll_clause(after)
    if toll and len(toll.split()) >= 3:
        text = "%s: %s" % (cap(toll), subject)
        if len(text) > room:
            text = text[:room].rsplit(" ", 1)[0]
        return text + suffix
    effect = head(after, room - min(len(subject), 22) - 2)
    if len(effect.split()) < 3 or WEAK_EFFECT.search(after or ""):
        effect = head(before, room - min(len(subject), 22) - 2)
    effect = cap(effect)
    text = "%s: %s" % (effect, subject)
    if len(text) > room:
        text = text[:room].rsplit(" ", 1)[0]
    return text + suffix
