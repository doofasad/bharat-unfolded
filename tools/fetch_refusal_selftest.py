"""Checks the fetch-time refusal without touching the network and without needing any file passed in.

The banned image is not in the repository, only its fingerprints, so the image half of this test used
to demand two file paths on the command line. Nobody ran it that way, so it had been failing on every
run and covering nothing, which is how the stale licence rule hid for four days. It now rebuilds an
image from the stored fingerprint itself and checks that the match fires, then checks that an ordinary
picture does not. The text half was always self-contained.

  python3 tools/fetch_refusal_selftest.py            self-contained
  python3 tools/fetch_refusal_selftest.py A.jpg B.jpg   use real files instead
"""
import base64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banned_media as BM
from PIL import Image

fails = []

# 1. text: the Commons title and description name a banned figure
for text in ("File:East_West_underwater_metro_tunnel_as_seen_in_Narendra_Modi's_video.jpg",
             "Narendra Modi rides the East West Metro"):
    if not BM.banned_text_hit(text):
        fails.append("text not refused: %s" % text[:40])
if BM.banned_text_hit("Howrah metro station platform", "Sagnik Bhowmik"):
    fails.append("ordinary caption refused as a political figure")

# 2. fingerprint: an image rebuilt from a stored fingerprint must be caught, and a plain one must not.
def rebuilt(prints):
    """An image made out of the fingerprint itself, so the match can be exercised with no download."""
    import numpy as np
    a = np.frombuffer(base64.b64decode(prints[0]), dtype=np.int8).astype(np.float64) / BM.SCALE
    grid = a.reshape(BM.N, BM.N)
    lo, hi = grid.min(), grid.max()
    scaled = (grid - lo) / ((hi - lo) or 1.0) * 255.0
    small = Image.fromarray(scaled.astype('uint8'))
    return small.resize((256, 256), Image.NEAREST)


def ordinary():
    """A picture with no figure in it: a smooth diagonal ramp, which correlates with nothing."""
    import numpy as np
    ramp = np.add.outer(np.arange(256), np.arange(256)) / 2.0
    return Image.fromarray(ramp.astype('uint8')).convert('RGB')


recs = BM.load().get("files", [])
if len(sys.argv) > 2:
    bad_img, ok_img = Image.open(sys.argv[1]), Image.open(sys.argv[2])
    source = "the files on the command line"
elif recs and recs[0].get("fingerprints"):
    bad_img, ok_img = rebuilt(recs[0]["fingerprints"]), ordinary()
    source = "an image rebuilt from the stored fingerprint"
else:
    bad_img = ok_img = None
    source = "no fingerprint on file"
    fails.append("no banned fingerprint to test against")

if bad_img is not None:
    hit = max(BM.best_corr(bad_img, r["fingerprints"]) for r in recs)
    miss = max(BM.best_corr(ok_img, r["fingerprints"]) for r in recs)
    print("using %s: banned score %.3f, ordinary score %.3f, threshold %.2f"
          % (source, hit, miss, BM.MATCH_CORR))
    if hit < BM.MATCH_CORR:
        fails.append("banned image not caught (%.3f)" % hit)
    if miss >= BM.MATCH_CORR:
        fails.append("ordinary photo wrongly refused (%.3f)" % miss)

for f in fails:
    print("FAIL:", f)
print("FETCH REFUSAL:", "OK" if not fails else "BROKEN")
sys.exit(1 if fails else 0)
