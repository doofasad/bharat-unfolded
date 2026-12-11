"""Stage 5: publish the approved video to YouTube (public at once for series=bharat).

Two paths, and only one of them is chosen automatically:

  YouTube Data API   used whenever YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN all exist.
                     Resumable upload from the runner, about three seconds for a 43 MB file.
  Apps Script poster  a manual rescue only. It inlines the whole video as base64 in one request and
                     hung for 30 minutes on a 43.7 MB file on 11 Dec 2026, and it has never succeeded
                     above 32 MB. It runs only when ALLOW_APPS_SCRIPT_POSTER=yes is set on purpose.

If the YouTube credentials are incomplete this refuses to post and names the missing secret. The old
behaviour - silently falling back to the poster - is how a run burned half an hour and a whole build
on 11 Dec 2026 while looking like it was working.

In:  episodes/NN/final.mp4, meta.json (title), description from tools/make_description.py
Gate: run only with explicit post=yes on the workflow (owner approval per episode).
Needs: YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN, or SHORTS_DRIVE_URL / SHORTS_DRIVE_TOKEN
       plus ALLOW_APPS_SCRIPT_POSTER=yes for the rescue path."""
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
# The YouTube API path is the only one chosen automatically. The Apps Script poster below is a rescue
# path that has to be asked for by name, because falling back to it silently is what cost half an hour
# and a full build on 11 Dec 2026.
YT_KEYS = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
_missing = [k for k in YT_KEYS if not os.environ.get(k)]
if not _missing:
    print("posting through the YouTube Data API (resumable)")
    sys.exit(subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                           "post_youtube.py"), d]))
if os.environ.get("ALLOW_APPS_SCRIPT_POSTER") != "yes":
    print("FAIL: not posting. The YouTube credentials are incomplete: missing %s. The Apps Script poster is "
          "no longer chosen automatically, because it is the path that hung for 30 minutes on a 43.7 MB file "
          "on 11 Dec 2026 and has never succeeded above 32 MB. Set the missing secret (see YOUTUBE-SETUP.md), "
          "or for a deliberate manual rescue set ALLOW_APPS_SCRIPT_POSTER=yes." % ", ".join(_missing))
    sys.exit(1)
for _k in ("SHORTS_DRIVE_URL", "SHORTS_DRIVE_TOKEN"):
    if not os.environ.get(_k):
        print("FAIL: ALLOW_APPS_SCRIPT_POSTER=yes was set, but %s is missing, so the poster cannot be used "
              "either. Nothing was posted." % _k)
        sys.exit(1)
print("WARNING: the YouTube credentials are incomplete (missing %s) and ALLOW_APPS_SCRIPT_POSTER=yes asks for "
      "the Apps Script poster. This is the rescue path, not the normal one." % ", ".join(_missing))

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
