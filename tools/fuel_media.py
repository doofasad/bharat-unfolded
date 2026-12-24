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


def _titles_search(terms):
    d = _commons({"action": "query", "generator": "search",
                  "gsrsearch": " ".join(terms[:4]), "gsrnamespace": 6, "gsrlimit": 20})
    return [p.get("title", "") for p in ((d.get("query") or {}).get("pages") or [])
            if PHOTO_OK.search(p.get("title", ""))]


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


def harvest(art, terms, slug_stem, need=3, config=None, log=print):
    """({videos, photos, illustrations}, trail) in the owner's priority order.

    The size floor is the fuel tank's own and it is stricter than the build gate's 640 px: a
    photograph that clears 1080 on its short side fills a 1080x1920 frame without upscaling, so a
    seed that passes here cannot be refused later for being too small.
    """
    floor = int((config or {}).get("min_short_side") or 0)
    if floor:
        CA.MIN_SHORT_SIDE = floor
    assets = {"videos": [], "photos": [], "illustrations": []}
    trail = []

    def take(kind, titles, limit):
        got = 0
        for title in titles:
            if len(assets[kind]) >= limit:
                break
            if any(title == t.get("title") for t in trail):
                continue
            row, why = inspect(title, slug_stem, len(assets[kind]) + 1, kind)
            if row:
                assets[kind].append(row)
                trail.append({"provider": kind, "title": title, "licence": row["licence"]})
                got += 1
            elif why:
                trail.append({"provider": kind, "title": title, "refused": why})
        log("  %s: %d usable (%d of %d assets so far)"
            % (kind, got, sum(len(v) for v in assets.values()), need))
        return got

    take("videos", _titles_video(art, terms), 2)
    for name, titles in (("article-images", _titles_article(art, PHOTO_OK)),
                         ("commons-category", _titles_category(art)),
                         ("commons-geosearch", _titles_geosearch(art)),
                         ("commons-search", _titles_search(terms))):
        if sum(len(v) for v in assets.values()) >= need:
            break
        got = 0
        for title in titles:
            if len(assets["photos"]) >= 5 or sum(len(v) for v in assets.values()) >= need:
                break
            row, why = inspect(title, slug_stem, len(assets["photos"]) + 1, "photo")
            if row:
                assets["photos"].append(row)
                trail.append({"provider": name, "title": title, "licence": row["licence"]})
                got += 1
            elif why:
                trail.append({"provider": name, "title": title, "refused": why})
        log("  %s: %d usable (%d of %d assets so far)"
            % (name, got, sum(len(v) for v in assets.values()), need))
    if sum(len(v) for v in assets.values()) < need:
        row, why = illustration(" ".join(terms[:4]), config, slug_stem, 1)
        if row:
            assets["illustrations"].append(row)
            trail.append({"provider": "illustration", "title": row["prompt"], "licence": row["licence"]})
            log("  illustration: 1 (%d assets)" % sum(len(v) for v in assets.values()))
        else:
            trail.append({"provider": "illustration", "refused": why})
    return assets, {"trail": trail}
