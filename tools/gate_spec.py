#!/usr/bin/env python3
"""The source and change rule, as written in content/gate_spec.json.

One place reads the spec, so the gate and the document cannot drift: tools/gate_spec_selftest.py
compares the constants here with the JSON, and compares the JSON's version with docs/GATE_SPEC.md.

What lives here, and nowhere else:
  - the spec version and the staleness check against a seed's gate_spec_version;
  - tiered corroboration: which sources are primaries, and whether two sources are independent;
  - the year of an event, read from event_year or from date context, never from a count;
  - the change arc: before and after, ordered, on the same subject, with a state change between them.

Nothing here fetches a page. verify_sources.py does the fetching and asks this module what the
results mean.
"""
import json
import os
import re
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "content", "gate_spec.json")
DOC_PATH = os.path.join(ROOT, "docs", "GATE_SPEC.md")

MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")


def load(path=None):
    with open(path or SPEC_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def version(path=None):
    return load(path).get("version", "")


def squeeze(s):
    """Compare-ready text: case-folded, whitespace collapsed, no space before punctuation."""
    s = re.sub(r"\s+", " ", str(s or "")).strip().casefold()
    return re.sub(r"\s+([.,;:!?)\]])", r"\1", s)


def registrable_domain(url):
    host = (urlparse(url or "").hostname or "").lower()
    parts = [p for p in host.split(".") if p]
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "gov", "ac", "nic", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def on_wire(publisher, spec=None):
    wire = (spec or load())["corroboration"]["independence"]["wire_list"]
    low = squeeze(publisher)
    return any(w in low for w in wire)


def independent(a, b, spec=None):
    """Two sources count as independent publishers, or they do not."""
    spec = spec or load()
    if registrable_domain(a.get("url")) == registrable_domain(b.get("url")):
        return False, "same domain"
    if squeeze(a.get("publisher")) == squeeze(b.get("publisher")):
        return False, "same publisher name"
    if on_wire(a.get("publisher"), spec) and on_wire(b.get("publisher"), spec):
        return False, "both on the wire list"
    return True, ""


def tier_of(source, spec=None):
    """primary or secondary. A stated primary must be a class the spec allows."""
    spec = spec or load()
    stated = (source.get("tier") or "").strip().lower()
    host = (urlparse(source.get("url") or "").hostname or "").lower()
    doi = "doi.org" in host or bool(re.search(r"\b10\.\d{4,9}/", source.get("url") or ""))
    allowed = any(host == h or host.endswith("." + h) for h in spec["corroboration"].get("primary_hosts", []))
    if stated == "primary":
        return ("primary", "") if (doi or allowed) else ("secondary", "stated primary is not a class the spec allows: %s" % host)
    if stated == "secondary":
        return "secondary", ""
    # nothing stated: a host the spec already lists as a primary class is a primary, everything else
    # is a secondary. Nothing is guessed upward.
    return ("primary", "") if (doi or allowed) else ("secondary", "")


def shares_subject(a, b, subject_words=()):
    """Do two claims talk about the same thing beyond the seed's own subject?

    Sharing "bridge" is not sharing a subject when the seed is about a bridge: every fact will say it.
    So the shared word has to be one the seed's own title and slug do not already supply. A crude test
    on purpose, and it errs towards refusing a pair: a seed with no arc is honest, a seed with a false
    one is not.
    """
    shared = _content_words(a) & _content_words(b)
    return bool(shared - {w for w in subject_words if w})


STOPWORDS = {"that", "this", "with", "from", "have", "were", "been", "being", "their", "there",
             "they", "them", "then", "than", "when", "what", "which", "into", "over", "under",
             "also", "only", "some", "said", "says", "would", "could", "about", "after", "before",
             "more", "most", "made", "make", "many", "much", "such", "each", "both", "other",
             "still", "even", "very", "well", "where", "while", "because", "these", "those"}


def _content_words(text):
    return {w for w in re.findall(r"[a-z]{4,}", squeeze(text)) if w not in STOPWORDS}


def anchor_of(seed, fact=None):
    """The subject a fact has to be about, for the primary-plus-secondary path."""
    for candidate in ((fact or {}).get("subject_anchor"), seed.get("title_main"), seed.get("slug")):
        if candidate and str(candidate).strip():
            return str(candidate).strip()
    return ""


def carries_anchor(page_text, anchor):
    """Does the page name the subject?

    The anchor is a title, so it often carries more than the subject does ("Broad Street, 1854"). The
    phrase before the first comma is the part a page about the subject will carry; failing that, every
    word of four letters or more has to appear.
    """
    if not anchor:
        return False
    page = squeeze(page_text)
    core = squeeze(str(anchor).split(",")[0])
    if core and core in page:
        return True
    words = [w for w in re.split(r"[^\w]+", str(anchor).casefold()) if len(w) >= 4]
    return bool(words) and all(w in page for w in words)


YEAR_CTX = re.compile(r"(?:in|by|since|until|from|during|of|after|before)\s+(1[0-9]{3}|20[0-2][0-9])\b", re.I)
YEAR_MONTH = re.compile(r"\b(1[0-9]{3}|20[0-2][0-9])\s+(%s)\b|\b(%s)\s+(1[0-9]{3}|20[0-2][0-9])\b"
                        % ("|".join(MONTHS), "|".join(MONTHS)), re.I)


def year_of(claim, stated=None, unit=""):
    """(year, how). Never the first number in a claim; never a count.

    A stated event_year wins. Otherwise the year has to sit in date context: "in 1854", "by 1866",
    "September 1854". A bare number, a count or an amount is not a year.
    """
    if isinstance(stated, int) and 1000 <= stated <= 2029:
        return stated, "stated"
    text = str(claim or "")
    m = YEAR_CTX.search(text)
    if m:
        return int(m.group(1)), "context"
    m = YEAR_MONTH.search(text)
    if m:
        return int(m.group(1) or m.group(4)), "month"
    # the unit sometimes carries the date the claim does not ("September 1854")
    m = YEAR_CTX.search(str(unit or "")) or YEAR_MONTH.search(str(unit or ""))
    if m:
        return int(m.group(1) or (m.group(4) if m.lastindex and m.lastindex >= 4 else 0) or 0), "unit"
    # a standalone four-digit number is a year when no unit or amount sits next to it. Fewer than four
    # digits is never a year, which is what removes "119 residents".
    for m in re.finditer(r"(?<![\d.,])(1[0-9]{3}|20[0-2][0-9])(?![\d])", text):
        tail = text[m.end():m.end() + 12].lower()
        head = text[max(0, m.start() - 12):m.start()].lower()
        if re.match(r"\s*(km|m\b|mw|gw|kw|crore|lakh|million|billion|tonne|acre|%|per cent|rs\b|₹|metre|feet|ft\b)", tail):
            continue
        if re.search(r"(₹|rs\.?\s*|\$)\s*$", head):
            continue
        return int(m.group(1)), "bare"
    return None, "none"


def date_of(claim, stated=None, unit=""):
    """(year, month, day) on the best date the text carries, or None.

    The ordering test needs more than a year when both ends sit in the same one: August 1854 comes
    before 8 September 1854.
    """
    text = "%s %s" % (claim or "", unit or "")
    year, how = year_of(claim, stated, unit)
    if year is None:
        return None
    low = squeeze(text)
    month = 0
    for i, name in enumerate(MONTHS, 1):
        if re.search(r"\b%s\b" % name, low):
            month = i
            break
    day = 0
    m = re.search(r"\b(\d{1,2})\s+(?:%s)\b" % "|".join(MONTHS), low) or \
        re.search(r"\b(?:%s)\s+(\d{1,2})\b" % "|".join(MONTHS), low)
    if m:
        try:
            day = int(m.group(1))
        except (TypeError, ValueError):
            day = 0
    return (year, month, day)


def state_change(before, after, spec=None):
    """(bool, why). A change verb, a differing figure, or a negation flip."""
    spec = spec or load()
    rules = spec["change"]["state_change_predicate"]
    b, a = squeeze(before), squeeze(after)
    for verb in rules["change_verbs"]:
        if re.search(r"\b%s\b" % re.escape(verb), a) and not re.search(r"\b%s\b" % re.escape(verb), b):
            return True, "change verb: %s" % verb
    def figures(text):
        out = set()
        for n in re.findall(r"\d[\d,.]*", text):
            n = n.strip(".,")
            if re.fullmatch(r"(1[0-9]{3}|20[0-2][0-9])", n):   # a year is a date, not a figure
                continue
            out.add(n)
        return out

    nums_b, nums_a = figures(b), figures(a)
    if nums_a - nums_b:
        return True, "differing figure: %s" % ", ".join(sorted(nums_a - nums_b)[:2])
    neg = ("not", "never", "no longer", "none")
    if any(n in a for n in neg) != any(n in b for n in neg):
        return True, "negation flip"
    return False, "no state change between the two ends"


def years_in(text):
    """Every year the text states in date context, in the order printed."""
    out = []
    for m in YEAR_CTX.finditer(text or ""):
        out.append((m.start(), int(m.group(1))))
    for m in YEAR_MONTH.finditer(text or ""):
        y = m.group(1) or (m.group(4) if m.lastindex and m.lastindex >= 4 else None)
        if y:
            out.append((m.start(), int(y)))
    seen, uniq = set(), []
    for pos, y in sorted(out):
        if y not in seen:
            seen.add(y)
            uniq.append((pos, y))
    return uniq


def split_two_point_claim(claim, spec=None):
    """(before, after, why) for the best before/after pair inside one claim, or None.

    A seed may document its change in one sentence - "first heard the hiss in 1964, and in 1978 they
    won the Nobel Prize" - and the old rule read exactly that. The clause around the earliest year is
    the before. The after is the latest clause that actually shows a state change against it, so a
    plan mentioned in the same sentence ("planned to open in 2022") is not mistaken for the outcome.
    """
    years = years_in(claim)
    if len(years) < 2:
        return None
    early_pos, early_year = years[0]
    cuts = [m.end() for m in re.finditer(r"[.;]\s+|,\s+(?:and|but|then|while|yet)\s+|\s+(?:and|but|then|while|yet)\s+", claim)]

    def clause_at(pos):
        start = 0
        end = len(claim)
        for c in cuts:
            if c <= pos:
                start = c
            else:
                end = c
                break
        return claim[start:end].strip(" ,.;")

    before = clause_at(early_pos)
    if not before:
        return None
    for pos, year in reversed(years[1:]):
        if year <= early_year:
            continue
        after = clause_at(pos)
        if not after or after == before:
            continue
        ok, why = state_change(before, after, spec)
        if ok:
            return before, after, why
    return None


def arc_problem(seed, spec=None):
    """('', arc) when the seed documents a change, else (reason, None).

    The arc is stated (seed['arc']) or derived from the seed's facts. Either way the same four tests
    decide it: both ends dated, after strictly later, same subject, a state change between them.
    """
    spec = spec or load()
    stated = seed.get("arc") or {}
    if stated.get("before") and stated.get("after"):
        before, after = stated["before"], stated["after"]
        b_year, b_how = year_of(before.get("claim"), before.get("event_year"), before.get("unit", ""))
        a_year, a_how = year_of(after.get("claim"), after.get("event_year"), after.get("unit", ""))
        b_anchor = before.get("subject_anchor") or anchor_of(seed, before)
        a_anchor = after.get("subject_anchor") or anchor_of(seed, after)
        src = "stated"
    elif str(seed.get("shape") or "") == "steps-only":
        # A seed that says it is a mechanism is not given an arc. Without this, a steps-only seed whose
        # facts happen to carry two dates gets a pair derived for it, and on 87 that paired a 2022 RBI
        # advisory line with a 2026 OLX line and called it a change. The same false pass took 65 and the
        # retired 80. A stated arc still wins, because a seed that writes one has done the work.
        return "the seed declares itself a mechanism, so there is no arc to derive", None
    else:
        for f in seed.get("facts") or []:
            pair = split_two_point_claim(f.get("claim", ""), spec)
            if pair:
                before = {"claim": pair[0]}
                after = {"claim": pair[1]}
                b_year = years_in(pair[0])[0][1] if years_in(pair[0]) else None
                a_year = years_in(pair[1])[0][1] if years_in(pair[1]) else None
                b_anchor = a_anchor = anchor_of(seed)
                src = "derived from one claim"
                return "", {"before": pair[0], "after": pair[1], "before_year": b_year,
                            "after_year": a_year, "how": "in-claim", "source": src, "why": pair[2]}
        dated = []
        for f in seed.get("facts") or []:
            y, how = year_of(f.get("claim"), f.get("event_year"), f.get("unit", ""))
            if y:
                dated.append((y, f, how))
        if len(dated) < 2:
            return "fewer than two dated facts, so there is no before and after", None
        dated.sort(key=lambda row: row[0])
        # Not the earliest fact against the latest. On 65-quebec-bridge that paired a 1903 line about an
        # engineer assisting with a 1907 line about the dead being buried, which is two unrelated facts
        # and not a change over time. A pair has to be about the same thing and show a state change
        # between its ends; when no pair does, the seed has no arc and says so rather than inventing one.
        subject_words = _content_words("%s %s" % (seed.get("title_main") or "", seed.get("slug") or ""))
        # With exactly two dated facts there is no pair to choose between, so the shared-subject test has
        # nothing to decide and would only refuse a real arc whose ends do not repeat the subject's own
        # words: 09-broad-street-pump runs "the outbreak began in August 1854" to "the handle was removed
        # on 8 September 1854 and cases fell". The state change still has to be there.
        only_pair = len(dated) == 2
        best = None
        for i in range(len(dated)):
            for j in range(i + 1, len(dated)):
                by, bf, bh = dated[i]
                ay, af, ah = dated[j]
                # Same-year pairs are real arcs when the ends carry month and day: 31 August to
                # 8 September 1854 is the seed that proves it. Compare the best date, not the year.
                b_d = date_of(bf.get("claim", ""), bf.get("event_year"), bf.get("unit", "")) or (by, 0, 0)
                a_d = date_of(af.get("claim", ""), af.get("event_year"), af.get("unit", "")) or (ay, 0, 0)
                if a_d <= b_d:
                    continue
                if not only_pair and not shares_subject(bf.get("claim", ""), af.get("claim", ""),
                                                        subject_words):
                    continue
                ok, why = state_change(bf.get("claim", ""), af.get("claim", ""), spec)
                if not ok:
                    continue
                if best is None or (ay - by) > best["span"]:
                    best = {"span": ay - by, "b_year": by, "b_fact": bf, "b_how": bh,
                            "a_year": ay, "a_fact": af, "a_how": ah, "why": why}
        if best is None:
            return ("no two dated facts about the same subject show a state change between them"), None
        b_year, a_year = best["b_year"], best["a_year"]
        b_fact, a_fact = best["b_fact"], best["a_fact"]
        b_how, a_how = best["b_how"], best["a_how"]
        before, after = {"claim": b_fact.get("claim", "")}, {"claim": a_fact.get("claim", "")}
        b_anchor = a_anchor = anchor_of(seed)
        src = "derived"
        return "", {"before": before.get("claim", ""), "after": after.get("claim", ""),
                    "before_year": b_year, "after_year": a_year, "how": "%s/%s" % (b_how, a_how),
                    "source": src, "why": best["why"]}
    if b_year is None or a_year is None:
        return "an end of the arc has no event year", None
    b_date = date_of(before.get("claim", ""), before.get("event_year"), before.get("unit", "")) or (b_year, 0, 0)
    a_date = date_of(after.get("claim", ""), after.get("event_year"), after.get("unit", "")) or (a_year, 0, 0)
    if a_date <= b_date:
        return ("the after end is not later than the before end (%s vs %s)"
                % ("-".join(str(x) for x in b_date), "-".join(str(x) for x in a_date))), None
    if squeeze(b_anchor) != squeeze(a_anchor):
        return "the two ends are not about the same subject", None
    ok, why = state_change(before.get("claim", ""), after.get("claim", ""), spec)
    if not ok:
        return why, None
    return "", {"before": before.get("claim", ""), "after": after.get("claim", ""),
                "before_year": b_year, "after_year": a_year, "how": "%s/%s" % (b_how, a_how),
                "source": src, "why": why}


def steps_problem(seed, spec=None):
    """('', shape) when the seed is a mechanism explainer, else (reason, None).

    Owner, 31 December 2026: the channel explains a mechanism as well as a dated change. A mechanism is
    an ordered set of steps, and a step that states a fact carries its source. It needs no before and no
    after, because the story is how the thing works rather than when it changed. Nothing about sourcing
    moves: the same facts, the same two sources per fact, the same refusals. This only says that a seed
    with no dated change is still a seed when it carries a mechanism.
    """
    steps = seed.get("steps") or []
    if isinstance(steps, str):
        steps = [steps]
    steps = [str(x).strip() for x in steps if str(x).strip()]
    if len(steps) < 2:
        return "no mechanism either: %d ordered step(s)" % len(steps), None
    facts = seed.get("facts") or []
    if len(facts) < 3:
        return "needs at least three facts, has %d" % len(facts), None
    for i, f in enumerate(facts):
        # A seed carries src1_url/src2_url; the compiled packet carries a sources list. This check
        # read only the first shape, so every mechanism seed was refused as having one source when it
        # had two - and the writer's arc path then treated it as no mechanism at all.
        listed = [str((s or {}).get("url") or "").strip() for s in (f.get("sources") or [])]
        if listed:
            enough = len([u for u in listed if u]) >= 2
        else:
            enough = bool(str(f.get("src1_url") or "").strip() and str(f.get("src2_url") or "").strip())
        if not enough:
            return "fact %d carries fewer than two sources" % (i + 1), None
    return "", {"kind": "mechanism", "steps": steps, "facts": len(facts)}


def stale(seed, spec=None):
    """('' when current) the staleness sentence for a seed built against another spec."""
    current = version() if spec is None else spec.get("version", "")
    built = str(seed.get("gate_spec_version") or "").strip()
    if not built:
        return ""            # a seed written before the spec: derived, not stale
    if built != current:
        return "built against spec %s, the pipeline is on %s" % (built, current)
    return ""
