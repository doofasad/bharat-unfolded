#!/usr/bin/env python3
"""Fetch permissive short video B-roll clips for an episode (Wikimedia Commons + optional Pexels).

Writes up to 2 clips into episodes/<slug>/broll/ and records attribution in broll_licences.json.
Exits 0 even when no video is found, so missing video B-roll never blocks a daily episode.

Usage: python3 tools/fetch_broll.py episodes/NN-slug [--max 2]
"""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banned_media as BM
from commons_api import ALLOW, UA

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
VIDEO_EXT = (".webm", ".ogv", ".mp4")
MAX_BYTES = 20 * 1024 * 1024  # 20 MB cap so clips never blow runner disk or GitHub limits


def _has_black_frames(path):
    """True when sampled frames from the first 4s have black/near-black frames (mean < 12)."""
    import subprocess
    import numpy as np
    from PIL import Image
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-t", "4.0", "-vf", "fps=2,scale=160:90",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True,
    )
    if p.returncode != 0 or len(p.stdout) < 160 * 90:
        return True
    stride = 160 * 90
    frames = [np.frombuffer(p.stdout[i:i + stride], dtype=np.uint8)
              for i in range(0, len(p.stdout) - stride + 1, stride)]
    if not frames:
        return True
    black_ratio = sum(1 for f in frames if float(f.mean()) < 12.0) / len(frames)
    return black_ratio > 0.02


