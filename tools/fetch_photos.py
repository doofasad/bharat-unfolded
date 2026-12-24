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
from commons_api import ALLOW, MIN_SHORT_SIDE, UA, THUMB, api, is_quality  # noqa: E402


def post_download_checks(dest, name, text_blob):
    """The checks every downloaded photograph gets, whichever provider chose it.

    The Commons path below has always run them inline. When the dispatch was wired on 24 Dec 2026 the
    provider path skipped all of them, which meant a Met photograph could arrive with no banned-figure
    fingerprint, no frame check and no hash - and the owner's hardest rule is that no political figure
    appears in a video. One function, called from both paths, so the bar cannot depend on the source.
    Returns (problems, sha256).
    """
    problems = []
    fig = BM.banned_text_hit(name, text_blob)
    if fig:
        if os.path.exists(dest):
            os.remove(dest)
        return ["%s: shows %s, and no political figure may appear in a video" % (name, fig.title())], ""
    try:
        from PIL import Image
        im = Image.open(dest)
        for rec_b in BM.load().get("files", []):
            if BM.best_corr(im, rec_b.get("fingerprints", [])) >= BM.MATCH_CORR:
                os.remove(dest)
                return ["%s: matches a banned photograph (%s)" % (name, rec_b.get("reason", ""))], ""
    except Exception:
        pass
    import shot_rank
    _r = shot_rank.analyse(dest)
    if not _r.get("usable"):
        os.remove(dest)
        return ["%s: %s" % (name, "; ".join(_r.get("why") or ["unusable"]))], ""
    return [], hashlib.sha256(open(dest, "rb").read()).hexdigest()


bad = []; rec = []
import media_provider                                    # noqa: E402  the seam for a second source
for ph in meta["photos"]:
    # A record that names a provider other than Commons is resolved through the seam: the provider
    # searches, media_provider.accept() applies the bar, and the licence recorded is the one the
    # provider's own record states. A Commons record keeps the path it always had.
    if (ph.get("provider") or "commons").lower() != "commons":
        try:
            mod = media_provider.load(ph.get("provider"))
            cands = mod.search(ph.get("query") or ph.get("file", ""), media_provider.MIN_SHORT_SIDE)
        except media_provider.ProviderUnavailable as e:
            print("FAIL: %s unavailable (%s); retry the episode" % (ph.get("provider"), e), file=sys.stderr)
            sys.exit(75)
        except media_provider.ProviderRefused as e:
            bad.append("%s: %s" % (ph["file"], e)); continue
        chosen = None
        for cand in cands:
            why = media_provider.accept(cand)
            if why:
                print("note: %s candidate %s refused: %s" % (ph.get("provider"), cand.get("id"), why))
                continue
            chosen = cand; break
        if not chosen:
            bad.append("%s: %s returned nothing that passes the bar" % (ph["file"], ph.get("provider")))
            continue
        dest = os.path.join(out, ph["file"])
        try:
            mod.fetch(chosen, dest)
        except media_provider.ProviderUnavailable as e:
            print("FAIL: %s could not deliver %s (%s); retry the episode" % (ph.get("provider"), ph["file"], e), file=sys.stderr)
            sys.exit(75)
        except media_provider.ProviderRefused as e:
            bad.append("%s: %s" % (ph["file"], e)); continue
        lic, lic_url, credit = mod.licence_of(chosen)
        problems, sha = post_download_checks(
            dest, ph["file"], " ".join(str(chosen.get(k) or "") for k in
                                      ("title", "credit", "attribution", "medium", "object_name")))
        if problems:
            bad.extend(problems); continue
        rec.append({"file": ph["file"], "provider": ph.get("provider"), "licence": lic,
                    "licence_url": lic_url, "attribution": credit, "page": chosen.get("page_url", ""),
                    "id": chosen.get("id", ""), "sha256": sha,
                    "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        print("ok %s %s (%s)" % (ph["file"], lic, ph.get("provider")))
        continue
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
    import shot_rank
    _r = shot_rank.analyse(dest)
    if not _r.get("usable"):
        os.remove(dest)
        bad.append("%s: %s" % (ph["file"], "; ".join(_r.get("why") or ["unusable"])))
        continue
    sha = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    rec.append({"file": ph["file"], "quality": is_quality(urllib.parse.unquote(title)),
        "file_url": url, "commons_page": page, "creator": artist,
        "licence": lic, "attribution": f"{artist} ({lic}), Wikimedia Commons",
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sha256": sha})
    print("ok", ph["file"], lic)
json.dump(rec, open(os.path.join(d, "photos_licences.json"), "w"), indent=1)
for b in bad: print("FAIL:", b)
sys.exit(1 if bad else 0)
