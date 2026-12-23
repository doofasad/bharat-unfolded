"""Wikimedia Commons lookups shared by the fetcher and the seed preflight.

The size, licence and quality rules live here so the draft can ask the same questions before the
writer is paid that the fetcher asks when it downloads (22 Dec 2026).
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

# Share-alike is allowed from 18 Dec 2026 on the owner's words: use the photograph with credits,
# never drop it. The credit and licence URL go into the description.
ALLOW = re.compile(r"^(CC0|CC BY|Public domain|GODL)", re.I)
# The smallest photograph worth downloading. THUMB below is 1600, so a 3:2 landscape arrives at
# 1600x1066 and a 16:9 at 1600x900; both are sharp enough for a two-second Ken Burns crop. The number
# was 1080 for a few hours on 22 Dec 2026, which would have refused almost every landscape in the
# library. 640 is the same line tools/shot_rank.py draws, so the fetcher and the gate now agree.
MIN_SHORT_SIDE = 640
UA = {"User-Agent": "bharat-unfolded-pipeline/1.0"}
THUMB = 1600  # Wikimedia asks for a listed thumbnail size rather than the full original


QUALITY_CATS = ("quality images", "featured pictures")


def is_quality(title):
    """Is this one of Commons' own Quality or Featured images? A preference, never a requirement.

    Quality and Featured images are reviewed by contributors for composition and resolution,
    so they are far more likely to survive a vertical crop. Recorded rather than enforced: a subject
    may have no reviewed photograph at all, and a good ordinary one beats nothing.
    """
    q = urllib.parse.urlencode({"action": "query", "titles": title, "prop": "categories",
                                "cllimit": "max", "format": "json"})
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://commons.wikimedia.org/w/api.php?" + q, headers=UA), timeout=60))
        page = next(iter(r["query"]["pages"].values()))
        cats = [c.get("title", "").lower() for c in page.get("categories", [])]
    except Exception:                              # noqa: BLE001 - a preference must never fail a run
        return False
    return any(any(qc in c for qc in QUALITY_CATS) for c in cats)


CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "content", "commons_cache.json")
CACHE_DAYS = 30


def _cache_read():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _cache_write(cache):
    try:
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=0, sort_keys=True)
            f.write("\n")
    except OSError:
        pass


def cached(title, record):
    """Remember what Commons said about a file, so a resumed run does not ask again.

    Commons rate-limits the query API hard: a burst from one address earns 429s and a resumed
    harvest that re-asks for the same fifty titles earns them again. The record is the licence, the
    creator, the size and the thumbnail, which is everything the seed and the fetcher need.
    """
    cache = _cache_read()
    cache[title] = dict(record, checked_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    _cache_write(cache)


def from_cache(title):
    rec = _cache_read().get(title)
    if not rec:
        return None
    try:
        when = time.mktime(time.strptime(rec.get("checked_at", ""), "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return None
    if (time.time() - when) > CACHE_DAYS * 86400:
        return None
    return rec


def api(title):
    hit = from_cache(title)
    if hit is not None:
        if hit.get("refused"):
            return None, None, hit["refused"]
        return hit.get("thumburl"), hit.get("extmetadata"), None
    q = urllib.parse.urlencode({"action":"query","titles":title,"prop":"imageinfo",
        "iiprop":"url|size|extmetadata","iiextmetadatafilter":"LicenseShortName|Artist|ImageDescription",
        "iiurlwidth":THUMB,"format":"json"})
    # Commons rate-limits the query API as well as the downloads. Back off, then treat a
    # persistent refusal as infrastructure so the episode is retried instead of held.
    for attempt in range(5):
        try:
            r = json.load(urllib.request.urlopen(
                urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+q, headers=UA), timeout=60))
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 4:
                time.sleep(15 * (attempt + 1)); continue
            print("FAIL: Commons API refused %s (HTTP %s); retry the episode" % (title, e.code), file=sys.stderr)
            sys.exit(75)
        except OSError as e:
            print("FAIL: Commons API unreachable (%s); retry the episode" % type(e).__name__, file=sys.stderr)
            sys.exit(75)
    p = next(iter(r["query"]["pages"].values()))
    # A seed can name a Commons page that has no file behind it any more: renamed, deleted, or a
    # page title the seed guessed. On 15 Dec 2026 43-pslv-c37's second entry did exactly that and
    # the KeyError killed the whole fetch, so the episode's other photographs were never checked.
    # That is a bad photograph with a reason, not a crash: report it and carry on with the rest.
    if "imageinfo" not in p or not p["imageinfo"]:
        cached(title, {"refused": "no file behind this Commons page"})
        return None, None, None
    ii = p["imageinfo"][0]
    # The frame gate needs a photograph that can fill a vertical 1080x1920 frame. Commons hands back
    # the real size before anything is downloaded, so a picture that is too small is refused here,
    # where a better one can still be chosen, instead of after a voice has been bought. On 22 Dec 2026
    # 11 of the 24 refused photographs in the repo were too small: two 1289x156 logos, a 346x571
    # portrait, an 800x600 news shot.
    try:
        w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
    except (TypeError, ValueError):
        w = h = 0
    if w and h and min(w, h) < MIN_SHORT_SIDE:
        reason = "%dx%d is too small to fill a vertical frame (needs %d on the short side)" % (w, h, MIN_SHORT_SIDE)
        cached(title, {"refused": reason, "width": w, "height": h})
        return None, None, reason
    cached(title, {"thumburl": ii.get("thumburl") or ii["url"], "extmetadata": ii["extmetadata"],
                   "width": w, "height": h})
    return ii.get("thumburl") or ii["url"], ii["extmetadata"], None
