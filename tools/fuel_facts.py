"""Turn an article into a fact pack: claims, each with the sources that carry it.

Two things changed here on 24 Dec 2026, on the owner's decision.

Corroboration is tiered. A fact clears when it has either
  (a) one authoritative primary source - a peer-reviewed paper or DOI, an official archive or
      government record, a court or parliament record, a museum or institutional record - plus one
      independent secondary source for context, or
  (b) two independent secondary publishers.
Independence is checked, not assumed: two pages from the same host, two pages that are the same
wire copy, or two pages carrying the same press release count once.

Years are read in context. An event year is taken only from a date phrase ("in 1919", "by 1911",
"the 1919 flood"), never from the first number in a sentence, so a quantity, a count or a street
number is never mistaken for a date. A quantity and an event year are two different fields.

Nothing here decides whether a fact is good enough for the channel: the stake rule is
tools/seed_from_sheet.py's own, imported rather than restated, and the live check is
tools/verify_sources.py's own, so this module cannot drift from the gates that run later.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seed_from_sheet as SFS          # noqa: E402  STAKE and ADMIN, the production rule
import verify_sources as VS            # noqa: E402  fetch/text_of/squeeze/needles

REF = re.compile(r"<ref[^>]*?/>|<ref[^>]*?>.*?</ref>", re.S)
TOKEN = re.compile(r"\u27e6R(\d+)\u27e7")
# A year in context: a date phrase, not a bare number that happens to have four digits.
EVENT_YEAR = re.compile(
    r"(?:\b(?:in|by|during|from|since|until|after|before|as of|around|circa|early|late|mid)\s+"
    r"(?:the\s+)?(?:year\s+)?(?P<a>1[5-9]\d\d|20\d\d)\b)"
    r"|(?:\b(?P<b>1[5-9]\d\d|20\d\d)\b\s*(?:saw|marked|brought|when|was|were|became|ended|began|started))"
    r"|(?:\b(?:january|february|march|april|may|june|july|august|september|october|november|december)"
    r"\s+(?P<c>1[5-9]\d\d|20\d\d)\b)", re.I)
QUANTITY = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(%|km/h|km|kg|mg|g|m|cm|mm|tonnes?|tons?|crore|lakh|"
                      r"million|billion|years?|days?|hours?|minutes?|seconds?|people|patients|workers|"
                      r"soldiers|farms?|degrees?|\u00b0C|\u00b0F|per cent)(?![A-Za-z])", re.I)
ANY_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
JUNK = re.compile(r"\{\{[^{}]*\}\}|\[\[(?:File|Image|Category):[^\]]*\]\]", re.S | re.I)
HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$", re.M)
MAX_CLAIM = 240

# An authoritative primary source: a record, not a retelling.
PRIMARY_HOST = re.compile(
    r"(^|\.)(gov|gov\.in|gov\.uk|gov\.au|gc\.ca|europa\.eu|un\.org|who\.int|worldbank\.org|"
    r"doi\.org|ncbi\.nlm\.nih\.gov|pubmed\.ncbi\.nlm\.nih\.gov|pmc\.ncbi\.nlm\.nih\.gov|"
    r"nature\.com|science\.org|sciencedirect\.com|springer\.com|link\.springer\.com|wiley\.com|"
    r"tandfonline\.com|sagepub\.com|academic\.oup\.com|cambridge\.org|jstor\.org|aps\.org|"
    r"acs\.org|ieee\.org|arxiv\.org|biorxiv\.org|royalsocietypublishing\.org|plos\.org|"
    r"loc\.gov|archives\.gov|si\.edu|metmuseum\.org|britishmuseum\.org|bl\.uk|"
    r"parliament\.uk|parliament\.in|supremecourt|courtlistener\.com|sansad\.in|"
    r"nationalarchives\.gov)$", re.I)
# A domain that serves both primary material and a magazine needs the path checked as well.
PRIMARY_PATH = {"jstor.org": "/stable/", "www.jstor.org": "/stable/"}
# Preprints are not peer-reviewed: never primary on their own.
PREPRINT = re.compile(r"(^|\.)(arxiv\.org|biorxiv\.org|medrxiv\.org|ssrn\.com)$", re.I)
PRIMARY_TEMPLATE = re.compile(r"journal|doi|pmid|pmc|isbn", re.I)
WIRE = ("reuters", "associated press", " ap ", "pti", "ani", "afp", "ians", "press trust")


def _field(body, *names):
    for n in names:
        m = re.search(r"\|\s*%s\s*=\s*([^|}\n]*)" % n, body, re.I)
        if m:
            v = re.sub(r"\[\[|\]\]", "", m.group(1)).strip()
            if v:
                return v
    return ""


def _publisher(url, body):
    named = _field(body, "publisher", "work", "website", "newspaper", "journal", "magazine")
    if named:
        return re.sub(r"\s+", " ", named)[:60]
    host = urllib.parse.urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host or "unknown"


def _tier(url, body):
    """primary or secondary, from the record itself rather than from the publisher's fame."""
    parts = urllib.parse.urlparse(url)
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if PREPRINT.search(host):
        return "secondary"
    if _field(body, "doi", "pmid", "pmc"):
        return "primary"
    if PRIMARY_TEMPLATE.search(_field(body, "journal")) or "doi.org" in host:
        return "primary"
    if host in PRIMARY_PATH:
        return "primary" if parts.path.startswith(PRIMARY_PATH[host]) else "secondary"
    if PRIMARY_HOST.search(host):
        return "primary"
    return "secondary"


