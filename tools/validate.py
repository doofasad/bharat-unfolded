"""Gate before voice generation. Usage: python tools/validate.py episodes/NN-name
Fails (exit 1) when: script is outside the character band in channel_locale.SHAPE, a fact has fewer than the needed sources,
a photo lacks author/licence/source, or music credit is missing."""
import json, re, sys, os
import channel_locale as CL
d = sys.argv[1]
script = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
bad = []
n = sum(len(x) for x in script)
print("script lines:", len(script), "characters:", n)
# The character band comes from channel_locale.SHAPE: the owner set 45 seconds as the target on
# 22 Dec 2026 and accepted 30 to 55 seconds. The characters are derived from those seconds with margin
# at both ends (channel_locale.chars_band), because 480 to 880 was the seconds band exactly at the
# measured 16 characters a second: episode 13 passed at 492 characters on 25 Dec 2026 and then voiced
# to 29.9 s, a tenth under the floor. It used to be written here as 720 to 950, which drifted from the
# brief and the reviser.
_lo, _hi = CL.SHAPE["chars"]
if not _lo <= n <= _hi: bad.append(f"script length {n} outside {_lo}-{_hi}")
for f in meta["facts"]:
    need = 2
    urls = [s["url"] if isinstance(s, dict) else s for s in f["sources"]]
    pubs = {s.get("publisher","?") for s in f["sources"] if isinstance(s, dict)}
    if len(set(urls)) < need: bad.append(f"fact needs {need} sources, has {len(set(urls))}: {f['claim']}")
    if isinstance(f["sources"][0], dict) and len(pubs) < need: bad.append(f"fact sources must be 2 distinct publishers, has {pubs}: {f['claim']}")
for p in meta["photos"]:
    # file and page matter as much as the credit: without page the photo fetcher cannot check the
    # licence, and it only runs after the facts and the reviewer have already passed.
    for k in ("file", "page", "author", "licence", "source"):
        if not p.get(k): bad.append(f"photo {p.get('file')} missing {k}")
if not meta.get("music", {}).get("author"): bad.append("music credit missing")
# Owner's rule, 10 December 2026: episode titles stay English, and the YouTube title, the file name
# and the search terms are English. That rule also said the on-screen card is Hindi (title_main /
# title_sub). It no longer is: the channel moved to English on 20 Dec 2026 with "no hindi at all",
# and the owner settled the conflict on 23 Dec 2026, the newer rule covering the whole channel while
# the older one's premise was gone. title_main and title_sub are English now, and language_gate.py
# reads them for Devanagari. Do not re-derive a Hindi card from this comment.
title = meta.get("title", "")
if not title: bad.append("title missing")
if re.search(r"[\u0900-\u097F]", title):
    bad.append(f"title must be English, it carries Devanagari: {title}")
if not title.split("|")[0].strip().isascii():
    bad.append(f"title before the pipe must be plain English: {title}")
# The channel is English from 20 Dec 2026 ("Make it English", then "No hindi at all"). A Devanagari
# line would go to an English voice and a Latin caption font, so it fails here rather than on screen.
if CL.EN:
    for i, line in enumerate(script):
        if re.search(r"[\u0900-\u097F]", line):
            bad.append(f"line {i + 1} is not English, it carries Devanagari: {line}")
# design rule (defect registry #10): the lift diagram must sit on a plain dark backdrop, never on a photo
scj = os.path.join(d, "scenes.json")
if os.path.exists(scj):
    for i, sc in enumerate(json.load(open(scj, encoding="utf-8"))):
        ov = sc.get("overlay") or {}
        if ov.get("type") == "lift" and sc.get("photo"):
            bad.append(f"scene {i}: lift diagram must sit on a plain dark backdrop (remove photo)")
for b in bad: print("FAIL:", b)
print("OK" if not bad else "BLOCKED")
sys.exit(1 if bad else 0)
