"""Where the fuel tank looks: articles that already carry their citations.

The supply half kept failing because a subject was proposed first and its support hunted
afterwards. This module inverts that: a candidate is an article whose references are already on
the page, and the facts are pulled out of it with the reference each one sits next to.

Free, keyless and independent of anything outside GitHub: the English Wikipedia API and the
Wikimedia Commons API. No model is asked for a topic here.

Usage (imported by tools/fuel_engine.py):
  art = fuel_sources.article("Saccharin")
  titles = fuel_sources.candidates(state, limit=20)
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELF = os.path.join(ROOT, "content", "fuel", "shelf.json")
API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "bharat-unfolded-fuel/1.0 (https://github.com/doofasad/bharat-unfolded)"}
# A story needs citations to stand on. Eight references is the floor at which an article has a
# usable spread of publishers; below it the two-publisher rule has nothing to choose from.
MIN_REFS = 8


def api(params, tries=4):
    """One Wikipedia API call, with the backoff a shared free endpoint needs."""
    params = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503) and attempt < tries - 1:
                time.sleep(8 * (attempt + 1))
                continue
            raise
        except OSError as e:                      # timeouts, TLS, DNS
            last = e
            if attempt < tries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            raise
    raise last


def shelf():
    try:
        with open(SHELF, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"shelf": [], "queries": [], "hubs": []}


def article(title):
    """The article as wikitext plus the bits the rest of the engine needs. None if it is not there."""
    d = api({"action": "parse", "page": title, "prop": "wikitext|text|images|categories|revid",
             "redirects": "1", "disableeditsection": "1", "disabletoc": "1"})
    p = d.get("parse") or {}
    wikitext = p.get("wikitext")
    if not wikitext or not p.get("title"):
        return None
    name = p["title"]
    return {
        "title": name,
        "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(name.replace(" ", "_")),
        "wikitext": wikitext,
        "html": p.get("text") or "",
        "images": p.get("images") or [],
        "categories": [c.get("category", "") for c in p.get("categories") or []],
        "revid": p.get("revid"),
    }


def ref_count(wikitext):
    return len(re.findall(r"<ref[^>]*?/?>", wikitext))


def looks_like_a_story(art):
    """Cheap screen before any source is fetched. Returns (ok, why not)."""
    if not art:
        return False, "the article does not exist"
    if ref_count(art["wikitext"]) < MIN_REFS:
        return False, "only %d references on the article" % ref_count(art["wikitext"])
    if len(art["wikitext"]) < 4000:
        return False, "the article is too short to carry a documented change"
    if re.search(r"\{\{disambig|\{\{hndis|\{\{surname", art["wikitext"], re.I):
        return False, "a disambiguation page, not a story"
    if not re.search(r"\b(1[5-9]\d\d|20\d\d)\b", art["wikitext"]):
        return False, "no dated event on the article"
    return True, ""


def search_titles(query, limit=10):
    try:
        d = api({"action": "query", "list": "search", "srsearch": query, "srlimit": limit,
                 "srnamespace": 0})
    except Exception:                              # noqa: BLE001 - discovery is optional
        return []
    return [r["title"] for r in (d.get("query") or {}).get("search") or []]


def hub_links(hub, limit=200):
    try:
        d = api({"action": "query", "prop": "links", "titles": hub, "plnamespace": 0,
                 "pllimit": limit})
    except Exception:                              # noqa: BLE001
        return []
    pages = (d.get("query") or {}).get("pages") or []
    if not pages:
        return []
    return [l["title"] for l in pages[0].get("links") or []]


def candidates(state, limit=20):
    """Titles to try, in order: the shelf first, then whatever the searches and hubs turn up.

    A title tried on an earlier run is not retried, so a run always makes progress down the shelf
    instead of re-checking the same dead ends. Clearing content/fuel/state.json re-opens them.
    """
    data = shelf()
    tried = set((state or {}).get("tried") or {})
    # the channel's own country first: the India shelf, then the India categories, and only then
    # the general shelf, which was built for the story shape and carries the wrong country.
    # Consequence first, on the owner's 30 Dec 2026 call: search for something dated that happened to a
    # place or to a number of people, and let the subject fall out of that. A shelf of subject names
    # asks "what sounds promising", which is how the same three dams came back as fresh candidates.
    out = []
    for q in data.get("consequence_queries", []):
        for t in search_titles(q, 6):
            if t not in tried and t not in out:
                out.append(t)
        if len(out) >= limit * 2:
            break
    out += [t for t in data.get("india_shelf", []) if t not in tried and t not in out]
    for cat in data.get("india_categories", []):
        for t in category_members(cat, 40):
            if t not in tried and t not in out:
                out.append(t)
    out += [t for t in data.get("shelf", []) if t not in tried and t not in out]
    if len(out) < limit:
        for q in data.get("queries", []):
            for t in search_titles(q, 8):
                if t not in tried and t not in out:
                    out.append(t)
            if len(out) >= limit * 2:
                break
    if len(out) < limit:
        story = re.compile(r"accident|mistake|discover|invent|serendip|chance|error", re.I)
        for hub in data.get("hubs", []):
            for t in hub_links(hub):
                if t not in tried and t not in out and story.search(t):
                    out.append(t)
    return out[:limit]

INDIA = re.compile(r"\b(india|indian)\b", re.I)


def category_members(cat, limit=40):
    """Page titles in one Wikipedia category. The category is the supply, not a model's idea."""
    try:
        d = api({"action": "query", "list": "categorymembers", "cmtitle": "Category:" + cat,
                 "cmlimit": limit, "cmtype": "page"})
    except (urllib.error.HTTPError, OSError, ValueError):
        return []
    return [m.get("title", "") for m in (d.get("query") or {}).get("categorymembers") or []]