def scan(wikitext):
    """One pass: (wikitext with \u27e6Rn\u27e7 tokens in place of references, {id: reference})."""
    refs, by_name, seen = {}, {}, {}

    def repl(m):
        body = m.group(0)
        name = re.search(r'name\s*=\s*"?([^">/]+)"?', body)
        name = name.group(1).strip() if name else ""
        inner = re.sub(r"^<ref[^>]*?>|</ref>$", "", body, flags=re.S).strip()
        if not inner:
            return "\u27e6R%d\u27e7" % by_name[name] if name in by_name else ""
        if body in seen:
            return "\u27e6R%d\u27e7" % seen[body]
        url = _field(inner, "url")
        if not url.startswith("https://"):
            return ""                              # the compile gate takes https sources only
        rid = len(refs) + 1
        refs[rid] = {"url": url, "publisher": _publisher(url, inner), "tier": _tier(url, inner),
                     "title": _field(inner, "title")[:120], "date": _field(inner, "date", "year")}
        seen[body] = rid
        if name:
            by_name[name] = rid
        return "\u27e6R%d\u27e7" % rid

    return REF.sub(repl, wikitext), refs


def references(wikitext):
    return scan(wikitext)[1]


def split_sections(wikitext):
    out, last, head = [], 0, "lead"
    for m in HEADING.finditer(wikitext):
        out.append((head, wikitext[last:m.start()]))
        head, last = m.group(2).strip(), m.start()
    out.append((head, wikitext[last:]))
    return [(h, t) for h, t in out if len(t) > 200]


def prose(wikitext):
    s = JUNK.sub(" ", wikitext)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"'{2,}", "", s)
    s = re.sub(r"&nbsp;?", " ", s)
    s = re.sub(r"\[https?://[^\]]*\]", " ", s)
    s = re.sub(r"(?<=[.!?])(?=[A-Z0-9])", " ", s)     # a template removal can glue two sentences
    return s


def sentences(marked):
    """Sentences with the references that cover them.

    Wikipedia usually puts the citation at the end of a paragraph, not on every sentence. A
    sentence without its own marker therefore inherits the paragraph's references, and is marked
    inherited so the fact pack knows the link is to the paragraph rather than to the sentence.
    """
    out = []
    for block in prose(marked).split("\n"):
        block = block.strip()
        if not block or block[0] in "=*|{}!":
            continue
        para = sorted({int(x) for x in TOKEN.findall(block)})
        for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'\u201c(])", block):
            ids = sorted({int(x) for x in TOKEN.findall(sent)})
            inherited = False
            if not ids and para:
                ids, inherited = para, True
            clean = re.sub(r"\s+", " ", TOKEN.sub("", sent)).strip()
            clean = re.sub(r"^[,\s;:]+", "", clean)
            if not ids:
                continue
            # a claim is one sentence: a template removal can glue two together, so split again
            parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", clean) if x.strip()]
            for part in parts:
                part = re.sub(r"^(and|but|however|also)\s+", "", part.strip(), flags=re.I)
                if 30 <= len(part) <= MAX_CLAIM:
                    out.append({"claim": part, "refs": ids, "inherited": inherited})
    return out


def event_year(claim):
    """The year the sentence dates its event to, or None.

    The main clause is read first: a date inside a relative clause ("which had bought the company
    in 1917") dates the aside, not the event the sentence is about. Never the first number in the
    sentence, and never a quantity.
    """
    text = claim or ""
    main = re.split(r",\s*(?:which|who|where|whose|and which)\b", text, maxsplit=1)[0]
    # the first clause first, then the whole main clause: "The first container ship, Ideal X,
    # sailed in 1956" dates its event after the comma, and dropping the tail lost the date
    # asides removed, so "The plant, which bought the site in 1917, closed in 1962" dates 1962
    stripped = re.sub(r",\s*(?:which|who|whose|where)\b[^,]*", "", text)
    for part in (main.split(",")[0], stripped):
        m = EVENT_YEAR.search(part)
        if m:
            return int(m.group("a") or m.group("b") or m.group("c"))
    return None


