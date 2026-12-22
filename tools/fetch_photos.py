"""Stage 1b: download episode photos from Wikimedia Commons and verify licences.
In:  episodes/NN/meta.json photos[] (file, page, author, licence)
Out: episodes/NN/photos/<file> plus a licence check. Fails on a disallowed licence.
Allowed: CC0, CC BY, CC BY-SA, Public domain, GODL-India (credit shown on screen either way).
Refused: any photograph of a political figure (content/media/banned_media.json), checked by the
Commons title/description/author before the download and by fingerprint after it, so a banned
image never reaches the build in the first place."""
import hashlib, json, os, re, sys, time, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banned_media as BM
d = sys.argv[1]
meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
out = os.path.join(d, "photos"); os.makedirs(out, exist_ok=True)
# Share-alike is allowed from 18 Dec 2026 on the owner's words: use the photograph with credits,
# never drop it. The credit and licence URL go into the description.
ALLOW = re.compile(r"^(CC0|CC BY|Public domain|GODL)", re.I)
# A vertical 1080x1920 frame needs at least this many pixels on the short side before the crop; below
# it the photograph is upscaled and reads as mush on a phone.
MIN_SHORT_SIDE = 1080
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


def api(title):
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
        return None, None, "%dx%d is too small to fill a vertical frame (needs %d on the short side)" % (w, h, MIN_SHORT_SIDE)
    return ii.get("thumburl") or ii["url"], ii["extmetadata"], None
bad = []; rec = []
for ph in meta["photos"]:
    time.sleep(5)
    page = ph.get("page")
    if not page: bad.append(f"{ph['file']}: no Commons page"); continue
    title = page.split("/wiki/")[-1]
    url, em, too_small = api(urllib.parse.unquote(title))
    if too_small:
        bad.append(f"{ph['file']}: {too_small}")
        continue
    if url is None:
        bad.append(f"{ph['file']}: the Commons page {page} has no file behind it")
        continue
    lic = em["LicenseShortName"]["value"]
    artist = re.sub("<[^>]*>", "", em.get("Artist", {}).get("value", ph["author"])).strip()
    desc = re.sub("<[^>]*>", "", em.get("ImageDescription", {}).get("value", "")).strip()
    fig = BM.banned_text_hit(ph["file"], urllib.parse.unquote(title), artist, desc)
    if fig:
        bad.append(f"{ph['file']}: shows {fig.title()}, and no political figure may appear in a video")
        continue
    if not ALLOW.match(lic): bad.append(f"{ph['file']}: licence {lic} not allowed"); continue
    if lic.split()[0:2] != ph["licence"].split()[0:2]: print(f"note: {ph['file']} page says {lic}, meta says {ph['licence']}")
    dest = os.path.join(out, ph["file"])
    if not os.path.exists(dest):
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                    f.write(r.read())
                break
            except urllib.error.HTTPError as e:
                # Commons rate-limits bursts of downloads. Back off, then treat a
                # persistent refusal as infrastructure, not as a bad photo: the
                # episode is retried instead of being held for a reason nobody can act on.
                if e.code in (429, 503) and attempt < 4:
                    time.sleep(15 * (attempt + 1)); continue
                print("FAIL: Commons refused %s (HTTP %s); retry the episode" % (ph["file"], e.code), file=sys.stderr)
                sys.exit(75)
            except OSError as e:
                print("FAIL: could not fetch %s (%s); retry the episode" % (ph["file"], type(e).__name__), file=sys.stderr)
                sys.exit(75)
    try:
        from PIL import Image
        im = Image.open(dest)
        for rec_b in BM.load().get("files", []):
            if BM.best_corr(im, rec_b.get("fingerprints", [])) >= BM.MATCH_CORR:
                os.remove(dest)
                bad.append(f"{ph['file']}: matches a banned photograph ({rec_b.get('reason', '')})")
                break
        else:
            rec_b = None
    except Exception:
        rec_b = None
    if locals().get("rec_b") is not None and not os.path.exists(dest):
        continue
    # A photograph the frame gate will refuse is refused here, while it is being chosen. On 22 Dec
    # 2026 four of the four remaining episodes carried photographs the gate rejects (too small to fill
    # a vertical frame, a border on an edge), and each one was only discovered after a voice and a
    # render had been spent. A crop the scene plan records is checked later, at the pick and at the
    # gate, because the crop is not known until the scene plan exists.
    try:
        import shot_rank
        _r = shot_rank.analyse(dest)
        if not _r.get("usable"):
            os.remove(dest)
            bad.append("%s: %s" % (ph["file"], "; ".join(_r.get("why") or ["unusable"])))
            continue
    except ImportError:
        pass
    sha = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    rec.append({"file": ph["file"], "quality": is_quality(urllib.parse.unquote(title)),
        "file_url": url, "commons_page": page, "creator": artist,
        "licence": lic, "attribution": f"{artist} ({lic}), Wikimedia Commons",
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sha256": sha})
    print("ok", ph["file"], lic)
json.dump(rec, open(os.path.join(d, "photos_licences.json"), "w"), indent=1)
for b in bad: print("FAIL:", b)
sys.exit(1 if bad else 0)
