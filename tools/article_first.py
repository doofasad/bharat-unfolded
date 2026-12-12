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
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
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


def _get(params, tries=5):
    """One Wikipedia API call, with backoff that respects a 429.

    Depth 2 walks hit the API hard enough to be throttled: six calls were lost to 429s in a single
    measurement on 12 Dec 2026, and a lost call is a silently smaller pool. So a 429 is waited out
    properly (Retry-After when the response sends one) instead of being retried a couple of seconds
    later, and the attempt count is higher.
    """
    params = dict(params)
    params.setdefault("format", "json")
    params.setdefault("formatversion", "2")
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": WIKI_UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if attempt == tries:
                print("  wiki call failed: HTTP %s" % e.code)
                return None
            wait = None
            try:
                wait = float(e.headers.get("Retry-After") or 0)
            except (TypeError, ValueError):
                wait = None
            time.sleep(wait if wait and wait <= 120 else min(60, 5 * attempt))
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            if attempt == tries:
                print("  wiki call failed: %s" % str(e)[:120])
                return None
            time.sleep(min(30, 3 * attempt))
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


BROAD_FIRST_WORDS = ("transport", "expressways", "highways", "tourism", "economy", "culture", "history",
                     "education", "health", "list", "geography", "climate", "demographics", "outline",
                     "index", "timeline", "aviation", "railways", "irrigation in", "power in")
# his standing content rules: no religion, no politics, nothing about a living person
NO_SUBJECT_WORDS = ("temple", "mosque", "church", "gurudwara", "shrine", "synagogue", "monastery",
                    "dargah", "masjid", "mandir")


def title_ok(title):
    """Title-only version of the subject filter, cheap enough to run on every cached article."""
    low = (title or "").lower().strip()
    if not low:
        return False
    if not any(w in low for w in WANTED):
        return False
    if low.startswith(BROAD_FIRST_WORDS) or " of india" in low or low.endswith("in india"):
        return False
    # A title that opens with a sector word is an overview of a sector, not one work:
    # "Power sector in Andhra Pradesh", "Solar power in Gujarat", "Transport in India".
    if re.match(r"^(power|solar|wind|nuclear|hydro|rail|road|water|irrigation|aviation|energy|mining)\b", low):
        return False
    if any(w in low for w in NO_SUBJECT_WORDS):
        return False
    if re.search(r"\b(18|19|20)\d\d\b", low):
        return False
    if re.search(r"\b(disaster|collapse|accident|attack|riot|earthquake|flood|scam|election)\b", low):
        return False
    return True


def subject_shaped(title, wikitext):
    """Is this an article about a work, a mission or a structure, rather than a place or a person?"""
    low = (title or "").lower()
    if not title_ok(title):
        return False
    # An event or a list is not a subject: "2022 Morbi bridge collapse", "Bridges in Bihar".
    if re.search(r"\b(bridges|tunnels|dams|ports|airports|power stations|railway lines) in \w", low):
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


def cited_sentences(title, max_n=20):
    """The sentences of an article that carry both a figure and a citation.

    The gate needs the figure to be in the article AND in one of the citations that sentence carries.
    Asking a model to write from the whole article leaves it guessing which figures have a source
    behind them; handing it only these sentences removes the guess. On Mullaperiyar Dam the article
    has 66 sentences with a figure and far fewer with a figure and a citation, and the difference is
    exactly the 15 per cent of rejections that failed the citation half of the gate.
    """
    text = wikitext_batch([title]).get(title, "")
    if not text:
        return []
    out = []
    for para in re.split(r"\n\s*\n", text):
        if para.lstrip().startswith(("==", "{|", "|", "{{Infobox", "{{Infobox")):
            continue
        for sent in re.split(r"(?<=[.!?])\s+", para):
            if not re.search(r"\d", sent):
                continue
            refs = re.findall(r"<ref[^>]*>(.*?)</ref>", sent, flags=re.S | re.I)
            urls = [u for r in refs for u in re.findall(r'https?://[^\s|<>"]+', r)]
            if not urls:
                continue
            clean = re.sub(r"<ref.*?</ref>|<ref[^>]*/>", " ", sent, flags=re.S | re.I)
            clean = re.sub(r"\{\{[^{}]*\}\}", " ", clean)
            clean = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", clean)
            clean = re.sub(r"<[^>]+>", " ", clean)
            clean = html.unescape(re.sub(r"\s+", " ", clean)).strip()
            if len(clean) < 40:
                continue
            # infobox and table rows survive the tag stripping and are not sentences
            if "Infobox" in clean or clean.count("=") >= 2 or clean.startswith(("{|", "|", "!")):
                continue
            out.append({"sentence": clean, "refs": urls[:3]})
            if len(out) >= max_n:
                return out
    return out


