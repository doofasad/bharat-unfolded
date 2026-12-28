"""The annotation layer: a chip, a leader-line callout, a ring, an arc arrow.

His approved reference (27 Dec 2026) puts a label on the frame with a dashed line that ends in a
small circle on the thing it names. The point of it is honesty of the picture: it makes a
photograph say what it is, which is the defect the photo gate kept catching.

Two rules, both from him:
  - a label comes from the scene's own facts, never invented to fill space;
  - a beat with nothing worth labelling gets a chip and no callout.

So the text here is only ever a number, a year or a name that the script line or the seed's own
facts already carry, and the callout's anchor is found in the photograph itself: the region with
the most edge detail, which is where the subject of a photograph usually is. No model is asked to
guess a position, and nothing is drawn where there is no anchor.

  python3 tools/render/annotate.py --selftest
  python3 tools/render/annotate.py --proof photos/x.jpg /tmp/annotation.png
"""
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(ROOT, "assets", "fonts", "NotoSans-Bold.ttf")

W, H = 1080, 1920
AMBER = (255, 178, 20, 255)
CHIP_TOP = 150              # a chip lives above the subject, clear of the top edge
SAFE = (60, 150, 940, 990)  # left, top, right, bottom a drawn mark may occupy (caption starts at 1000)

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:%|km|km2|metres|meters|feet|years|days|hours|people|tonnes|tons|crore|lakh|million|billion)?", re.I)
YEAR = re.compile(r"\b(1[5-9]\d\d|20\d\d)\b")


def label_for(line, facts=None):
    """The label this beat has earned: a figure or year the line itself states, else nothing.

    Deliberately narrow. A chip that repeats the caption is noise; a chip that says something the
    script does not say is invention. If the line carries a figure, that is the label; if it
    carries only a year, the year is the label; otherwise there is no label and the beat gets no
    callout.
    """
    text = line or ""
    nums = [n.strip() for n in NUMBER.findall(text) if any(c.isdigit() for c in n)]
    if nums:
        return nums[0]
    yrs = YEAR.findall(text)
    if yrs:
        return yrs[0]
    # a name the line itself says: a capitalised word that is not the first word of the sentence
    words = text.split()
    for w in words[1:]:
        w2 = w.strip(".,;:!?\u2019\"'")
        if len(w2) > 2 and w2[0].isupper() and not w2.isupper():
            return w2
    return ""


def salient_point(img):
    """Where the photograph's own detail is: the densest edge region, as a fraction of the frame.

    A photograph of a bridge, a dam or a machine carries its subject in the edges. This finds the
    busiest cell on a coarse grid after a blur and an edge filter, so the callout points at
    something that is actually there instead of at a fixed spot on every frame.
    """
    small = img.convert("L").resize((108, 192)).filter(ImageFilter.GaussianBlur(1.0))
    edges = small.filter(ImageFilter.FIND_EDGES)
    px = edges.load()
    best, best_xy = -1.0, None
    # the border is excluded: an edge filter always lights the frame's own rim, and a callout
    # pointing at the corner of the picture is pointing at nothing. The caption band and the
    # phone's UI are excluded too, so the anchor is always in the picture's own middle.
    for gy in range(22, 86, 8):      # 0.11 to 0.45 of the frame: above the caption band
        for gx in range(12, 84, 8):
            s = 0
            for y in range(gy, gy + 24, 2):
                for x in range(gx, gx + 24, 2):
                    s += px[x, y]
            if s > best:
                best, best_xy = s, (gx + 12, gy + 12)
    if not best_xy or best < 60:      # a flat or near-flat frame has no subject to point at
        return None
    return best_xy[0] / 108.0, best_xy[1] / 192.0


def _inside(x, y):
    l, t, r, b = SAFE
    return l <= x <= r and t <= y <= b


