"""Every box the renderer draws has to sit inside the phone's safe area, not the frame edge.

Owner's brief, 22 Dec 2026. The check exists because the old gate compared the subtitle and credit
boxes against H-20px and passed an element that sat inside YouTube's own bottom row.
Run: python3 tools/render/safe_area_selftest.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec as SP  # noqa: E402

fails = []


def inside(name, bottom, right, k=1):
    if bottom > SP.safe_bottom(k):
        fails.append("%s ends at y%d, safe line y%d" % (name, bottom, SP.safe_bottom(k)))
    if right > SP.safe_right(k):
        fails.append("%s reaches x%d, safe line x%d" % (name, right, SP.safe_right(k)))


# the caption band and the widest block it can draw (centred, capped at 2*(safe_right-540)-40)
inside("caption band", SP.px(1324, 1), SP.px(540 + 400, 1))
# the credit box as engine.credit draws it
inside("credit box", SP.px(1428 + 46, 1), SP.px(28 + 700, 1))
# and at 4K, where every constant is multiplied by the same scale
inside("caption band 4K", SP.px(1324, 2), SP.px(940, 2), 2)
inside("credit box 4K", SP.px(1428 + 46, 2), SP.px(728, 2), 2)

# an overlay placed in the covered band must be refused
import importlib.util  # noqa: E402
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlays.py"), encoding="utf-8").read()
ns = {"SP": SP, "SystemExit": SystemExit}
start = src.index("def _ys(node):")
end = src.index("made = []")
exec(src[start:end], ns)
try:
    ns["check_safe"](3, {"items": [{"y": 1700, "text": "under the UI"}]})
    fails.append("an overlay at y1700 was accepted; it sits inside the Shorts UI")
except SystemExit:
    pass

for f in fails:
    print("FAIL:", f)
print("SAFE AREA:", "OK" if not fails else "BLOCKED")
sys.exit(1 if fails else 0)