def figure(claim):
    """(value, unit): a quantity with a unit first, then a bare number, never a date as a figure."""
    m = QUANTITY.search(claim or "")
    if m:
        return m.group(1).replace(",", ""), " " + m.group(2)
    for n in ANY_NUMBER.finditer(claim or ""):
        if not EVENT_YEAR.search(claim[max(0, n.start() - 12): n.end() + 12]):
            return n.group(0).replace(",", ""), ""
    return "", ""


def year_of(text):
    return event_year(text)


def is_stake(claim):
    """The compile gate's own rule, imported: does this fact name people or a consequence?"""
    return bool(SFS.STAKE.search(claim)) and not SFS.ADMIN.search(claim)


def _shingles(text, n=8):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {" ".join(words[i:i + n]) for i in range(0, max(0, len(words) - n + 1))}


def independent(a, b, pages):
    """Are these two pages two sources, or the same copy twice?

    Same host is the same source. Two publishers that share most of their eight-word runs are
    carrying the same wire copy or the same press release, which is one source with two logos.
    """
    ua, ub = urllib.parse.urlparse(a), urllib.parse.urlparse(b)
    if ua.netloc.lower().lstrip("www.") == ub.netloc.lower().lstrip("www."):
        return False
    pa, pb = pages.get(a), pages.get(b)
    if not pa or not pb:
        return True
    sa, sb = _shingles(pa), _shingles(pb)
    if not sa or not sb:
        return True
    shared = len(sa & sb) / float(min(len(sa), len(sb)))
    return shared < 0.30


def accepted_pair(hits, refs_by_url, pages):
    """The tiered corroboration rule. Returns the two sources that carry the fact, or None.

    (a) an authoritative primary plus one independent source for context, or
    (b) two independent secondary publishers.
    """
    primary = [u for u in hits if refs_by_url.get(u, {}).get("tier") == "primary"]
    secondary = [u for u in hits if refs_by_url.get(u, {}).get("tier") == "secondary"]
    if primary:
        for p in primary:
            for other in hits:
                if other != p and refs_by_url.get(other, {}).get("publisher") != refs_by_url[p]["publisher"] \
                        and independent(p, other, pages):
                    return p, other
    for i, a in enumerate(secondary):
        for b in secondary[i + 1:]:
            if refs_by_url[a]["publisher"] != refs_by_url[b]["publisher"] and independent(a, b, pages):
                return a, b
    return None


TOLL = re.compile(r"\b(killed|died|dead|deaths|death|injured|wounded|hurt|perished|victims?|"
                  r"casualties|poisoned|blinded)\b", re.I)
CAUSE = re.compile(r"\b(filled|overfilled|overflowed|poured|entered|leaked|escaped|mixed|reacted|"
                   r"ruptured|burst|failed|ignited|sparked|overheated|jammed|cracked|split|"
                   r"beyond its|exceeded|capacity|valve|seal|weld|bolt|rivet|joint|pump|started|"
                   r"began|spread|locked|blocked|painted|dipped|stored|installed|wired|fitted|"
                   r"loaded|packed|hung|lit|dropped|struck|switched|collapsed|gave way|"
                   r"shattered|crushed|swept|tore|torn|broke|snapped|gave out)\b", re.I)
EXTENT = re.compile(r"\b(\d[\d,]*(?:\.\d+)?)\s*(km|m|metres?|meters?|feet|ft|hectares?|acres?|"
                    r"square|tonnes?|tons?)\b", re.I)
MONEY = re.compile(r"[$\u00a3\u20ac]\s?\d|\b\d[\d,.]*\s*(crore|lakh|million|billion)\b", re.I)


DEATH_WORD = re.compile(r"\b(killed|died|dead|deaths|death|perished|victims?|casualties)\b", re.I)


INJURY_WORD = re.compile(r"\b(injured|injuries|wounded|hurt|sickened|displaced|homeless|"
                        r"affected|evacuated)\b", re.I)
HEDGE = re.compile(r"\b(possibly|up to|as many as|nearly|almost|some|at most|"
                    r"an estimated maximum of|no more than)\b", re.I)