def _search_commons_videos(query, limit=8):
    q = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:video",
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime",
        "format": "json",
    })
    req = urllib.request.Request(f"{COMMONS_API}?{q}", headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        url = ii.get("url") or ""
        mime = ii.get("mime") or ""
        if not url or ("video" not in mime and not url.lower().endswith(VIDEO_EXT)):
            continue
        if int(ii.get("size") or 0) > MAX_BYTES:
            continue
        em = ii.get("extmetadata") or {}
        lic = (em.get("LicenseShortName") or {}).get("value", "")
        if not ALLOW.match(lic):
            continue
        artist = re.sub("<[^>]*>", "", (em.get("Artist") or {}).get("value", "Wikimedia Commons")).strip() or "Wikimedia Commons"
        desc = re.sub("<[^>]*>", "", (em.get("ImageDescription") or {}).get("value", "")).strip()
        title = p.get("title") or ""
        if BM.banned_text_hit(title, artist, desc):
            continue
        w, h = int(ii.get("width") or 0), int(ii.get("height") or 0)
        if min(w, h) < 480:
            continue
        out.append({
            "source": "commons",
            "title": title,
            "url": url,
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "creator": artist,
            "licence": lic,
            "ext": os.path.splitext(url.split("?")[0])[1].lower() or ".webm",
        })
    return out


def _search_pexels_videos(query, limit=4):
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    q = urllib.parse.urlencode({"query": query, "orientation": "portrait", "per_page": str(limit)})
    req = urllib.request.Request(f"https://api.pexels.com/videos/search?{q}",
                                 headers={"Authorization": key, "User-Agent": UA["User-Agent"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    out = []
    for v in data.get("videos") or []:
        if int(v.get("duration") or 0) < 2:
            continue
        files = [f for f in (v.get("video_files") or []) if f.get("link") and int(f.get("width") or 0) >= 720]
        if not files:
            continue
        files.sort(key=lambda f: abs(int(f.get("width") or 0) - 1080))
        user = (v.get("user") or {}).get("name") or "Pexels"
        out.append({
            "source": "pexels",
            "title": f"pexels-{v.get('id')}",
            "url": files[0]["link"],
            "page": v.get("url") or "https://www.pexels.com",
            "creator": user,
            "licence": "Pexels License",
            "ext": ".mp4",
        })
    return out


def _search_nasa_videos(query, limit=4):
    """NASA Image and Video Library: 100% Public Domain, no API key required."""
    q = urllib.parse.urlencode({"q": query, "media_type": "video"})
    req = urllib.request.Request(f"https://images-api.nasa.gov/search?{q}", headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    items = (data.get("collection") or {}).get("items") or []
    out = []
    for it in items[:limit]:
        nasa_id = ((it.get("data") or [{}])[0]).get("nasa_id")
        title = ((it.get("data") or [{}])[0]).get("title") or nasa_id or "NASA"
        if not nasa_id:
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    f"https://images-api.nasa.gov/asset/{urllib.parse.quote(nasa_id)}", headers=UA), timeout=20) as ar:
                assets = (json.load(ar).get("collection") or {}).get("items") or []
            mp4s = [a["href"] for a in assets if a.get("href", "").lower().endswith(".mp4")]
            if not mp4s:
                continue
            mp4s.sort(key=lambda u: (0 if ("medium" in u or "mobile" in u) else 1, len(u)))
            out.append({
                "source": "nasa",
                "title": title,
                "url": mp4s[0],
                "page": f"https://images.nasa.gov/details/{nasa_id}",
                "creator": "NASA",
                "licence": "Public domain",
                "ext": ".mp4",
            })
        except Exception:
            continue
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    ep_dir = sys.argv[1].rstrip("/")
    max_clips = 2
    if "--max" in sys.argv:
        max_clips = int(sys.argv[sys.argv.index("--max") + 1])

    meta_path = os.path.join(ep_dir, "meta.json")
    if not os.path.exists(meta_path):
        print("broll: no meta.json, skipping")
        return 0
    meta = json.load(open(meta_path, encoding="utf-8"))
    raw_title = (meta.get("title") or "").split("|")[0].split(":")[0].strip()
    if not raw_title:
        return 0

    broll_dir = os.path.join(ep_dir, "broll")
    os.makedirs(broll_dir, exist_ok=True)
    lic_path = os.path.join(ep_dir, "broll_licences.json")
    existing = json.load(open(lic_path, encoding="utf-8")) if os.path.exists(lic_path) else []
    if len(existing) >= max_clips and all(os.path.exists(os.path.join(broll_dir, r["file"])) for r in existing):
        print("broll: already cached (%d clip(s))" % len(existing))
        return 0

    candidates = []
    try:
        candidates.extend(_search_pexels_videos(raw_title))
    except Exception as exc:
        print("broll: pexels search skipped:", exc)
    try:
        candidates.extend(_search_nasa_videos(raw_title))
    except Exception as exc:
        print("broll: nasa search skipped:", exc)
    try:
        candidates.extend(_search_commons_videos(raw_title))
    except Exception as exc:
        print("broll: commons search skipped:", exc)

    records = []
    for cand in candidates:
        if len(records) >= max_clips:
            break
        fname = f"clip{len(records)}{cand['ext']}"
        dest = os.path.join(broll_dir, fname)
        try:
            req = urllib.request.Request(cand["url"], headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                cl = int(r.headers.get("Content-Length") or 0)
                if cl > MAX_BYTES:
                    print("broll skipped (too large %d MB):" % (cl // (1024 * 1024)), cand["title"][:40])
                    continue
                total = 0
                with open(dest, "wb") as f:
                    while True:
                        chunk = r.read(1024 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > MAX_BYTES:
                            raise ValueError(f"exceeded {MAX_BYTES} bytes")
                        f.write(chunk)
            if _has_black_frames(dest):
                os.remove(dest)
                print("broll skipped (black frames):", cand["title"][:40])
                continue
            sha = hashlib.sha256(open(dest, "rb").read()).hexdigest()
            records.append({
                "file": fname,
                "source": cand["source"],
                "page": cand["page"],
                "creator": cand["creator"],
                "licence": cand["licence"],
                "sha256": sha,
            })
            print("broll ok:", fname, cand["licence"])
        except Exception as exc:
            if os.path.exists(dest):
                os.remove(dest)
            print("broll download skipped:", exc)

    if records:
        with open(lic_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=1)
    else:
        print("broll: 0 permissive video clips found for %r" % raw_title)
    return 0


if __name__ == "__main__":
    sys.exit(main())
