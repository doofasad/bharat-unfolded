"""Stage 5: send the approved video to the Shorts Poster (posts public at once for series=bharat).
In:  episodes/NN/final.mp4, meta.json (title), description from tools/make_description.py
Gate: run only with explicit post=yes on the workflow (owner approval per episode).
Needs secrets SHORTS_DRIVE_URL / SHORTS_DRIVE_TOKEN (owner adds them to this repo)."""
import base64, json, os, subprocess, sys, urllib.error, urllib.parse, urllib.request
d = sys.argv[1]
if os.environ.get("CONFIRM_POST") != "yes": print("FAIL: post gate not confirmed (CONFIRM_POST=yes)"); sys.exit(1)
# never publish an episode that the queue already records as posted
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_qpath = os.path.join(_root, "content", "queue.json")
if os.path.exists(_qpath):
    with open(_qpath, encoding="utf-8") as _f:
        _q = json.load(_f)
    for _e in _q.get("episodes", []):
        if _e.get("dir", "").rstrip("/") == d.rstrip("/") and _e.get("status") == "posted":
            print("FAIL: %s is already posted (%s); refusing to publish it again" % (d, _e.get("video_url", "")))
            sys.exit(1)
# The YouTube API path takes over the moment the three OAuth secrets exist; until then the Apps Script
# poster below stays the live path, unchanged.
if all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
    print("posting through the YouTube Data API (resumable)")
    sys.exit(subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                           "post_youtube.py"), d]))

meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
num = os.path.basename(d.rstrip("/")).split("-")[0]
desc = subprocess.check_output([sys.executable, os.path.join(os.path.dirname(__file__), "make_description.py"), d]).decode()
title = meta["title"][:95]
name = f"bharat__{num}__" + "".join(c for c in title.split("|")[0].strip() if c.isascii() and (c.isalnum() or c == " ")).strip()[:40] + ".mp4"
q = urllib.parse.urlencode({"token": os.environ["SHORTS_DRIVE_TOKEN"], "name": name, "test": "0", "series": "bharat", "title": title, "desc": desc})
body = base64.b64encode(open(os.path.join(d, "final.mp4"), "rb").read())
req = urllib.request.Request(os.environ["SHORTS_DRIVE_URL"] + "?" + q, data=body, headers={"Content-Type": "text/plain"})
try:
    r = urllib.request.urlopen(req, timeout=600).read().decode()
except urllib.error.HTTPError as e:
    # the poster answers 400 with a body that says what it refused; without it the run log is blind
    detail = e.read().decode("utf-8", "replace")[:600]
    print("FAIL: the poster refused the upload: HTTP %s %s" % (e.code, detail))
    sys.exit(1)
print(name); print(r[:300])
ok = '"ok":true' in r.replace(" ", "") or '"duplicate":true' in r.replace(" ", "")
sys.exit(0 if ok else 1)