def _numbers(claim):
    """[(value, hedge_phrase_or_None, is_year)] for every number in a claim."""
    out = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", claim or ""):
        raw = m.group(0).rstrip(".,")
        digits = raw.replace(",", "")
        try:
            val = float(digits)
        except ValueError:
            continue
        if digits.isdigit() and len(digits) == 4 and 1500 <= val <= 2099:
            # a year is not a toll, but "1,549 people died" is a count: a comma or a death word
            # right before the number makes it a figure, not a date
            near = (claim or "")[max(0, m.start() - 40): m.start()]
            if "," not in raw and not DEATH_WORD.search(near):
                out.append((val, None, True, m.start()))
                continue
        post = claim[m.end(): m.end() + 14].lower()
        scale = 1
        for word, mult in (("billion", 10**9), ("million", 10**6), ("crore", 10**7),
                           ("lakh", 10**5), ("thousand", 10**3)):
            if word in post:
                scale = mult
                break
        val *= scale
        pre = claim[max(0, m.start() - 26): m.start()]
        h = HEDGE.search(pre)
        out.append((val, h.group(0).lower() if h else None, False, m.start()))
    return out


def hedge_note(claim):
    """The hedge a source put on a number, kept in the fact record beside the floor we publish."""
    for val, hedge, is_year, _pos in _numbers(claim):
        if hedge and not is_year:
            return "%s %d" % (hedge, val)
    return ""


def _clause_bounds(text, pos):
    """(start, end) of the clause that holds pos: commas, semicolons and a joining 'and' split."""
    start = 0
    for m in re.finditer(r",\s*and\b|[,;]", text):
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            return start, m.start()
    return start, len(text)


def _is_death_figure(text, pos):
    """Is the number at pos a death figure rather than an injury or damage figure?

    Scoped to the clause first: "150 people were injured, and 21 were killed" has one of each, and
    a whole-sentence reading would give the toll as 150. Falls back to the sentence when the clause
    names neither, so a sentence that splits its death word across a comma still counts.
    """
    a, b = _clause_bounds(text, pos)
    for scope, offset in ((text[a:b], pos - a), (text, pos)):
        death = [min(abs(m.start() - offset), abs(m.end() - offset))
                 for m in DEATH_WORD.finditer(scope)]
        hurt = [min(abs(m.start() - offset), abs(m.end() - offset))
                for m in INJURY_WORD.finditer(scope)]
        if death or hurt:
            if not death:
                return False
            if not hurt:
                return True
            return min(death) <= min(hurt)
    return True


def toll_count(claim):
    """The defensible floor of the deaths a claim reports: a hedged figure never raises it."""
    claim = claim or ""
    for pattern in (DEATH_WORD, TOLL):
        direct, broad = [], []
        for m in pattern.finditer(claim):
            window_start = max(0, m.start() - 60)
            window = claim[window_start: m.end() + 60]
            for val, hedge, is_year, pos in _numbers(window):
                if is_year:
                    continue
                mnum = re.match(r"\d[\d,]*(?:\.\d+)?", window[pos:])
                after = pos + (mnum.end() if mnum else 0)
                # the phrase this number belongs to: a death word after the next comma or
                # number is another figure's verb, not this one's
                tail = re.split(r"[,;]|\d", window[after: after + 28])[0]
                if re.match(r"\s*(?:%|per cent|percent)", tail, re.I):
                    continue                  # a rate is not a count
                if not _is_death_figure(window, pos):
                    continue                  # an injury figure is not a death toll
                if not (1 <= val <= 2_000_000):
                    continue
                # A year is not a toll, whatever the window looks like. On 26 Dec 2026 the Bhopal pack
                # carried "Warren Anderson, then 92 years old ... died in 2014" with a toll of 2014 and
                # "the state government's figure" with a toll of 1985, and the arc assembler picked the
                # 2014 sentence as the consequence of the disaster because it had the highest toll in
                # the pack. Every arc built on a year is an arc built on nothing, and the refusal that
                # followed ("nothing dated before the cause in 1984") sent three runs hunting for a
                # before-state that was never the problem.
                if 1800 <= val <= 2100 and float(val).is_integer():
                    continue
                # An age is not a toll either: "then 92 years old ... died in 2014" read as 92 deaths.
                if re.match(r"\s*(?:years? old|years? of age|yrs old)", tail, re.I):
                    continue
                broad.append((val, hedge))
                if DEATH_WORD.search(tail):
                    direct.append((val, hedge))
        # an unhedged figure always beats a hedged one, in the closer pool first
        for pool in (direct, broad):
            solid = [v for v, h in pool if not h]
            if solid:
                return int(max(solid))
        for pool in (direct, broad):
            if pool:
                return int(min(v for v, _h in pool))
    return 0


def first_figure(claim):
    """The first unhedged number in a claim, else the first number at all."""
    nums = [(v, h) for v, h, y, _p in _numbers(claim) if not y]
    if not nums:
        return ""
    for val, hedge in nums:
        if not hedge:
            return str(int(val))
    return str(int(nums[0][0]))