# One story per kind of thing per run. Without this the pool is ordered by citation count, airports
# carry the most citations of anything in it, and a run took three airports in a row: on 12 Dec 2026 all
# six accepted stories across two runs were airports. This is a variety rule, not a volume one.
TYPE_WORDS = [
    ("airport", ("airport", "aerodrome", "airbase")),
    ("bridge", ("bridge", "viaduct", "flyover", "setu")),
    ("tunnel", ("tunnel", "underpass")),
    ("dam", ("dam", "barrage", "weir", "reservoir")),
    ("port", ("port", "harbour", "harbor", "dock", "shipyard", "terminal")),
    ("rail", ("railway", "rail", "metro", "train", "locomotive")),
    ("power", ("power station", "power plant", "solar", "wind farm", "nuclear", "hydroelectric", "reactor")),
    ("water", ("canal", "aqueduct", "irrigation", "water supply")),
    ("space", ("satellite", "mission", "launch vehicle", "space")),
    ("heritage", ("fort", "stepwell", "temple", "monument", "world heritage", "observatory", "lighthouse")),
]


def subject_type(title):
    low = (title or "").lower()
    for name, words in TYPE_WORDS:
        if any(w in low for w in words):
            return name
    return "other"


def pick_varied(articles, want, per_type=1):
    """Take at most per_type articles of each kind, in pool order."""
    used, out = {}, []
    for a in articles:
        t = subject_type(a.get("title", ""))
        if used.get(t, 0) >= per_type:
            continue
        used[t] = used.get(t, 0) + 1
        out.append(a)
        if len(out) >= want:
            break
    return out


CACHE = os.path.join(ROOT, "content", "seeds", "article_pool.json")
CACHE_MAX_AGE_HOURS = 30


def _made_filter():
    """The live made-list, so a cached article that has since been used is dropped on load."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import grow_seeds as gs
    subjects = gs.existing_subjects()
    # strict: the pool is filtered before any model is asked, so a made subject slipping through
    # costs a whole attempt. Over-filtering here costs nothing.
    return lambda title: bool(gs.already_covered(title, subjects, strict=True))


def build_cache(path=CACHE, depth=2, budget=4000, min_refs=MIN_REFS):
    """Walk the categories once and write the pool to the repo."""
    covered = _made_filter()
    started = time.time()
    arts = pool(want=2000, categories=CATEGORIES, covered=covered, verbose=False,
                depth=depth, budget=budget, min_refs=min_refs)
    payload = {"built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
               "depth": depth, "min_refs": min_refs, "categories": len(CATEGORIES),
               "seconds": round(time.time() - started, 1), "count": len(arts), "articles": arts}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    print("cache written: %s, %d article(s), depth %d, %.0f s"
          % (path, len(arts), depth, payload["seconds"]))
    return payload


def load_cache(path=CACHE, max_age_hours=CACHE_MAX_AGE_HOURS, covered=None):
    """(articles, note). Articles are re-filtered against the live made-list on every load, so a
    cached article that has since become an episode is dropped rather than offered to the model.
    The note says plainly whether the cache was usable, and why not when it was not."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return [], "no cache file at %s" % path
    arts = d.get("articles") or []
    try:
        built = datetime.fromisoformat(str(d.get("built_at")))
        age_h = (datetime.now(timezone.utc) - built).total_seconds() / 3600.0
    except (TypeError, ValueError):
        return [], "the cache has no usable build time"
    dropped = 0
    arts = [a for a in arts if title_ok(a.get("title", ""))]
    if covered:
        kept = [a for a in arts if not covered(a.get("title", ""))]
        dropped = len(arts) - len(kept)
        arts = kept
    if age_h > max_age_hours:
        return arts, "stale: built %.1f hours ago, limit %d" % (age_h, max_age_hours)
    if not arts:
        return [], "empty: %d cached, %d dropped as already made" % (len(d.get("articles") or []), dropped)
    return arts, "ok: %.1f hours old, %d usable, %d dropped as already made" % (age_h, len(arts), dropped)


def main():
    if "--build-cache" in sys.argv:
        depth = int(sys.argv[sys.argv.index("--depth") + 1]) if "--depth" in sys.argv else 2
        path = sys.argv[sys.argv.index("--cache-path") + 1] if "--cache-path" in sys.argv else CACHE
        payload = build_cache(path=path, depth=depth)
        return 0 if payload["count"] else 3
    if "--show-cache" in sys.argv:
        arts, note = load_cache(covered=_made_filter())
        print("cache: %s" % note)
        for a in arts[:10]:
            print("  %-58s %3d refs" % (a["title"][:58], a["refs"]))
        return 0 if arts else 3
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
