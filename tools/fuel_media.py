"""The media chain: licensed video first, real photographs next, a labelled illustration last.

Several subjects are refused today for one reason only: the Commons category a proposer looked at
held too few photographs. A category is one view of Commons, not all of it, and a photograph is not
the only asset a Short can use. This walks the sources in the owner's priority order and takes the
first licence-clean asset each one yields:

  1. licensed video      Wikimedia Commons video files (the build's own b-roll fetcher uses the
                         same source, so a clip found here is a clip the build can take)
  2. real photographs    Commons: the files the article itself uses, the categories it belongs to,
                         a place search around the subject, then a full-text search
  3. illustration        a generated picture, only where nothing real exists, labelled as an
                         illustration on screen and in the description and never presented as the
                         subject. Off unless content/fuel/config.json turns it on.

The licence decision is not made here: licence_policy.py owns it, and the size rule is
commons_api's, so a photograph this module accepts is one the build gate also accepts. A seed still
needs at least one real photograph, because the production fetcher downloads photographs from
Commons and nothing else; video and illustration are recorded for the build side, not written into
the photograph rows.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commons_api as CA            # noqa: E402  api(), ALLOW, MIN_SHORT_SIDE, UA
import licence_policy as LP         # noqa: E402  the one licence policy

# The owner, 29 Dec 2026, on what a subject must be able to show: "5 photos or instead animated
# clips or videos". Five real visuals of the actual thing, a clip counting and outranking a still.
# An illustration never counts: it is a drawing of the subject, not the subject.
MIN_VISUALS = 5

# The audit the owner asked for on 31 Dec 2026 changed the bar for one shape only: an explainer is
# drawn, not photographed, so its bar is zero photographs and the drawing carries the frame. A history
# is still built from five. What this costs, stated plainly: on an explainer with no photograph the
# licence gate has nothing to inspect, so the episode carries no licence risk and no photograph either.
# That is acceptable only because the frame gate and the motion check hold the drawn beats instead.
EXPLAINER_SHAPE = "mechanism"


def visuals_needed(shape=None):
    """How many real visuals the bar asks for, by the shape of the seed.

    A mechanism explainer is drawn, so photography is optional support and its absence is not a
    blocker. Anything else, including a history and an unknown shape, keeps the five-visual bar.
    """
    return 0 if str(shape or "").strip() == EXPLAINER_SHAPE else MIN_VISUALS

COMMONS = "https://commons.wikimedia.org/w/api.php"
PHOTO_OK = re.compile(r"\.(jpe?g|png)$", re.I)
VIDEO_OK = re.compile(r"\.(webm|ogv|mp4)$", re.I)
DRAW = "https://image.pollinations.ai/prompt/"


def _commons(params, tries=3):
    params = dict(params, format="json", formatversion="2")
    url = COMMONS + "?" + urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=CA.UA), timeout=40) as r:
                return json.load(r)
        except Exception:                      # noqa: BLE001 - a provider that fails is a miss
            if attempt < tries - 1:
                time.sleep(6 * (attempt + 1))
    return {}


def _strip(html):
    return re.sub(r"<[^>]*>", "", html or "").strip()


def inspect(title, slug_stem, index, kind="photo"):
    """(asset row, None) for a usable Commons file, or (None, why not)."""
    url, em, too_small = CA.api(title)
    if too_small:
        return None, too_small
    if url is None:
        return None, "no file behind %s" % title
    em = em or {}
    licence = _strip((em.get("LicenseShortName") or {}).get("value", ""))
    why = LP.reason(licence)
    if why:
        return None, "%s: %s" % (title, why)
    author = _strip((em.get("Artist") or {}).get("value", ""))[:60]
    if not author:
        return None, "%s: no author recorded" % title
    desc = _strip((em.get("ImageDescription") or {}).get("value", ""))[:200]
    try:                                        # a political figure may not appear in a video
        import banned_media as BM
        if BM.banned_text_hit(title, urllib.parse.unquote(title), author, desc):
            return None, "%s: shows a political figure" % title
    except Exception:                           # noqa: BLE001 - the fetch gate re-checks anyway
        pass
    bare = urllib.parse.unquote(title.split(":", 1)[-1]).replace(" ", "_")
    ext = ".png" if bare.lower().endswith(".png") else (".webm" if kind == "video" else ".jpg")
    row = {
        "kind": kind,
        "file": "%s_%d%s" % (slug_stem, index, ext),
        "commons_page": "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(
            title.split(":", 1)[-1].replace(" ", "_"), safe="(),!-_."),
        "author": author,
        "licence": licence,
        "subject": desc[:90] or urllib.parse.unquote(title.split(":", 1)[-1])[:90],
        "publisher": "",
        "policy_url": "",
    }
    return row, None


def _titles_article(art, pattern):
    return ["File:" + i for i in art.get("images") or [] if pattern.search(i or "")]


def _titles_video(art, terms):
    out = _titles_article(art, VIDEO_OK)
    if out:
        return out
    d = _commons({"action": "query", "generator": "search",
                  "gsrsearch": "%s filetype:video" % " ".join(terms[:3]),
                  "gsrnamespace": 6, "gsrlimit": 12})
    return [p.get("title", "") for p in ((d.get("query") or {}).get("pages") or [])
            if VIDEO_OK.search(p.get("title", ""))]


def _titles_category(art):
    out = []
    for cat in (art.get("categories") or [])[:6]:
        if not cat or re.search(r"webarchive|cs1|use dmy|articles|all articles|wikipedia", cat, re.I):
            continue
        d = _commons({"action": "query", "list": "categorymembers",
                      "cmtitle": "Category:" + cat, "cmtype": "file", "cmlimit": 40})
        for m in (d.get("query") or {}).get("categorymembers") or []:
            if PHOTO_OK.search(m.get("title", "")):
                out.append(m["title"])
        if len(out) >= 20:
            break
    return out


def _titles_geosearch(art):
    d = _commons({"action": "query", "prop": "coordinates", "titles": art["title"]})
    pages = (d.get("query") or {}).get("pages") or []
    coords = (pages[0].get("coordinates") if pages else None) or []
    if not coords or coords[0].get("lat") is None:
        return []
    d = _commons({"action": "query", "list": "geosearch",
                  "gscoord": "%s|%s" % (coords[0]["lat"], coords[0]["lon"]),
                  "gsradius": 10000, "gsnamespace": 6, "gslimit": 40})
    return [g["title"] for g in (d.get("query") or {}).get("geosearch") or []
            if PHOTO_OK.search(g.get("title", ""))]


def _titles_search(terms, pattern=None):
    """One Commons search. No looping: if this does not find it, the subject is not there."""
    pattern = pattern or PHOTO_OK
    d = _commons({"action": "query", "generator": "search",
                  "gsrsearch": " ".join(terms[:4]), "gsrnamespace": 6, "gsrlimit": 20})
    return [p.get("title", "") for p in ((d.get("query") or {}).get("pages") or [])
            if pattern.search(p.get("title", ""))]


# A file can be licence-clean, large enough, and not the subject: a location map of the country, a
# railway company's logo, a different railway's locomotive. Until 28 Dec 2026 nothing checked, and the
# 2022 Morbi bridge collapse was about to be illustrated with India_relief_location_map.jpg. The check
# is deliberately blunt: a file has to look like a photograph and carry a word that ties it to the
# subject, or it is refused with a reason that reaches the log.
NOT_THE_SUBJECT = re.compile(r"\b(maps?|locator|location|relief|topograph\w*|logo|logos|flag|flags|"
                             r"coat of arms|seal|emblem|diagram|chart|graph|screenshot|icon|symbol|"
                             r"banner|poster|stamp|svg|blank|outline)\b", re.I)
SUBJECT_STOP = {"the", "and", "for", "with", "from", "india", "indian", "collapse", "collapsed",
                "disaster", "fire", "dam", "building", "bridge", "rail", "railway", "school",
                "flight", "attack", "bombing", "accident", "crash", "flood", "quake", "earthquake"}


def _subject_words(subject):
    return [w for w in re.findall(r"[A-Za-z]{4,}", subject or "") if w.lower() not in SUBJECT_STOP]


def _stem_hit(word, hay):
    """A word, or its first five letters, anywhere in the haystack: Penicillin finds Penicillium."""
    w = (word or "").lower()
    if not w:
        return False
    if w in hay:
        return True
    return len(w) >= 5 and w[:5] in hay


def _file_about(title):
    """The file's own description and Commons categories.

    The categories are the tie that works: the Kaleshwaram pump house is filed under "Kaleshwaram Lift
    Irrigation Project", the step well at Chand Baori under "Chand Baori", while a Burlington Northern
    locomotive is filed under its railway and a Continental DC-10 under its airport. Two calls, because
    imageinfo does not return categories.
    """
    bits = []
    try:
        d = _commons({"action": "query", "prop": "imageinfo", "iiprop": "extmetadata", "titles": title})
        pages = (d.get("query") or {}).get("pages") or []
        if pages:
            md = (pages[0].get("imageinfo") or [{}])[0].get("extmetadata") or {}
            bits += [str((md.get(k) or {}).get("value", "")) for k in ("ImageDescription", "ObjectName")]
    except Exception:                                    # noqa: BLE001 - a miss, not a crash
        pass
    try:
        d = _commons({"action": "query", "prop": "categories", "cllimit": "max", "titles": title})
        pages = (d.get("query") or {}).get("pages") or []
        if pages:
            bits += [c.get("title", "").replace("Category:", "") for c in (pages[0].get("categories") or [])]
    except Exception:                                    # noqa: BLE001 - a miss, not a crash
        pass
    return " ".join(b for b in bits if b)


def subject_match(title, subject, about="", from_article=False):
    """(True, None) when the file is a photograph of this subject.

    The name decides the refusals that are never photographs (a map, a logo, a diagram). The subject
    tie is judged on the name OR the file's own description and categories: the Kaleshwaram pump house
    is "Lakshmi Pumphouse", the step well at Chand Baori is "Abhaneri Step Well", and a check that
    refuses those is the same failure as one that accepts a map, pointing the other way.
    """
    name = str(title or "").replace("File:", "").replace("_", " ")
    hit = NOT_THE_SUBJECT.search(name)
    if hit:
        return False, "not a photograph of the subject: the name says %r" % hit.group(0)
    # Provenance is not a tie. An article embeds related files, not only its subject: Piper Alpha's
    # article carries a man-overboard boat, Air France 4590's carries a Continental DC-10 at Oita. The
    # subject has to appear in the file's name, its description or its Commons categories, whichever
    # way the file was found. from_article is kept in the signature so a caller can still log it.
    words = _subject_words(subject)
    if words:
        hay = (name + " " + str(about or "")).lower()
        if not any(_stem_hit(w, hay) for w in words):
            return False, ("nothing in the file's name, description or categories ties it to the "
                           "subject (%s)" % ", ".join(words[:4]))
    return True, None


def illustration(subject, config, slug_stem, index):
    """A generated picture, labelled as an illustration. Only when the config allows it."""
    if not (config or {}).get("allow_illustration"):
        return None, "illustration is off in content/fuel/config.json"
    prompt = ("editorial illustration, no text, no faces, %s, plain background, "
              "documentary style" % subject)[:300]
    url = DRAW + urllib.parse.quote(prompt) + "?width=1024&height=1024&nologo=true"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-unfolded-fuel/1.0"}),
                                    timeout=90) as r:
            data = r.read()
        if len(data) < 8000 or not data[:2] == b"\xff\xd8":
            return None, "the illustration service returned no picture"
    except Exception as e:                      # noqa: BLE001 - a provider that fails is a miss
        return None, "the illustration service failed (%s)" % type(e).__name__
    return {
        "kind": "illustration",
        "file": "%s_ill_%d.jpg" % (slug_stem, index),
        "commons_page": "",
        "author": "AI-generated illustration",
        "licence": "AI-generated illustration, labelled",
        "subject": subject[:90],
        "publisher": "",
        "policy_url": "",
        "prompt": prompt,
        "label": "Illustration, not a photograph of the subject",
        "bytes": len(data),
    }, None


def real_visuals(assets):
    """The visuals that count toward the bar: real photographs and real clips of the subject.
    An illustration is a drawing of the thing, not the thing, so it never counts."""
    return len(assets.get("photos") or []) + len(assets.get("videos") or [])


def bar_met(assets, need=None, shape=None):
    if need is None:
        need = visuals_needed(shape)
    return real_visuals(assets) >= need


def selftest():
    five_photos = {"photos": [1, 2, 3, 4, 5], "videos": [], "illustrations": []}
    assert bar_met(five_photos), "five photographs must meet the bar"
    four = {"photos": [1, 2, 3, 4], "videos": [], "illustrations": []}
    assert not bar_met(four), "four visuals must not meet a five bar"
    mixed = {"photos": [1, 2, 3], "videos": [1, 2], "illustrations": []}
    assert bar_met(mixed), "three photographs and two clips must meet the bar"
    drawn = {"photos": [1, 2, 3], "videos": [], "illustrations": [1, 2, 3]}
    assert not bar_met(drawn), "illustrations must never count toward the bar"
    assert real_visuals(mixed) == 5, "clips and photographs count together"
    assert visuals_needed("mechanism") == 0, "an explainer is drawn, so its bar is zero"
    assert visuals_needed(None) == MIN_VISUALS, "an unknown shape keeps the five bar"
    assert visuals_needed("history") == MIN_VISUALS, "a history keeps the five bar"
    assert bar_met({"photos": [], "videos": [], "illustrations": []}, shape="mechanism"), \
        "an explainer with no photograph meets its own bar"
    assert not bar_met({"photos": [], "videos": [], "illustrations": []}), \
        "an empty history does not meet the five bar"
    print("media bar selftest: %d real visuals are the bar, clips count, illustrations never do"
          % MIN_VISUALS)


def harvest(art, terms, slug_stem, need=None, config=None, log=print, shape=None):
    """({videos, photos, illustrations}, trail) in the owner's priority order, cheaply.

    One search for the subject, one for the event terms, and the files the article already carries,
    video first: a clip of the subject outranks a still of it. Nothing is iterated: if those do not
    produce the assets the bar asks for, the subject has no picture on Commons that more queries
    would find. Every Commons API call is counted and reported, so
    the cost of a dead candidate is visible in the log.
    """
    floor = int((config or {}).get("min_short_side") or 0)
    if need is None:
        need = visuals_needed(shape)
    if floor:
        CA.MIN_SHORT_SIDE = floor
    calls = {"n": 0}
    real_commons = _commons

    def counted(params, tries=3):
        calls["n"] += 1
        return real_commons(params, tries)

    globals()["_commons"] = counted
    assets = {"videos": [], "photos": [], "illustrations": []}
    trail = []
    try:
        video_files = _titles_article(art, VIDEO_OK)
        if not video_files:
            video_files = _titles_search(terms[:3], pattern=VIDEO_OK)
        for title in video_files[:4]:
            row, why = inspect(title, slug_stem, len(assets["videos"]) + 1, "video")
            if row:
                assets["videos"].append(row)
                trail.append({"provider": "video", "title": title, "licence": row["licence"]})
            elif why:
                trail.append({"provider": "video", "title": title, "refused": why})

        candidates = _titles_article(art, PHOTO_OK)[:8]
        trail.append({"provider": "article", "found": len(candidates)})
        first = [t for t in _titles_search(terms[:4]) if t not in candidates]
        trail.append({"provider": "search", "terms": " ".join(terms[:4]), "found": len(first)})
        candidates += first
        if not candidates:
            # A zero has to mean nothing exists, not nothing was found that time. Until 28 Dec 2026
            # this module had a category provider and a geosearch provider that harvest never called,
            # and one search, so a single empty result discarded a subject a second look finds: 2013
            # Thane gave one photograph on one probe and none on the next, ten minutes apart. The
            # other views of Commons are asked only when the first two come back empty, so a normal
            # subject costs nothing extra.
            for name, ask in (
                    ("category", lambda: _titles_category(art)),
                    ("geosearch", lambda: _titles_geosearch(art)),
                    ("search_short", lambda: _titles_search(terms[:2]))):
                try:
                    extra = ask()
                except Exception as exc:                      # noqa: BLE001 - a miss, not a crash
                    trail.append({"provider": name, "error": type(exc).__name__})
                    continue
                fresh = [t for t in extra if t not in candidates]
                trail.append({"provider": name, "found": len(fresh)})
                candidates += fresh
                if candidates:
                    break
        subject = terms[0] if terms else ""
        from_article = set(_titles_article(art, PHOTO_OK))
        for title in candidates:
            if real_visuals(assets) >= need or len(assets["photos"]) >= need:
                break
            ok, why = subject_match(title, subject, _file_about(title),
                                    from_article=title in from_article)
            if not ok:
                # one look at the file's own description before refusing it for its name
                ok, why = subject_match(title, subject, _file_about(title))
            if not ok:
                trail.append({"provider": "photo", "title": title, "refused": why})
                continue
            row, why = inspect(title, slug_stem, len(assets["photos"]) + 1, "photo")
            if row:
                assets["photos"].append(row)
                trail.append({"provider": "photo", "title": title, "licence": row["licence"]})
            elif why:
                trail.append({"provider": "photo", "title": title, "refused": why})
        log("  commons: %d usable photograph(s), %d video, %d API call(s); providers: %s"
            % (len(assets["photos"]), len(assets["videos"]), calls["n"],
               ", ".join("%s=%s" % (t["provider"], t.get("found", t.get("refused", t.get("error", "?"))))
                         for t in trail if "found" in t or "error" in t) or "none"))
        if sum(len(v) for v in assets.values()) < need:
            row, why = illustration(" ".join(terms[:4]), config, slug_stem, 1)
            if row:
                assets["illustrations"].append(row)
                trail.append({"provider": "illustration", "title": row["prompt"],
                              "licence": row["licence"]})
            else:
                trail.append({"provider": "illustration", "refused": why})
    finally:
        globals()["_commons"] = real_commons
    return assets, {"trail": trail, "commons_calls": calls["n"]}