WARN_SENT = re.compile(r"\b(warned|warnings?|wrote (?:repeatedly|again|to)|raised (?:concerns?|"
                       r"objections?)|complained|alerted|flagged|objected|advised|urged|insisted|"
                       r"pointed out|requested (?:that|changes?))\b", re.I)
IGNORE_SENT = re.compile(r"\b(ignored|dismissed|not passed on|never passed|failed to (?:act|"
                         r"forward|inform|report|stop)|did not act|took no action|\bminor\b|"
                         r"no cause for concern|overruled|brushed (?:off|aside)|disregarded|"
                         r"unheeded|downplayed)\b", re.I)
NOT_A_CONSEQUENCE = re.compile(r"\b(naming citation|named after|commemorat\w*|memorial|"
                             r"posthumously|asteroid|plaque|statue|museum was|stamp|"
                             r"documentary|film was|book was)\b", re.I)
SAVED = re.compile(r"\b(saved|lives saved|deaths? fell|deaths? dropped|mortality (?:fell|dropped)|"
                  r"eradicated|eliminated|wiped out)\b", re.I)
# A stated number of people driven out of their homes is a changed place, which is one of the classes
# the owner's definition allows. Until 26 Dec 2026 only "millions of" matched, so the Radcliffe line -
# "over 15 million people migrated across the new borders" - was refused as "not a butterfly" even
# though it states its own scale. The figure is still required: a migration with no number behind it
# is not a large consequence, it is a sentence.
DISPLACED = re.compile(r"\b(\d[\d,.]*)\s*(million|thousand|lakh|crore)?\s*(?:people\s+)?"
                       r"(?:migrated|fled|were displaced|displaced|evacuated|left their homes|"
                       r"lost their homes)\b", re.I)
BANNED = re.compile(r"\b(banned|prohibited|outlawed|withdrawn|recalled|phased out|discontinued|"
                    r"made illegal)\b", re.I)
SCALE = re.compile(r"\b(billions?|millions? of|worldwide|world-wide|industry-wide|globally|"
                   r"in \d+ countries|mass-produced|every [A-Z][a-z]+ mission)\b", re.I)
DAMAGE = re.compile(r"\b(collapsed|collapse|destroyed|demolished|flattened|burned|burnt|flood|"
                    r"flooded|contaminated|poisoned|sank|sunk|wrecked|swept away|blew|blast|"
                    r"explosion|exploded)\b", re.I)


# The non-fatal state changes, on the owner's approval of 30 Dec 2026. "The bridge was closed after an
# inspection found a crack" is a changed place by any plain reading, and the classifier could not see it,
# so Shape B could build a spine and the classifier then refused the fact that would carry it. Each term
# names itself in the class, so a run's log says which one carried each seed. Reached capacity and record
# broken are deliberately absent until these six have shown what they produce.
STATE_CHANGE = (
    ("reopened", re.compile(r"\b(re-?opened|returned to service|reinstated|back in service)\b", re.I), 3),
    ("closed", re.compile(r"\b(closed|shut down|shut to|suspended|halted|taken out of service|"
                          r"decommissioned|withdrawn from service)\b", re.I), 3),
    ("opened", re.compile(r"\b(opened|inaugurated|opened to traffic|began service|entered service|"
                          r"commissioned|thrown open)\b", re.I), 3),
    ("converted", re.compile(r"\b(converted|transformed into|turned into)\b", re.I), 2),
    ("relocated", re.compile(r"\b(relocated|moved to|shifted to|rehoused)\b", re.I), 2),
    ("renamed", re.compile(r"\b(renamed|redesignated|given a new name)\b", re.I), 1),
)


def consequence(claim):
    """(class, magnitude, rank) for a claim that states a large, documented consequence, or None.

    The channel is a small cause behind a famous outcome, so a disaster is one shape of it and not
    the only one. A toll, lives saved, a ban or withdrawal, adoption at a stated scale, and a
    physically changed place all count. "It became popular" with nothing behind it does not: every
    class needs the sourced sentence to state the scale, and a number wherever the source gives one.
    """
    claim = claim or ""
    if NOT_A_CONSEQUENCE.search(claim):
        return None                            # a commemoration is not an outcome
    toll = toll_count(claim)
    if toll >= 5:                              # one death is a tragedy, not a large consequence
        return ("lives lost", str(toll), 5)
    if SAVED.search(claim):
        fig = first_figure(claim)
        if fig:
            return ("lives saved", fig, 4)
    moved = DISPLACED.search(claim)
    if moved:
        return ("place changed", moved.group(0)[:48], 3)
    if EXTENT.search(claim) and DAMAGE.search(claim):
        return ("place changed", EXTENT.search(claim).group(0), 3)
    if BANNED.search(claim):
        return ("banned or withdrawn", "", 3)
    if SCALE.search(claim):
        return ("adopted at scale", first_figure(claim), 2)
    for name, pattern, rank in STATE_CHANGE:
        found = pattern.search(claim)
        if found:
            return (name, found.group(0)[:32], rank)
    return None


