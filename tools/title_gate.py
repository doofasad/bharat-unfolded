#!/usr/bin/env python3
"""The writer owns the title and the angle; this is the gate on them.

Rules, in the order they are tested; the first failure is the reason returned.

1. Presence.      An empty title or angle.
2. Language.      Devanagari, or anything that is not ASCII once en/em dashes and curly quotes are
                  normalised. The channel is English only.
3. Title length.  title + " | Bharat Unfolded #Shorts" must fit 90 characters.
4. Angle shape.   One sentence, 220 characters or fewer.
5. Traceability.  Every number in the title and the angle must be in the seed: a fact's value, a
                  number in a fact's claim, a number in the arc's claims, or an arc year.
6. The cost.      If the arc's consequence carries a toll, the angle must carry that number; if it
                  carries an extent, the angle must carry the extent's leading figure; if it carries
                  neither, the consequence is refused.
7. Units.         A number followed by a unit the fact does not state is refused. The fuel side flagged
                  this as the hole in its prototype and left the vocabulary to the pipeline, which is
                  where the units are known.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_spec

SUFFIX = " | Bharat Unfolded #Shorts"
TITLE_MAX = 90
ANGLE_MAX = 220

UNITS = ("km", "kilometre", "kilometres", "meter", "metre", "metres", "m", "ft", "feet", "crore",
         "lakh", "million", "billion", "mw", "gw", "kw", "tonne", "tonnes", "acre", "acres",
         "per cent", "%", "year", "years", "day", "days", "hour", "hours", "second", "seconds",
         "sq km", "square kilometres", "people", "workers", "villagers", "residents", "families",
         "litres", "litre", "km/h", "kph", "degrees", "celsius", "rupees", "rs")

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _ascii(text):
    fixed = (text.replace("\u2014", "-").replace("\u2013", "-")
                 .replace("\u2018", "'").replace("\u2019", "'")
                 .replace("\u201c", '"').replace("\u201d", '"').replace("\u2026", "..."))
    return fixed, all(ord(c) < 128 for c in fixed)


def _numbers(text):
    return {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text or "")}


def known_numbers(seed):
    """Every number the seed itself carries."""
    out = set()
    for f in seed.get("facts") or []:
        out |= _numbers(str(f.get("value", "")))
        out |= _numbers(str(f.get("claim", "")))
        out |= _numbers(str(f.get("unit", "")))
    arc = seed.get("arc") or {}
    for end in ("before", "turning_point", "after"):
        part = arc.get(end) or {}
        out |= _numbers(str(part.get("claim", "")))
        for key in ("event_year",):
            if part.get(key):
                out.add(str(part[key]))
    for f in seed.get("facts") or []:
        if f.get("event_year"):
            out.add(str(f["event_year"]))
    return out


def _units_after(text):
    """[(number, unit)] for every number the text puts a unit straight after."""
    out = []
    low = (text or "").lower()
    for m in NUMBER.finditer(low):
        tail = low[m.end():m.end() + 24].strip()
        for unit in sorted(UNITS, key=len, reverse=True):
            if tail.startswith(unit):
                out.append((m.group(0).replace(",", ""), unit))
                break
    return out


def _fact_units(seed):
    """{number: set(units)} for the numbers the seed states.

    A fact carries one unit field and often more than one measurement: "138.68 metres in 2017, 56
    years later" states a height and an elapsed span. The unit field belongs to the number in it, and
    every other number takes the unit the claim itself puts after it. Without that, a title saying
    "56 years" was refused because the fact's unit field says metres - a false refusal, and the kind
    that would have blocked this subject every fire.
    """
    out = {}
    for f in seed.get("facts") or []:
        claim = str(f.get("claim", ""))
        unit = str(f.get("unit", "")).strip().lower()
        numbers = _numbers(str(f.get("value", ""))) | _numbers(claim) | _numbers(unit)
        for n in numbers:
            out.setdefault(n, set())
        if unit:
            # The unit field belongs to the fact's own measurement, not to every number the claim
            # mentions: a fact whose unit is "metres" also says "56 years later", and giving metres to
            # the 56 is how a correct title got refused.
            for n in (_numbers(unit) or _numbers(str(f.get("value", "")))):
                out[n].add(unit)
        for n, u in _units_after(claim):
            out.setdefault(n, set()).add(u)
    return out


def _where(seed, number, consequence):
    """Which fact the toll or extent came from, so a reading that reaches past the consequence sentence
    is on the record instead of silent. The owner asked for exactly this on 24 Dec 2026: keep the
    looser reading, but show which fact supplied the number. It must not widen further."""
    if number and number in _numbers(consequence):
        return "the consequence itself"
    for i, f in enumerate(seed.get("facts") or [], 1):
        if number in _numbers(str(f.get("claim", ""))):
            return "fact F%d" % i
    return "no fact (the consequence)"


def check(title, angle, seed):
    """(problem, detail) or (None, "") when the title and angle may be used."""
    title = (title or "").strip()
    angle = (angle or "").strip()
    if not title or not angle:
        return "the writer returned no title or no angle", ""

    for label, text in (("title", title), ("angle", angle)):
        if DEVANAGARI.search(text):
            return "%s carries Devanagari" % label, ""
        fixed, plain = _ascii(text)
        if not plain:
            return "%s is not ASCII" % label, fixed

    # The owner's call of 29 Dec 2026: the title carries the search phrase word for word, names
    # included, while the narration stays nameless. A title that drops the phrase is a title nobody
    # searches for, which is the whole point of starting from the phrase.
    phrase = (seed or {}).get("search_phrase") or ""
    if phrase:
        import search_phrase as SP
        if not SP.title_carries(title, phrase):
            return "the title does not carry the search phrase word for word: %r" % phrase, ""

    full = title if title.endswith(SUFFIX.strip()) else title + SUFFIX
    if len(full) > TITLE_MAX:
        return "the title runs past %d characters with the series suffix" % TITLE_MAX, full
    if re.search(r"[.!?]\s", angle):
        return "the angle is more than one sentence", ""
    if len(angle) > ANGLE_MAX:
        return "the angle runs past %d characters" % ANGLE_MAX, ""

    known = known_numbers(seed)
    for label, text in (("title", title), ("angle", angle)):
        for n in _numbers(text):
            if n not in known:
                return "%s says %s, which is in no fact in the seed" % (label, n), ""

    # the cost the consequence carries has to be the cost the angle says. A seed that states no arc
    # is read the same way the drafting gate reads it, so the two cannot disagree about which claim is
    # the consequence.
    arc = seed.get("arc") or {}
    if not arc:
        _problem, derived = gate_spec.arc_problem(seed)
        if derived:
            arc = {"before": {"claim": derived["before"]}, "after": {"claim": derived["after"]}}
    after = (arc.get("after") or {})
    consequence = str(after.get("claim", ""))
    # The toll or the extent may sit in the consequence sentence or in a fact behind it. A seed whose
    # consequence reads qualitatively ("work was stopped because the reservoir would displace
    # families") still carries its cost in a fact - the compensation ordered, the height cut - and
    # refusing the whole subject because the sentence is not numeric would throw away a good story.
    # What is required is that the angle carries the cost, and that the seed has one to carry.
    corpus = " ".join([consequence] + [str(f.get("claim", "")) for f in seed.get("facts") or []])
    # A figure is one number, decimal tail and all: "Rs 2,963.66 crore" is 2963.66 crore, and reading
    # its last group as a toll of 66 demands the angle carry a number no fact contains.
    toll = re.search(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(?:people|persons|workers|villagers|residents|families|died|killed|deaths|lakh|crore|million|rupees|rs\b)",
                     corpus, re.I)
    extent = re.search(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(?:km|kilometres|metres|feet|ft|storeys|square)", corpus, re.I)
    note = ""
    if toll:
        number = toll.group(1).replace(",", "")
        if number not in _numbers(angle):
            return "the angle does not carry the toll of %s" % toll.group(1), ""
        note = "the toll of %s came from %s" % (toll.group(1), _where(seed, number, consequence))
    elif extent:
        number = extent.group(1).replace(",", "").rstrip(".")
        if number not in _numbers(angle):
            return "the angle does not carry the extent (%s)" % extent.group(1), ""
        note = "the extent of %s came from %s" % (extent.group(1), _where(seed, number, consequence))
    elif consequence:
        return "the consequence carries neither a toll nor an extent", consequence

    # units: a number may not arrive with a unit the seed does not give it
    stated = _fact_units(seed)
    for label, text in (("title", title), ("angle", angle)):
        for number, unit in _units_after(text):
            units = stated.get(number)
            if units and unit not in units and not any(unit in u or u in unit for u in units):
                return "%s puts %s with %s, the fact says %s" % (
                    label, number, unit, ", ".join(sorted(units)) or "no unit"), ""
    return None, note


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    seed = json.load(open(sys.argv[1], encoding="utf-8"))
    title_path = os.path.join(sys.argv[2], "title.json")
    if not os.path.exists(title_path):
        print("TITLE GATE: nothing to check (no title.json)")
        return 0
    got = json.load(open(title_path, encoding="utf-8"))
    problem, detail = check(got.get("title"), got.get("angle"), seed)
    if problem:
        print("TITLE GATE: REFUSED - %s" % problem)
        return 1
    print("TITLE GATE: OK - %s" % got.get("title"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
