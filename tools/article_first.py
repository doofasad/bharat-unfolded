#!/usr/bin/env python3
"""Find Wikipedia articles that already carry real citations, before a model writes anything.

Why this exists. Until 12 Dec 2026 the seed factory worked the other way round: the model proposed a
title, the pipeline resolved ONE article for it from the top five search results, and then judged every
fact against that article. Across the six clean runs of 11 and 12 Dec, 60 candidates were rejected: 33
were topics already made, 16 were facts that were not in the article at all because the wrong article
had been resolved ("not in Pamba River" for a story about a bridge over the Pamba), and 9 were figures
the article carried but its citations did not. Only one in sixty was about photos or angles.

So the waste was upstream of the gates. This module supplies the missing half: it walks a set of
Wikipedia categories, fetches articles in batches, and keeps the ones that already have a decent number
of references and a Commons image. The model is then asked to write an angle to an article we already
have, and the existing gates check it against that same article. Neither gate is touched.

Usage: python3 tools/article_first.py --probe 10 [--category "Category:Bridges in India"] [--min-refs 6]
Exit: 0 fine, 3 nothing found
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI_UA = "bharat-unfolded-seedcheck/1.0 (https://github.com/doofasad/bharat-unfolded)"
API = "https://en.wikipedia.org/w/api.php"
MIN_REFS = 6          # a figure needs a citation to stand on; below this an article cannot carry a story
MIN_CHARS = 2500      # too short an article has no room for five figures
BATCH = 40            # titles per wikitext call, well under the API's 50

# The categories the series actually draws from: engineering, infrastructure, science, heritage.
CATEGORIES = [
    "Category:Bridges in India",
    "Category:Road bridges in India",
    "Category:Railway bridges in India",
    "Category:Tunnels in India",
    "Category:Road tunnels in India",
    "Category:Railway tunnels in India",
    "Category:Dams in India",
    "Category:Hydroelectric power stations in India",
    "Category:Solar power stations in India",
    "Category:Wind farms in India",
    "Category:Nuclear power stations in India",
    "Category:Ports and harbours of India",
    "Category:Airports in India",
    "Category:Railway lines in India",
    "Category:Rapid transit in India",
    "Category:Canals in India",
    "Category:Lighthouses of India",
    "Category:Waterfalls of India",
    "Category:World Heritage Sites in India",
    "Category:Indian Space Research Organisation missions",
    "Category:Satellites of India",
    "Category:Observatories in India",
    "Category:Reservoirs in India",
    "Category:Barrages in India",
    "Category:Forts in India",
    "Category:Stepwells in India",
    "Category:Buildings and structures in India",
    "Category:Transport in India",
    "Category:Infrastructure in India",
    "Category:Science and technology in India",
    "Category:Indian Railways",
    "Category:Space programme of India",
    "Category:Roads in India",
    "Category:Power stations in India",
    "Category:Water supply and sanitation in India",
    "Category:Irrigation in India",
    "Category:Archaeological sites in India",
    "Category:Monuments and memorials in India",
]


def _get(params, tries=3):
    params = dict(params)
    params.setdefault("format", "json")
    params.setdefault("formatversion", "2")
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": WIKI_UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as e:
            if attempt == tries:
                print("  wiki call failed: %s" % str(e)[:120])
                return None
            time.sleep(2 * attempt)
    return None


def _members(category, kind, limit):
    out, cont = [], None
    while len(out) < limit:
        params = {"action": "query", "list": "categorymembers", "cmtitle": category,
                  "cmtype": kind, "cmlimit": 100}
        if cont:
            params["cmcontinue"] = cont
        data = _get(params)
        if not data:
            break
        for m in data.get("query", {}).get("categorymembers", []):
            title = m.get("title", "")
            if title:
                out.append(title)
        cont = data.get("continue", {}).get("cmcontinue")
        if not cont:
            break
    return out[:limit]


def category_members(category, limit=400, depth=1, _budget=None):
    """Page titles in a category, one level of subcategories deep.

    Most of these categories are mostly subcategories ("Bridges in India" is a list of lists), so
    skipping them, as the first version did, left a pool of about a hundred pages that were nearly all
    already made. One level down is where the actual articles are.
    """
    if _budget is None:
        _budget = {"pages": 0}
    out = [t for t in _members(category, "page", limit)
           if not t.lower().startswith(("list of", "category:"))]
    _budget["pages"] += len(out)
    if depth > 0 and _budget["pages"] < _budget.get("cap", 2500):
        for sub in _members(category, "subcat", 40):
            if _budget["pages"] >= _budget.get("cap", 2500):
                break
            out.extend(category_members(sub, limit, depth - 1, _budget))
    return out[:limit]


def wikitext_batch(titles):
    """Wikitext for up to BATCH titles in one call. Returns {title: wikitext}."""
    if not titles:
        return {}
    data = _get({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                 "titles": "|".join(titles[:BATCH]), "redirects": 1})
    out = {}
    for page in (data or {}).get("query", {}).get("pages", []):
        title = page.get("title", "")
        revs = page.get("revisions") or []
        if title and revs:
            content = (revs[0].get("slots", {}).get("main", {}) or {}).get("content", "")
            if content:
                out[title] = content
    return out


def count_refs(wikitext):
    """Real citations only: <ref> tags that name a URL, not bare notes."""
    refs = re.findall(r"<ref[^>]*>(.*?)</ref>", wikitext or "", flags=re.S | re.I)
    return sum(1 for r in refs if "http" in r.lower())


# The series is about works and missions, not places in general. A city article has hundreds of
# citations and would otherwise top every list, which is how "Chennai" appeared as a story candidate.
WANTED = ("bridge", "tunnel", "dam", "port", "terminal", "power", "plant", "reactor", "metro", "rail",
          "railway", "line", "canal", "lighthouse", "observatory", "launch", "mission", "satellite",
          "barrage", "reservoir", "fort", "stepwell", "shipyard", "airport", "expressway", "corridor",
          "refinery", "aqueduct", "viaduct", "flyover", "irrigation", "hydroelectric", "solar", "wind",
          "nuclear", "spaceport", "museum", "monument", "temple", "mining", "dock", "harbour", "harbor")
NOT_A_SUBJECT = re.compile(r"\b(is|was|are|were)\b[^.]{0,40}\b(a|an|the)\b[^.]{0,30}\b"
                           r"(city|town|village|capital|district|state|person|politician|actor|player|"
                           r"singer|writer|actor|footballer|cricketer)\b", re.I)


def subject_shaped(title, wikitext):
    """Is this an article about a work, a mission or a structure, rather than a place or a person?"""
    low = (title or "").lower()
    if not any(w in low for w in WANTED):
        return False
    # An event or a list is not a subject: "2022 Morbi bridge collapse", "Bridges in Bihar".
    if re.search(r"\b(18|19|20)\d\d\b", title or ""):
        return False
    if re.search(r"\b(bridges|tunnels|dams|ports|airports|power stations|railway lines) in \w", low):
        return False
    if re.search(r"\b(disaster|collapse|accident|attack|riot|earthquake|flood|scam|election)\b", low):
        return False
    head = re.sub(r"\{\{[^{}]*\}\}", " ", (wikitext or "")[:1200])
    head = re.sub(r"<ref[^>]*>.*?</ref>", " ", head, flags=re.S | re.I)
    if NOT_A_SUBJECT.search(head):
        return False
    return True


def has_commons_image(wikitext):
    return bool(re.search(r"\.(jpg|jpeg|png|webp)", wikitext or "", flags=re.I))


def score(title, wikitext):
    body = re.sub(r"\{\{[^{}]*\}\}", " ", wikitext or "")
    body = re.sub(r"<ref[^>]*>.*?</ref>", " ", body, flags=re.S | re.I)
    return {"title": title, "refs": count_refs(wikitext), "chars": len(body),
            "image": has_commons_image(wikitext)}


def pool(want=20, categories=None, min_refs=MIN_REFS, min_chars=MIN_CHARS, covered=None, verbose=True,
         depth=1, budget=2500):
    """Articles that can carry a story: enough citations, enough text, a Commons image, not already made."""
    categories = categories or CATEGORIES
    seen, scored = set(), []
    for cat in categories:
        titles = category_members(cat, depth=depth, _budget={"pages": 0, "cap": budget})
        fresh = [t for t in titles if t not in seen]
        if verbose:
            print("  %-52s %3d page(s), %3d new" % (cat, len(titles), len(fresh)))
        for i in range(0, len(fresh), BATCH):
            chunk = fresh[i:i + BATCH]
            for title, text in wikitext_batch(chunk).items():
                seen.add(title)
                s = score(title, text)
                if not subject_shaped(title, text):
                    continue
                if s["refs"] >= min_refs and s["chars"] >= min_chars and s["image"]:
                    if covered and covered(title):
                        continue
                    scored.append(s)
        if len(scored) >= want * 3:
            break
    scored.sort(key=lambda s: (-s["refs"], -s["chars"]))
    seen_titles, unique = set(), []
    for s in scored:
        if s["title"] in seen_titles:
            continue
        seen_titles.add(s["title"])
        unique.append(s)
    return unique[:want]


def main():
    want = 10
    if "--probe" in sys.argv:
        want = int(sys.argv[sys.argv.index("--probe") + 1])
    covered = None
    if "--skip-made" in sys.argv:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import grow_seeds as gs
        subjects = gs.existing_subjects()
        covered = lambda title: bool(gs.already_covered(title, subjects))
        print("skipping %d subjects the channel has already used" % len(subjects))
    cats = None
    if "--category" in sys.argv:
        cats = [sys.argv[sys.argv.index("--category") + 1]]
    min_refs = int(sys.argv[sys.argv.index("--min-refs") + 1]) if "--min-refs" in sys.argv else MIN_REFS
    depth = int(sys.argv[sys.argv.index("--depth") + 1]) if "--depth" in sys.argv else 1
    budget = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 2500
    print("walking categories for articles with at least %d citations:" % min_refs)
    got = pool(want=want, categories=cats, min_refs=min_refs, covered=covered, depth=depth, budget=budget)
    print("\n%d article(s) with enough citations to carry a story:" % len(got))
    for s in got:
        print("  %-60s %3d refs  %6d chars" % (s["title"][:60], s["refs"], s["chars"]))
    return 0 if got else 3


if __name__ == "__main__":
    sys.exit(main())