def weight(f):
    """Consequence weight: people first, then physical extent, then money, then nothing."""
    return (toll_count(f.get("claim", "")),
            1 if EXTENT.search(f.get("claim", "")) else 0,
            1 if MONEY.search(f.get("claim", "")) else 0)


def is_cause(claim):
    """A physical act: the thing that was done wrong, or that broke."""
    return bool(CAUSE.search(claim or ""))


def section_years(art):
    """{heading: the year that section is about} - for a consequence the section dates."""
    out = {}
    for heading, text in split_sections(art["wikitext"]):
        marked, refs = scan(text)
        years = [event_year(s["claim"]) for s in sentences(marked)]
        years = [y for y in years if y]
        if years:
            out[heading] = max(set(years), key=years.count)
    return out


SEARCH = "https://en.wikipedia.org/w/api.php"


def _wiki_search(query, limit=3, timeout=20):
    """One Wikipedia full-text search. Used only to find a page that carries a specific figure."""
    params = {"action": "query", "list": "search", "srsearch": query, "srlimit": limit,
              "srnamespace": 0, "format": "json", "formatversion": 2}
    try:
        with urllib.request.urlopen(urllib.request.Request(
                SEARCH + "?" + urllib.parse.urlencode(params),
                headers={"User-Agent": "bharat-unfolded-fuel/1.0"}), timeout=timeout) as r:
            return [x["title"] for x in (json.load(r).get("query") or {}).get("search") or []]
    except Exception:                              # noqa: BLE001 - a search that fails is a miss
        return []


def targeted_second(claim, figure, exclude_publisher="", timeout=15):
    """One search for the claim's own figure, then the references of the sentences that carry it.

    For a consequence sentence that failed on its own references: a scale claim usually lives in the
    thin part of an article with one source behind it. One search, no loop, and the publisher found
    has to carry the same figure on the live page, not a similar claim in other words.
    """
    if not figure:
        return None
    words = " ".join(re.findall(r"[A-Za-z]{4,}", claim)[:6])
    for title in _wiki_search('"%s" %s' % (figure, words), limit=2, timeout=timeout)[:1]:
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(
                SEARCH + "?" + urllib.parse.urlencode(
                    {"action": "parse", "page": title, "prop": "wikitext", "format": "json",
                     "formatversion": 2, "redirects": "1"}),
                headers={"User-Agent": "bharat-unfolded-fuel/1.0"}), timeout=timeout))
        except Exception:                          # noqa: BLE001
            continue
        marked, refs = scan(((d.get("parse") or {}).get("wikitext") or ""))
        for sent in sentences(marked):
            if figure not in sent["claim"]:
                continue
            for rid in sent["refs"][:2]:
                rec = refs.get(rid)
                if not rec or rec["publisher"] == exclude_publisher:
                    continue
                state, body = VS.fetch(rec["url"], timeout)
                if state != "ok":
                    continue
                if VS.squeeze(figure) in VS.squeeze(VS.text_of(body)):
                    return rec["url"], rec["publisher"]
    return None


def stake_potential(art):
    """Cheap, no network: how many sentences carry both a figure and a consequence."""
    count = 0
    for heading, text in split_sections(art["wikitext"]):
        marked, refs = scan(text)
        if not refs:
            continue
        for s in sentences(marked):
            if (figure(s["claim"])[0] or event_year(s["claim"])) and is_stake(s["claim"]):
                count += 1
    return count


