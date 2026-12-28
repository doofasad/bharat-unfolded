"""Does a photograph belong on the hook line?

The frame gate on 28 Dec 2026 passed a turbine hall under "He sat by the river and
fasted": it scores the frame, not whether the frame is the line. A true picture in the
wrong place reads as a false one, so the hook frame has to come from a photograph whose
own description carries the key noun of line 1.

Nothing here is a model call. The description is the subject text already carried per
photo (the Commons title, which is what the subject check reads), and the comparison is
word overlap against the nouns of line 1.
"""
import re

STOP = set("""a an the and or but of in on at to for with by from into over under after before
he she they it his her their him them i we my our you your is was were are be been being
had has have do does did not no so that this these those there here then than as if when
while who whom what which whose why how all any both each few more most other some such
only own same very can will just sat sit sitting stood stand standing went go goes gone
came come comes came took take takes took put puts put made make makes said says""".split())


# A photograph's Commons title is a caption, not a description: it says "lake" where a line says
# "water", and "power house" where a line says "power". These are the plain equivalences the
# comparison needs so a true picture is not rejected for using a different true word.
SYNONYM = {
    "water": {"lake", "river", "reservoir", "water", "flood", "under"},
    "lake": {"lake", "reservoir", "water", "river"},
    "river": {"river", "lake", "water", "reservoir"},
    "reservoir": {"reservoir", "lake", "water", "river"},
    "town": {"town", "village", "villages"},
    "tehri": {"tehri"},
    "dam": {"dam", "tehri"},
    "power": {"power", "house", "turbine", "plant"},
    "electricity": {"power", "house", "plant"},
    "built": {"dam", "power", "house", "plant"},
    "families": {"town", "village", "villages"},
    "homes": {"town", "village", "villages"},
}


def words(text):
    return [w for w in re.findall(r"[a-z]+", (text or "").lower()) if w not in STOP and len(w) > 2]


def score(line, subject):
    """How many of the line's nouns the photo's description carries, synonyms included."""
    have = set(words(subject))
    hit = 0
    for w in set(words(line)):
        if w in have or (SYNONYM.get(w, set()) & have):
            hit += 1
    return hit


def best(line, photos):
    """(photo, score) for the photograph whose description best matches the line."""
    ranked = sorted(((score(line, p.get("subject") or p.get("file") or ""), i, p)
                     for i, p in enumerate(photos)), key=lambda r: (-r[0], r[1]))
    if not ranked:
        return None, 0
    return ranked[0][2], ranked[0][0]
