"""Stage 1b: download episode photos from Wikimedia Commons and verify licences.
In:  episodes/NN/meta.json photos[] (file, page, author, licence)
Out: episodes/NN/photos/<file> plus a licence check. Fails on a disallowed licence.
Allowed: CC0, CC BY, CC BY-SA, Public domain, GODL-India (credit shown on screen either way)."""
import json, os, re, sys, time, urllib.request, urllib.parse
d = sys.argv[1]
meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
out = os.path.join(d, "photos"); os.makedirs(out, exist_ok=True)
ALLOW = re.compile(r"^(CC0|CC BY|CC BY-SA|Public domain|GODL)", re.I)
UA = {"User-Agent": "bharat-unfolded-pipeline/1.0"}
def api(title):
    q = urllib.parse.urlencode({"action":"query","titles":title,"prop":"imageinfo",
        "iiprop":"url|extmetadata","iiextmetadatafilter":"LicenseShortName","format":"json"})
    r = json.load(urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+q, headers=UA), timeout=60))
    p = next(iter(r["query"]["pages"].values()))
    ii = p["imageinfo"][0]
    return ii["url"], ii["extmetadata"]["LicenseShortName"]["value"]
bad = []
for ph in meta["photos"]:
    time.sleep(3)
    page = ph.get("page")
    if not page: bad.append(f"{ph['file']}: no Commons page"); continue
    title = page.split("/wiki/")[-1]
    url, lic = api(urllib.parse.unquote(title))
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
                if e.code == 429 and attempt < 4: time.sleep(10 * (attempt + 1)); continue
                raise
    print("ok", ph["file"], lic)
for b in bad: print("FAIL:", b)
sys.exit(1 if bad else 0)