def build(art, max_refs=16, timeout=10, log=print, min_stake=2):
    """The fact pack. Targeted: the sentences that could carry the story are sourced first.

    Sentences with a dated event or a consequence are the ones the seed needs, so the references
    attached to them are fetched before the rest of the article's references. If the article still
    yields fewer than `min_stake` facts about people, one more pass fetches the remaining
    references that sit on a stake sentence, so a strong story is not lost to a thin first pass.
    """
    sections = []
    for heading, text in split_sections(art["wikitext"]):
        marked, refs = scan(text)
        if refs:
            sections.append((heading, refs, sentences(marked)))

    refs_by_url = {}
    for heading, refs, sents in sections:
        for rec in refs.values():
            refs_by_url.setdefault(rec["url"], rec)

    def priority(refs, sents):
        """Reference ids on a sentence that dates an event or names a consequence, first."""
        wanted = []
        for s in sents:
            # the sentences that could carry the story are sourced first: a dated event, a
            # consequence of any class, or a consequence for people
            if event_year(s["claim"]) or is_stake(s["claim"]) or consequence(s["claim"]):
                wanted.extend(s["refs"])
        ordered = [r for r in dict.fromkeys(wanted) if r in refs]
        return ordered + [r for r in sorted(refs) if r not in ordered]

    pages, blocked, checked, failed_host = {}, [], 0, {}

    def fetch(url):
        nonlocal checked
        host = urllib.parse.urlparse(url).netloc.lower()
        if url in pages or url in blocked or failed_host.get(host, 0) >= 2:
            return
        checked += 1
        state, body = VS.fetch(url, timeout)
        if state == "ok":
            pages[url] = VS.squeeze(VS.text_of(body))
        else:
            if state == "blocked":
                blocked.append(url)
            failed_host[host] = failed_host.get(host, 0) + 1

    budget = max_refs
    for heading, refs, sents in sections:
        for rid in priority(refs, sents):
            if budget <= 0:
                break
            budget -= 1
            fetch(refs[rid]["url"])

    sec_years = section_years(art)
    targeted = [2]        # at most two targeted searches per article, one per consequence

    def collect():
        facts, seen = [], set()
        for heading, refs, sents in sections:
            in_section = [r["url"] for r in refs.values() if r["url"] in pages]
            for s in sents:
                value, unit = figure(s["claim"])
                year = event_year(s["claim"])
                # a sentence that records a warning or a failure to act is the story this
                # channel is made of, and it carries neither a figure nor always a date
                pattern_sentence = bool(WARN_SENT.search(s["claim"])
                                        or IGNORE_SENT.search(s["claim"]))
                if not value and year is None and not pattern_sentence:
                    continue
                probe = {"value": value, "unit": unit, "claim": s["claim"]}
                # A dated fact with no figure is checked the way gate 2 checks it: the numbers in
                # the claim are what must appear on the page, and for a year-only claim that is the
                # year itself.
                if value:
                    need = VS.needles(probe)
                elif year is None:
                    need = set()               # a pattern sentence: its own references carry it
                else:
                    need = {VS.squeeze(str(year))}
                own = [refs[r]["url"] for r in s["refs"] if refs[r]["url"] in pages]
                pool = own + [u for u in in_section if u not in own] + \
                       [u for u in pages if u not in own and u not in in_section]
                hit = []
                for u in pool:
                    if need and not any(n and n in pages[u] for n in need):
                        continue
                    hit.append(u)
                    if len(hit) >= 4:
                        break
                pair = accepted_pair(hit, refs_by_url, pages)
                if not pair and consequence(s["claim"]) and targeted[0] > 0:
                    cls, magnitude, _rank = consequence(s["claim"])
                    claim_figure = magnitude or value or (str(year) if year else "")
                    exclude = refs_by_url.get(hit[0], {}).get("publisher", "") if hit else ""
                    targeted[0] -= 1
                    found = targeted_second(s["claim"], claim_figure, exclude_publisher=exclude,
                                            timeout=timeout)
                    if found:
                        url, publisher = found
                        refs_by_url[url] = {"url": url, "publisher": publisher, "tier": "secondary"}
                        pages.setdefault(url, "")
                        pair = ((hit[0] if hit else url), url)
                        log("  targeted search found a second publisher for %s: %s"
                            % (claim_figure, publisher))
                if not pair and len(hit) == 1 and year is not None and not value:
                    # a dated fact with nothing but a year may take a second publisher that refused
                    # this machine: verify_sources passes an identifier-only fact on one readable
                    # source, and seed_preflight only refuses a source that is gone.
                    have = refs_by_url.get(hit[0], {}).get("publisher")
                    for u in blocked:
                        rec = refs_by_url.get(u)
                        if rec and rec["publisher"] != have and independent(hit[0], u, pages):
                            pair = (hit[0], u)
                            break
                if not pair and not hit:
                    continue                     # no readable source at all
                key = re.sub(r"\W+", "", s["claim"].lower())[:80]
                if key in seen:
                    continue
                seen.add(key)
                derived = False
                if year is None and pattern_sentence:
                    year = sec_years.get(heading)
                    derived = year is not None
                if year is None:
                    sec_year = sec_years.get(heading)
                    if sec_year and (toll_count(s["claim"]) or EXTENT.search(s["claim"])):
                        year, derived = sec_year, True     # the section dates this consequence
                facts.append({
                    "claim": re.sub(r"\s+", " ", s["claim"]).strip().strip('"\'\u201c\u201d\u2018\u2019\u00ab\u00bb').strip(),
                    "value": value, "unit": unit, "short": "",
                    "src1_url": (pair or (hit[0], None))[0],
                    "src1_publisher": refs_by_url.get((pair or (hit[0], None))[0], {}).get("publisher", "?"),
                    "src1_quote": "",
                    "src2_url": pair[1] if pair else "",
                    "src2_publisher": refs_by_url.get(pair[1], {}).get("publisher", "?") if pair else "",
                    "src2_quote": "",
                    "corroborated": bool(pair),
                    "tiers": [refs_by_url.get((pair or (hit[0], None))[0], {}).get("tier"),
                              refs_by_url.get(pair[1], {}).get("tier") if pair else None],
                    "stake": is_stake(s["claim"]), "year": year, "year_derived": derived,
                    "toll": toll_count(s["claim"]), "cause": is_cause(s["claim"]),
                    "consequence": consequence(s["claim"]),
                    "hedge": hedge_note(s["claim"]),
                    "extent": (EXTENT.search(s["claim"]).group(0) if EXTENT.search(s["claim"]) else ""),
                    "weight": list(weight({"claim": s["claim"]})), "section": heading,
                    "src2_unread": bool(pair) and pair[1] in blocked,
                })
        return facts

    facts = collect()
    if len([f for f in facts if f["stake"] and f["corroborated"]]) < min_stake:
        # one more pass, only on the references that sit on a consequence sentence
        extra = 0
        for heading, refs, sents in sections:
            for s in sents:
                if not is_stake(s["claim"]):
                    continue
                for rid in s["refs"]:
                    if extra >= 6:
                        break
                    extra += 1
                    fetch(refs[rid]["url"])
        facts = collect()
    log("  %s: %d references checked, %d facts carried by a primary or two independent publishers, "
        "%d dated event(s) on one readable source"
        % (art["title"], checked, len([f for f in facts if f["corroborated"]]),
           len([f for f in facts if f["year"] and not f["corroborated"]])))
    return facts


