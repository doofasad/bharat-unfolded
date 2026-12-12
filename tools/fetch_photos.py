"""Stage 1b: download episode photos from Wikimedia Commons and check their licences.

In:  episodes/NN/meta.json photos[] (file, page, author, licence)
Out: episodes/NN/photos/<file>, episodes/NN/photos_licences.json, and the media licence gate's
     register (tools/licence_gate.py verify).

Licence handling changed on 12 Dec 2026 (owner policy). The licence is the one on the file's own
Commons page, read from extmetadata here; a seed-sheet value never decides anything. The old
`ALLOW` regex was a prefix match, so "CC BY-NC-SA 4.0" passed because it starts with "CC BY".
There is no prefix matching left: tools/media_policy.py matches the whole normalised licence.

Order of preference, so the daily post is not stopped by a licence decision:
  1. the sheet's own pick, when its licence is auto-approvable (CC0, public domain, CC BY)
  2. a search for the same subject, accepting only auto-approvable candidates whose title covers
     every significant word of the subject (tools/commons_pick.py)
  3. the sheet's own pick when it is CC BY-SA: downloaded, recorded, and put to a human by the gate
  4. anything rejected (NC, ND, unrecognised) stops the run and is never downloaded

Usage: python3 tools/fetch_photos.py episodes/NN [--no-substitute] [--sleep 1.0]
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commons_media as CM
import commons_pick as PICK
import media_policy as MP

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
d = ARGS[0] if ARGS else ""
SUBSTITUTE = "--no-substitute" not in sys.argv
SLEEP = 1.0
for i, a in enumerate(sys.argv):
    if a == "--sleep" and i + 1 < len(sys.argv):
        SLEEP = float(sys.argv[i + 1])
UA = {"User-Agent": "bharat-unfolded-pipeline/1.0"}
if not d:
    print(__doc__)
    sys.exit(2)

meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
out = os.path.join(d, "photos")
os.makedirs(out, exist_ok=True)


def download(url, dest, sha1):
    from urllib.parse import urlsplit
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc != 'upload.wikimedia.org':
        raise ValueError('not a Wikimedia media download')
    if os.path.exists(dest) and CM.matches_bytes(dest, sha1):
        return
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + '.part', 'wb') as f:
                import shutil
                shutil.copyfileobj(r, f)
            if not CM.matches_bytes(dest + '.part', sha1):
                os.unlink(dest + '.part')
                raise ValueError('download does not match the Commons file revision')
            os.replace(dest + '.part', dest)
            return
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 4:
                time.sleep(10 * (attempt + 1))
                continue
            raise


bad = []
rec = []
swaps = []
changed = False
for ph in meta["photos"]:
    page = ph.get("page")
    if not page:
        bad.append("%s: no Commons page" % ph["file"])
        continue
    time.sleep(SLEEP)
    ev = CM.fetch_asset(page)
    if ev["error"]:
        bad.append("%s: %s" % (ph["file"], ev["error"]))
        continue
    verdict = MP.decide(ev["licence"], ph.get("licence"))
    chosen = {"page": page, "evidence": ev, "replaced": None}

    # A rejected licence is final: nothing is downloaded, the run stops.
    if verdict["decision"] == MP.REJECTED:
        bad.append("%s: %s" % (ph["file"], verdict["reason"]))
        continue

    # Prefer an auto-approvable image for the same subject when the sheet's pick is not one.
    if verdict["decision"] != MP.APPROVED and SUBSTITUTE:
        subject = PICK.subject_of(page, ph["file"])
        best = PICK.best_free(subject, sleep=SLEEP)
        if best:
            swaps.append({"slot": ph["file"], "from": page, "from_licence": ev["licence"],
                          "to": best["page"], "to_licence": best["evidence"]["licence"],
                          "subject": subject})
            chosen = {"page": best["page"], "evidence": best["evidence"], "replaced": page}
            verdict = MP.decide(best["evidence"]["licence"])

    ev = chosen["evidence"]
    url = (ev["info"] or {}).get("file_url")
    if not url:
        bad.append("%s: the file page carries no download URL" % ph["file"])
        continue
    dest = os.path.join(out, ph["file"])
    if os.path.basename(ph['file']) != ph['file'] or ph['file'] in ('', '.', '..'):
        bad.append('invalid image filename')
        continue
    download(url, dest, ev['info'].get('sha1'))
    sha = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    artist = ev["creator"] or ph.get("author") or "unknown"
    rec.append({
        "file": ph["file"],
        "file_url": url,
        "commons_page": ev["source"] or chosen["page"],
        "creator": artist,
        "licence": ev["licence"],
        "licence_url": ev["licence_url"],
        "attribution": MP.credit_onscreen(artist, ev["licence"]),
        "decision": verdict["decision"],
        "decision_reason": verdict["reason"],
        "replaced": chosen["replaced"],
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sha256": sha,
    })
    print("ok %s %s %s" % (ph["file"], ev["licence"], verdict["decision"]))

    # Keep meta.json honest: the renderer credits what is in it, and a substituted image must not
    # keep the old page or the old author.
    if chosen["replaced"]:
        ph["page"] = ev["source"] or chosen["page"]
        ph["author"] = artist
        ph["licence"] = ev["licence"]
        ph["source"] = "Wikimedia Commons"
        changed = True

with open(os.path.join(d, "photos_licences.json"), "w", encoding="utf-8") as f:
    json.dump(rec, f, indent=1, ensure_ascii=False)
if changed:
    with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
        f.write("\n")
for s in swaps:
    print("swapped %s: %s (%s) -> %s (%s)" % (s["slot"], s["from"], s["from_licence"],
                                              s["to"], s["to_licence"]))
for b in bad:
    print("FAIL:", b)
print("%d downloaded, %d swapped, %d failed" % (len(rec), len(swaps), len(bad)))
sys.exit(1 if bad else 0)