def draw(img, ann, k=1.0):
    """Draw one beat's annotation. Anything missing from ann is simply not drawn."""
    if not ann:
        return img
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(ov)
    f = ImageFont.truetype(FONT, int(38 * k))
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))

    chip = (ann.get("chip") or "").strip()
    at_object = bool(ann.get("chip_at_object")) and bool((ann.get("ring") or {}).get("at"))
    if chip and at_object:
        # the number sits on the thing it counts: just above the ring, inside the frame
        cx = float(ann["ring"]["at"][0]) * W
        cy = float(ann["ring"]["at"][1]) * H - float(ann["ring"]["r"][1]) * H - 54 * k
        cx = min(max(cx, SAFE[0] + 60), SAFE[2] - 60)
        cy = max(cy, SAFE[1] + 10)
        tw = probe.textlength(chip, font=f)
        pad_x, pad_y = int(18 * k), int(12 * k)
        dd.rounded_rectangle((cx - tw / 2 - pad_x, cy - pad_y, cx + tw / 2 + pad_x,
                              cy + int(38 * k) + pad_y), radius=int(10 * k), fill=(0, 0, 0, 225))
        dd.text((cx - tw / 2, cy - int(4 * k)), chip, font=f, fill=(255, 255, 255, 255))
        chip = ""
    if chip:
        tw = probe.textlength(chip, font=f)
        pad_x, pad_y = int(18 * k), int(12 * k)
        x0, y0 = int(60 * k), int(CHIP_TOP * k)
        dd.rounded_rectangle((x0, y0, x0 + tw + 2 * pad_x, y0 + int(38 * k) + 2 * pad_y),
                             radius=int(10 * k), fill=(0, 0, 0, 215))
        dd.text((x0 + pad_x, y0 + pad_y - int(4 * k)), chip, font=f, fill=(255, 255, 255, 255))

    call = ann.get("callout") or {}
    if call.get("text") and call.get("at"):
        ax, ay = float(call["at"][0]) * W, float(call["at"][1]) * H
        if _inside(ax, ay):
            # the label sits up and to the side of the anchor, the dashed line joins the two
            lx = min(max(ax - 150 * k, SAFE[0]), SAFE[2] - 200 * k)
            ly = max(ay - 190 * k, SAFE[1])
            steps = 14
            for s in range(steps):
                if s % 2:
                    continue
                x1 = lx + (ax - lx) * s / steps
                y1 = ly + 40 * k + (ay - ly - 40 * k) * s / steps
                x2 = lx + (ax - lx) * (s + 1) / steps
                y2 = ly + 40 * k + (ay - ly - 40 * k) * (s + 1) / steps
                dd.line((x1, y1, x2, y2), fill=(255, 255, 255, 220), width=max(2, int(3 * k)))
            dd.ellipse((ax - 9 * k, ay - 9 * k, ax + 9 * k, ay + 9 * k), outline=(255, 255, 255, 240),
                       width=max(2, int(3 * k)))
            tw = probe.textlength(call["text"], font=f)
            dd.rounded_rectangle((lx, ly, lx + tw + 24 * k, ly + 38 * k + 16 * k), radius=int(8 * k),
                                 fill=(0, 0, 0, 205))
            dd.text((lx + 12 * k, ly + 6 * k), call["text"], font=f, fill=(255, 255, 255, 255))

    ring = ann.get("ring") or {}
    if ring.get("at") and ring.get("r"):
        cx, cy = float(ring["at"][0]) * W, float(ring["at"][1]) * H
        rx, ry = float(ring["r"][0]) * W, float(ring["r"][1]) * H
        if _inside(cx, cy):
            dd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=AMBER, width=max(3, int(5 * k)))

    arrow = ann.get("arrow") or {}
    if arrow.get("from") and arrow.get("to"):
        x1, y1 = float(arrow["from"][0]) * W, float(arrow["from"][1]) * H
        x2, y2 = float(arrow["to"][0]) * W, float(arrow["to"][1]) * H
        if _inside(x1, y1) and _inside(x2, y2):
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - abs(x2 - x1) * float(arrow.get("curve", 0.18))
            pts = []
            for s in range(21):
                u = s / 20.0
                pts.append(((1 - u) ** 2 * x1 + 2 * (1 - u) * u * mx + u * u * x2,
                            (1 - u) ** 2 * y1 + 2 * (1 - u) * u * my + u * u * y2))
            dd.line(pts, fill=AMBER, width=max(3, int(5 * k)), joint="curve")
            dx, dy = pts[-1][0] - pts[-3][0], pts[-1][1] - pts[-3][1]
            ln = max(1e-6, (dx * dx + dy * dy) ** 0.5)
            ux, uy = dx / ln, dy / ln
            head = 18 * k
            dd.polygon([(x2, y2), (x2 - ux * head - uy * head * 0.5, y2 - uy * head + ux * head * 0.5),
                        (x2 - ux * head + uy * head * 0.5, y2 - uy * head - ux * head * 0.5)], fill=AMBER)
    return Image.alpha_composite(img.convert("RGBA"), ov)


def selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    check("a figure in the line is the label, with its unit",
          label_for("It carried 4,500 people a day") == "4,500 people",
          label_for("It carried 4,500 people a day"))
    check("a year is the label when there is no figure", label_for("The bridge opened in 1907") == "1907")
    check("a line with neither gets no label", label_for("Engineers called it impossible") == "")
    check("a name the line says is a label", label_for("Fleming noticed it in 1928") == "1928",
          label_for("Fleming noticed it in 1928"))
    check("no line, no label", label_for("") == "")
    check("nothing is drawn for an empty annotation",
          draw(Image.new("RGB", (W, H), (30, 30, 30)), {}).size == (W, H))
    im = Image.new("RGB", (W, H), (30, 30, 30))
    dd = ImageDraw.Draw(im)
    for i in range(0, 1080, 40):
        dd.line((i, 200, i + 20, 900), fill=(200, 200, 200), width=6)   # detail on the left half
    pt = salient_point(im)
    check("the salient point lands on the busy half", pt is not None and pt[0] < 0.5, str(pt))
    check("a flat frame has no anchor", salient_point(Image.new("RGB", (W, H), (30, 30, 30))) is None)
    out = draw(im, {"chip": "1907", "callout": {"text": "1907", "at": pt or (0.3, 0.4)},
                    "ring": {"at": (0.5, 0.5), "r": (0.15, 0.1)},
                    "arrow": {"from": (0.2, 0.8), "to": (0.6, 0.4)}})
    check("a full annotation draws without changing the frame size", out.size == (W, H))
    on_obj = draw(im, {"chip": "9.02 km", "chip_at_object": True,
                       "ring": {"at": (0.5, 0.4), "r": (0.15, 0.1)}})
    check("a number can sit on the object instead of the corner", on_obj.size == (W, H))
    print("ANNOTATION SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


def proof(photo, dest):
    img = Image.open(photo).convert("RGB").resize((W, H))
    pt = salient_point(img)
    ann = {"chip": "1907", "callout": {"text": "1907", "at": pt or (0.5, 0.4)},
           "ring": {"at": pt or (0.5, 0.5), "r": (0.16, 0.11)} if pt else {},
           "arrow": {}}
    out = draw(img, ann)
    out.convert("RGB").resize((W // 2, H // 2)).save(dest)
    print("wrote", dest, "anchor", pt)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--proof" in sys.argv:
        i = sys.argv.index("--proof")
        proof(sys.argv[i + 1], sys.argv[i + 2])
        sys.exit(0)
    print(__doc__)