# --------------------------------------------------------------------------- mechanism
# The card layer can only draw what the source states, so the fact pass records the three things a
# mechanism card needs, each with the claim it came from. A field the source does not state is
# absent, never defaulted: "a bridge of that type usually has N supports" is exactly the inference
# this exists to prevent.
MECH_SUPPORTS = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})[-\s]"
                           r"(?:span|pier|column|support|pillar)s?\b", re.I)
MECH_FAILED = re.compile(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)"
                         r"\s+(?:pier|column|support|pillar)\b|"
                         r"\b(?:pier|column|support|pillar)\s+(\d{1,2})\b", re.I)
MECH_FAIL_VERB = re.compile(r"\b(collapsed|gave way|failed|buckled|snapped|brought down|"
                            r"came down|fell)\b", re.I)
MECH_PART = re.compile(r"\b((?:[a-z-]+\s){0,3}(?:deck|span|girder|slab|roof|wall|arch|truss))\b",
                       re.I)
MECH_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
              "nine": 9, "ten": 10}
MECH_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
                 "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}


def mechanism(claims):
    """The mechanism facts the claims state, each with the claim it came from.

    Only what the source says. No count, no failed support, no part: no card.
    """
    out = {}
    for c in claims or []:
        text = c or ""
        if "supports" not in out:
            m = MECH_SUPPORTS.search(text)
            if m:
                t = m.group(1).lower()
                n = MECH_WORDS.get(t) or (int(t) if t.isdigit() else None)
                if n:
                    out["supports"] = n
                    out["supports_from"] = text
        if "failed" not in out and MECH_FAIL_VERB.search(text):
            m = MECH_FAILED.search(text)
            if m:
                t = (m.group(1) or "").lower()
                val = MECH_ORDINALS.get(t) if t else None
                if not val and m.group(2):
                    val = int(m.group(2))
                if val:
                    out["failed"] = str(val)
                    out["failed_from"] = text
        if "part" not in out:
            m = MECH_PART.search(text)
            if m:
                out["part"] = m.group(1).strip()
                out["part_from"] = text
    return out


def mechanism_selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    got = mechanism(["At 5:31 p.m. the deck collapsed.",
                     "The deck sat on three piers over the road.",
                     "The second pier gave way under the steel girder deck."])
    check("a stated count is recorded", got.get("supports") == 3, str(got))
    check("a stated failed support is recorded", got.get("failed") == "2", str(got))
    check("the part the source names is recorded", "deck" in (got.get("part") or ""), str(got))
    check("a clock is not a count", "supports" not in mechanism(["At 5:31 p.m. the deck collapsed."]))
    check("no failure verb, no failed support",
          "failed" not in mechanism(["The deck sat on three piers."]))
    check("nothing stated, nothing recorded", mechanism([]) == {})
    print("MECHANISM SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0