def india_linked(art):
    """Is the subject an Indian one?

    Bharat Unfolded is a channel about India. The shelf was built for the story shape - a small
    cause with a large consequence - and not for the channel, so it filled with Flixborough and
    the Johnstown Flood: right shape, wrong country. This reads the article's own categories and
    the opening of its prose; it decides the subject, never the story or the sources.
    """
    if not art:
        return False
    if INDIA.search(" ".join(art.get("categories") or [])):
        return True
    text = art.get("wikitext") or ""
    text = re.sub(r"<ref[^>]*>.*?</ref>", " ", text, flags=re.S)
    text = re.sub(r"\{\{[^{}]*\}\}", " ", text)
    return bool(INDIA.search(text[:2500]))


SUBARTICLE = re.compile(r"^(list of|timeline of|individual involvement|aftermath of|cultural|"
                        r"legal|social|economic|health effects|reactions|investigation into)\b", re.I)
EVENT_WORDS = re.compile(r"\b(collapse|disaster|accident|fire|explosion|crisis|crash|flood|"
                         r"spill|blowout|loss|sinking|epidemic|outbreak|strike|riot|massacre|"
                         r"derailment|derail|meltdown|poisoning|scandal|failure)\b", re.I)


def clean_subject(subject):
    """A proposer's subject string with its date and description taken off.

    Wabi sends "Halifax Explosion, 6 December 1917" or "Collapse of the Quebec Bridge over the
    St. Lawrence River, 29 August 1907": the page name is the head, not the whole line.
    """
    text = (subject or "").strip().strip('"')
    text = re.sub(r"\s*\([^)]*\)\s*$", "", text)
    text = re.sub(r",?\s*(?:on\s+)?\d{1,2}\s+"
                  r"(?:january|february|march|april|may|june|july|august|september|october|"
                  r"november|december)\s+\d{4}\s*$", "", text, flags=re.I)
    text = re.sub(r",?\s*(?:in\s+|on\s+)?\d{4}\s*$", "", text)
    text = re.sub(r"^(?:the\s+)?(?:collapse|sinking of|sinking|fire at|fire|explosion at|"
                  r"explosion|discovery of|invention of|introduction of|ban on|construction of|"
                  r"opening of|launch of)\s+(?:of\s+)?", "", text, flags=re.I)
    return text.strip(" ,;:-")


def resolve_page(subject, log=print):
    """The Wikipedia page a proposer's subject names, found by search, never assumed."""
    query = clean_subject(subject)
    if not query:
        return {"page": "", "query": query, "candidates": []}
    hits = search_titles(query, limit=5)
    # an event word in the subject is the difference between "Hyatt Regency" the hotel and
    # "Hyatt Regency walkway collapse" the disaster
    events = set(w.lower() for w in EVENT_WORDS.findall(subject or ""))
    words = set(w.lower() for w in re.findall(r"[A-Za-z]{4,}", query))
    best, best_score = "", -1
    for rank, title in enumerate(hits):
        art = article(title)
        if not art:
            continue
        if re.search(r"\{\{disambig|\{\{hndis|\{\{surname", art["wikitext"], re.I):
            continue
        low = title.lower()
        # search rank leads: the top hit is what the subject names. An event word in the title
        # breaks a near-tie ("Hyatt Regency" vs "Hyatt Regency walkway collapse").
        score = (5 - rank) * 2.0
        if events and any(w in low for w in events):
            score += 3.0
        score += 0.5 * len(words & set(w.lower() for w in re.findall(r"[A-Za-z]{4,}", title)))
        if SUBARTICLE.match(title):
            score -= 4.0                     # a sub-article is not the event's page
        score -= 0.2 * len(title.split())
        if score > best_score:
            best, best_score = title, score
    if best:
        log("  resolved: %r -> %r" % (subject, best))
        return {"page": best, "query": query, "candidates": hits}
    head = re.split(r"\b(?:over|at|in|on|of)\b", query)[0].strip() or query
    if head != query:
        for title in search_titles(head, limit=5):
            art = article(title)
            if art and not re.search(r"\{\{disambig|\{\{hndis|\{\{surname",
                                     art["wikitext"], re.I):
                log("  resolved: %r -> %r (head words)" % (subject, title))
                return {"page": title, "query": head, "candidates": [title]}
    log("  unresolved: %r found no Wikipedia page" % subject)
    return {"page": "", "query": query, "candidates": hits}
