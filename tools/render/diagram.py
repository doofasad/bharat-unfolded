"""Diagram cards: one script line in, one 4-8 s animated mechanism card out, 1080x1920.

A card is data first and pixels second. The spec carries the geometry, the numbers, the direction
of the motion and where those facts came from. validate() checks the physics before a single frame
is drawn: water in a lift goes up at every stage, a bore advances from its portal and never
backwards, an arch's two halves meet at the crown with the deck under it, a staged rise never
falls. A card that fails validation is not rendered at all, and the beat keeps its photograph.

    python3 tools/render/diagram.py --spec card.json --check-only
    python3 tools/render/diagram.py --spec card.json --out /tmp/card.mp4
    python3 tools/render/diagram.py --spec card.json --stills 0.5,2.0,3.5

Three styles ship: paper_collage, glow_vector, blueprint. One idea per card, fixed canvas, drawn
from primitives rather than stock art. The caption is never drawn here: the renderer's caption
layer owns the type, so a card keeps its own labels inside y 200-980 and leaves the band alone.
"""
import argparse
import json
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
SS = 2
CONTENT_TOP, CONTENT_BOT = 230, 980          # a card lives here; the caption band starts at 1000
# The label sits at the top of the card and the credit at the bottom, and both are drawn after
# the mechanism. A mechanism therefore draws between these two lines, not between
# CONTENT_TOP and CONTENT_BOT, or its own geometry lands under the licence line.
CARD_TOP, CARD_BOT = CONTENT_TOP + 72, CONTENT_BOT - 104
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(ROOT, "assets", "fonts", "NotoSans-Bold.ttf")

PAPER = (242, 236, 225)
INK = (23, 19, 14)
DIM = (150, 142, 130)
AMBER = (255, 178, 20)
BLUEPRINT_BG = (12, 42, 72)
BLUEPRINT_GRID = (28, 66, 104)
BLUEPRINT_INK = (235, 242, 250)
GLOW_BG = (10, 12, 18)
GLOW_COOL = (226, 238, 255)


def _f(size):
    return ImageFont.truetype(FONT, max(8, int(size)))


def _seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return max(0.0, min(1.0, (t - a) / (b - a)))


def _out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _inout(x):
    x = max(0.0, min(1.0, x))
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


class Canvas:
    """A supersampled canvas with the drawing grammar the three styles share.

    Styles differ in palette and mark grammar (cut paper, glowing stroke, drafted line) but every
    mechanism is expressed with these same calls, so a card reads as the same idea in any style.
    """

    def __init__(self, style):
        self.style = style
        self.img = Image.new("RGBA", (W * SS, H * SS), STYLES[style]["ground"] + (255,))
        self.d = ImageDraw.Draw(self.img)
        self.glow = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        self.gd = ImageDraw.Draw(self.glow)
        self.u = float(SS) * W / 1080.0

    # geometry helpers -----------------------------------------------------
    def p(self, x, y):
        return (x * self.u, y * self.u)

    def _stroke(self, layer):
        return STYLES[self.style].get("glow", 0) if layer == "glow" else 1

    def line(self, pts, colour, width=4, glow=False):
        pts = [(x * self.u, y * self.u) for x, y in pts]
        w = max(1, int(width * self.u))
        self.d.line(pts, fill=colour + (255,), width=w, joint="curve")
        if glow:
            self.gd.line(pts, fill=colour + (255,), width=int(w * 3))

    def rect(self, box, fill=None, outline=None, width=4, glow=False, rot=0.0):
        x0, y0, x1, y1 = [v * self.u for v in box]
        if rot:
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            w, h = x1 - x0, y1 - y0
            layer = Image.new("RGBA", (int(w) + 8, int(h) + 8), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            ld.rectangle([4, 4, 4 + w, 4 + h],
                         fill=(fill + (255,)) if fill else None,
                         outline=(outline + (255,)) if outline else None,
                         width=max(1, int(width * self.u)))
            layer = layer.rotate(rot, expand=True, resample=Image.BICUBIC)
            self.img.alpha_composite(layer, (int(cx - layer.size[0] / 2), int(cy - layer.size[1] / 2)))
            return
        self.d.rectangle([x0, y0, x1, y1],
                         fill=(fill + (255,)) if fill else None,
                         outline=(outline + (255,)) if outline else None,
                         width=max(1, int(width * self.u)))

    def poly(self, pts, fill=None, outline=None, width=4):
        pts = [(x * self.u, y * self.u) for x, y in pts]
        self.d.polygon(pts, fill=(fill + (255,)) if fill else None,
                       outline=(outline + (255,)) if outline else None)
        if outline:
            self.d.line(pts + [pts[0]], fill=outline + (255,), width=max(1, int(width * self.u)))

    def ellipse(self, cx, cy, r, fill=None, outline=None, width=4):
        box = [(cx - r) * self.u, (cy - r) * self.u, (cx + r) * self.u, (cy + r) * self.u]
        self.d.ellipse(box, fill=(fill + (255,)) if fill else None,
                       outline=(outline + (255,)) if outline else None,
                       width=max(1, int(width * self.u)))

    def text(self, x, y, s, size=44, colour=None, anchor="mm", track=0):
        colour = colour or STYLES[self.style]["ink"]
        f = _f(size * self.u)
        if track:
            total = sum(self.d.textlength(ch, font=f) + track * self.u for ch in s) - track * self.u
            cx = x * self.u - (total / 2.0 if anchor[0] == "m" else 0)
            for ch in s:
                self.d.text((cx, y * self.u), ch, font=f, fill=colour + (255,), anchor="l" + anchor[1])
                cx += self.d.textlength(ch, font=f) + track * self.u
            return
        self.d.text((x * self.u, y * self.u), s, font=f, fill=colour + (255,), anchor=anchor)

    def measure(self, s, size=44):
        """How wide a string is at this size, so a card can wrap instead of running off the frame."""
        return self.d.textlength(s, font=_f(size * self.u))

    def arrow(self, x0, y0, x1, y1, colour, width=5, head=26, glow=True):
        self.line([(x0, y0), (x1, y1)], colour, width=width, glow=glow)
        ang = math.atan2(y1 - y0, x1 - x0)
        for s in (-0.5, 0.5):
            self.line([(x1, y1), (x1 - head * math.cos(ang + s), y1 - head * math.sin(ang + s))],
                      colour, width=width, glow=glow)

    def grid(self, step=60):
        for x in range(0, W + 1, step):
            self.d.line([(x * self.u, 0), (x * self.u, H * self.u)], fill=BLUEPRINT_GRID + (140,), width=1)
        for y in range(0, H + 1, step):
            self.d.line([(0, y * self.u), (W * self.u, y * self.u)], fill=BLUEPRINT_GRID + (140,), width=1)

    def finish(self):
        if STYLES[self.style].get("glow"):
            self.img.alpha_composite(self.glow.filter(ImageFilter.GaussianBlur(18 * self.u)))
            self.img.alpha_composite(self.glow.filter(ImageFilter.GaussianBlur(6 * self.u)))
        return self.img.resize((W, H), Image.LANCZOS)


STYLES = {
    "paper_collage": {"ground": PAPER, "ink": INK, "accent": AMBER, "mute": DIM, "glow": 0},
    "glow_vector": {"ground": GLOW_BG, "ink": GLOW_COOL, "accent": AMBER, "mute": (120, 140, 170), "glow": 1},
    "blueprint": {"ground": BLUEPRINT_BG, "ink": BLUEPRINT_INK, "accent": AMBER, "mute": (150, 180, 210), "glow": 0},
}


# ---------------------------------------------------------------------------
# mechanisms. each: validate(spec) -> [errors]; draw(c, spec, t, dur) -> None
# ---------------------------------------------------------------------------

def _v_lift(spec):
    err = []
    st = spec.get("stations") or []
    if len(st) < 2:
        err.append("lift needs at least two pump stations")
    for i, s in enumerate(st):
        if "elev" not in s:
            err.append("station %d has no elevation" % i)
    elev = [s.get("elev", 0) for s in st]
    for i in range(1, len(elev)):
        if elev[i] <= elev[i - 1]:
            err.append("water must gain height at every stage: station %d (%s m) is not above %s m"
                       % (i, elev[i], elev[i - 1]))
    src = spec.get("source_elev")
    if src is None:
        err.append("lift needs source_elev (the river it draws from)")
    elif st and elev[0] <= src:
        err.append("the first pump must lift water above the river it draws from")
    if spec.get("flow") != "uphill":
        err.append("flow must be declared uphill for a lift")
    return err



def _d_lift(c, spec, t, dur):
    S = STYLES[c.style]
    st = spec["stations"]
    src = spec["source_elev"]
    top, bot = CARD_TOP + 120, CARD_BOT - 60
    x0, x1 = 190, W - 190
    span = max(1e-6, (st[-1]["elev"] - src))
    ey = lambda e: bot - (bot - top) * (e - src) / span
    n = len(st)
    # the stations sit ON the route the water takes, so every arrow follows the ground uphill
    pt = [(x0 + (x1 - x0) * (i + 1) / (n + 0.4), ey(s["elev"])) for i, s in enumerate(st)]
    start = (x0 - 60, bot)

    # the hill the water is pushed up, as a cut-paper mass under the route
    c.poly([(start[0] - 40, bot + 60), start, (x1 + 60, pt[-1][1] - 40), (x1 + 60, bot + 60)],
           fill=S["mute"] if c.style == "paper_collage" else None,
           outline=S["ink"] if c.style != "paper_collage" else None, width=2)
    c.line([start, pt[-1]], S["ink"], width=5)
    c.line([(60, bot), (W - 60, bot)], S["mute"], width=3)
    c.text(x0 - 70, bot + 44, spec.get("source_label", "RIVER"), 30, S["mute"], anchor="lm")

    names = []
    for i, s in enumerate(st):
        a = _out(_seg(t, 0.35 + i * 0.5, 0.8 + i * 0.5))
        if a <= 0:
            continue
        px, py = pt[i]
        py += (1 - a) * 90
        c.rect([px - 24, py - 24, px + 24, py + 24], fill=S["ground"], outline=S["ink"],
               width=4, rot=-2.0 if c.style == "paper_collage" else 0)
        c.ellipse(px, py, 9, fill=S["accent"])
        names.append((px, py, s.get("label", "STAGE %d" % (i + 1)), s.get("elev_label")))
        # the lift: water leaves this station and arrives higher up the route, never lower
        ga = _out(_seg(t, 0.6 + i * 0.5, 1.15 + i * 0.5))
        if ga > 0 and i + 1 < n:
            nx, ny = pt[i + 1]
            mx, my = (px + nx) / 2.0, (py + ny) / 2.0
            c.arrow(px + 34, py - 34, mx + 34 * ga, my - 34 * ga, S["accent"], width=6)
    # the names last: the lift arrows leave each station heading uphill and would otherwise cross
    # the station's own label
    for px, py, name, elev in names:
        _padded(c, px, py - 56, name, 34, S["ink"])
        if elev:
            c.text(px, py + 58, elev, 28, S["mute"])
    oa = _out(_seg(t, 0.5 + n * 0.5, 1.0 + n * 0.5))
    if oa > 0:
        c.text(pt[-1][0] + 46, pt[-1][1] - 60, spec.get("outfall_label", "UPLAND"), 30, S["accent"], anchor="lm")
    return

def _v_bore(spec):
    err = []
    if spec.get("advance_from") not in ("left", "right"):
        err.append("bore needs advance_from left or right (which portal the machine started at)")
    if not spec.get("portal_label"):
        err.append("bore needs a portal_label so the card says where it starts")
    return err


def _d_bore(c, spec, t, dur):
    S = STYLES[c.style]
    left = spec["advance_from"] == "left"
    x_in, x_far = (200, W - 200) if left else (W - 200, 200)
    base, crown = CARD_BOT - 60, CARD_TOP + 120
    mid = (base + crown) / 2.0
    prog = _inout(_seg(t, 0.25, 0.85))
    head = x_in + (x_far - x_in) * prog

    # the mountain: one mass, cut by the tunnel
    c.poly([(120, base), (150, mid - 60), (330, crown), (620, crown + 10), (900, mid - 40),
            (W - 120, base)], fill=None, outline=S["mute"], width=3)
    # the bore: a straight run at constant section, drawn from the portal only
    r = 66
    c.rect([min(x_in, head), mid - r, max(x_in, head), mid + r], fill=S["ground"], outline=S["ink"], width=4)
    c.line([(x_in, mid - r), (head, mid - r)], S["ink"], width=4)
    c.line([(x_in, mid + r), (head, mid + r)], S["ink"], width=4)
    # the machine sits at the face, facing the way it cuts
    face = head
    c.rect([face - (34 if left else -34) - (0 if left else 34), mid - r + 8,
            face - (34 if left else -34) + (34 if left else 0) + (0 if left else 0), mid + r - 8],
           fill=S["accent"], outline=S["ink"], width=3)
    # under the mountain, not on the tunnel floor: the label used to sit inside the bore
    c.text(x_in, base + 44, spec["portal_label"], 30, S["mute"], anchor="lm" if left else "rm")
    if spec.get("length_m"):
        c.text((x_in + x_far) / 2.0, mid - r - 34, "%s m" % spec["length_m"], 34, S["ink"])
    return


def _v_speed(spec):
    err = []
    for side in ("left", "right"):
        d = spec.get(side) or {}
        if not d.get("label"):
            err.append("%s needs a label" % side)
        if float(d.get("value", 0)) <= 0:
            err.append("%s needs a positive value" % side)
    if (spec.get("left") or {}).get("value") and (spec.get("right") or {}).get("value"):
        l, r = float(spec["left"]["value"]), float(spec["right"]["value"])
        if abs(l - r) < 1e-9:
            err.append("a comparison of two equal values says nothing")
    if not spec.get("unit"):
        err.append("speed_compare needs a unit")
    return err


def _d_speed(c, spec, t, dur):
    S = STYLES[c.style]
    l, r = spec["left"], spec["right"]
    lv, rv = float(l["value"]), float(r["value"])
    mx = max(lv, rv)
    base = CARD_BOT - 120
    full = base - CARD_TOP - 90          # the tall bar stops under the label, not through it
    for i, (d, v) in enumerate(((l, lv), (r, rv))):
        x = 220 if i == 0 else 620
        g = _out(_seg(t, 0.25 + i * 0.25, 0.95 + i * 0.25))
        h = full * (v / mx) * g
        c.rect([x, base - h, x + 170, base], fill=S["accent"] if i == 0 else S["ink"],
               outline=None, rot=(-1.5 if i == 0 else 1.2) if c.style == "paper_collage" else 0)
        shown = "%s %s" % (int(round(v * g)), spec["unit"])
        c.text(x + 85, base - h - 40, shown, 40, S["ink"])
        # the name goes under the bar only when it says something the number does not; printing the
        # same value twice on one bar was the frame's own fault, not the spec's
        if d["label"].strip().upper() != shown.upper():
            c.text(x + 85, base + 44, d["label"].upper(), 34, S["mute"])
    c.line([(160, base), (W - 160, base)], S["ink"], width=4)
    return


def _v_arch(spec):
    err = []
    if int(spec.get("segments", 0)) < 2:
        err.append("arch needs at least two segments a side")
    if spec.get("meet") != "crown":
        err.append("the two halves must meet at the crown")
    if "deck_y" not in spec or "crown_y" not in spec:
        err.append("arch needs deck_y and crown_y")
    elif not spec["deck_y"] > spec["crown_y"]:
        err.append("the deck must sit below the crown (larger y): deck_y %s, crown_y %s"
                   % (spec["deck_y"], spec["crown_y"]))
    if "span" not in spec or "rise" not in spec:
        err.append("arch needs span and rise so the curve is the real one")
    claim = spec.get("claim", "meet_at_crown")
    if claim not in ("meet_at_crown", "carries_load"):
        err.append("arch claim must be meet_at_crown or carries_load, not %r" % (claim,))
    elif claim != "carries_load" and "load" in str(spec.get("label") or "").lower():
        err.append("the label claims a load path the drawing does not draw: either draw the load "
                   "(claim carries_load) or say only that the halves meet at the crown")
    return err


def _d_arch(c, spec, t, dur):
    S = STYLES[c.style]
    n = int(spec.get("segments", 6))
    span, rise = float(spec["span"]), float(spec["rise"])
    cx = W / 2.0
    spring = CARD_BOT - 90
    crown_y = spec["crown_y"]
    half = span / 2.0
    k = (spring - crown_y) / (half ** 2) if half else 1.0
    curve = lambda x: crown_y + k * (x - cx) ** 2

    # the gorge, then the deck that will hang from the arch
    c.line([(90, spring + 40), (W - 90, spring + 40)], S["mute"], width=3)
    deck = spec["deck_y"]
    c.line([(90, deck), (W - 90, deck)], S["mute"], width=3)

    # both halves grow from their springings and meet at the crown: cantilevered, never floating
    for side in (-1, 1):
        for i in range(n):
            a0 = _out(_seg(t, 0.2 + i * 0.22, 0.6 + i * 0.22))
            if a0 <= 0:
                continue
            xa = cx + side * half * (i / float(n))
            xb = cx + side * half * ((i + 1) / float(n))
            seg_pts = [(xa, curve(xa)), (xb, curve(xb))]
            # the half is drawn only as far as it has been built, from its own bank inward
            x_end = xa + (xb - xa) * a0
            c.line([(xa, curve(xa)), (x_end, curve(x_end))], S["ink"], width=9)
            c.line([(xa, curve(xa)), (xa, deck)], S["mute"], width=2)
    # the join at the crown
    ja = _out(_seg(t, 0.2 + n * 0.22, 0.7 + n * 0.22))
    if ja > 0:
        c.ellipse(cx, crown_y, 12 * ja + 4, fill=S["accent"])
        c.text(cx, crown_y - 46, spec.get("join_label", "CROWN"), 32, S["accent"])
    # the load path exists only when the spec claims one: weight down onto the arch, thrust out to
    # the banks. Without it the card says only that the two halves meet, which is what it draws.
    if spec.get("claim") == "carries_load" and ja > 0:
        for f in (0.22, 0.5, 0.78):
            x = cx + (f - 0.5) * span * 0.62
            c.arrow(x, deck - 26, x, curve(x) - 16, S["accent"], width=4, head=18)
        for side in (-1, 1):
            xa = cx + side * half * 0.72
            c.arrow(xa, curve(xa) + 4, cx + side * half, spring - 34, S["accent"], width=4, head=18)
        c.text(cx, deck - 44, spec.get("load_label", "LOAD"), 28, S["mute"])
    for side in (-1, 1):
        c.text(cx + side * (half + 10), spring + 76, spec.get("bank_left" if side < 0 else "bank_right", ""),
               30, S["mute"], anchor="rm" if side < 0 else "lm")
    return


def _v_rise(spec):
    err = []
    st = spec.get("stages") or []
    if len(st) < 2:
        err.append("staged_rise needs at least two stages")
    lv = [float(s.get("level_m", -1)) for s in st]
    for i in range(1, len(lv)):
        if lv[i] < lv[i - 1]:
            err.append("a reservoir does not fall between stages: stage %d is below stage %d" % (i, i - 1))
    if spec.get("final_m") is not None and lv and abs(lv[-1] - float(spec["final_m"])) > 1e-6:
        err.append("the last stage (%s m) must equal the stated final level (%s m)"
                   % (lv[-1], spec["final_m"]))
    if not spec.get("final_m"):
        err.append("staged_rise needs final_m, the level the dam actually reached")
    return err



def _d_rise(c, spec, t, dur):
    S = STYLES[c.style]
    st = spec["stages"]
    final = float(spec["final_m"])
    base = CARD_BOT - 100
    top_y = CARD_TOP + 80                # the dam's crown stays clear of the label
    tall = base - top_y
    dam_x = 760
    water = {"blueprint": (30, 88, 142), "paper_collage": (206, 196, 178),
             "glow_vector": (22, 30, 44)}[c.style]
    lvl_y = lambda m: base - tall * (float(m) / final)

    # the dam: a section, wider at the base, drawn to the height it actually holds
    c.poly([(dam_x, top_y), (dam_x + 62, top_y), (dam_x + 104, base), (dam_x, base)],
           fill=None, outline=S["ink"], width=5)
    c.text(dam_x + 120, top_y + 6, "%s m" % ("%g" % final), 36, S["accent"], anchor="lm")
    c.line([(70, base), (W - 70, base)], S["mute"], width=3)

    # water fills to the level reached so far, and the level only ever steps up
    cur = 0.0
    n = max(1, len(st))
    step = max(0.55, (dur - 1.2) / float(n))     # the stages fill the card's whole length
    for i, s in enumerate(st):
        a = _out(_seg(t, 0.3 + i * step, 0.3 + i * step + 0.55))
        if a <= 0:
            break
        prev = cur
        cur = prev + (float(s["level_m"]) - prev) * a
        c.rect([110, lvl_y(cur), dam_x, base], fill=water, outline=None)
    if cur <= 0:
        return
    c.line([(110, lvl_y(cur)), (dam_x, lvl_y(cur))], S["accent"], width=6)
    # only the stage just reached is named, so the card says one thing at a time
    lab = None
    for i, s in enumerate(st):
        if _seg(t, 0.3 + i * step, 0.3 + i * step + 0.55) > 0.55:
            lab = s
    if lab:
        c.rect([116, lvl_y(cur) - 66, 116 + c.measure(lab.get("label", ""), 30) + 20, lvl_y(cur) - 26],
               fill=S["ground"], outline=None)
        c.text(126, lvl_y(cur) - 46, lab.get("label", ""), 30, S["ink"], anchor="lm")
    return

def _v_corrosion(spec):
    err = []
    if not spec.get("years"):
        err.append("corrosion needs years (how long the comparison runs)")
    for side in ("passive", "ordinary"):
        if not (spec.get(side) or {}).get("label"):
            err.append("%s needs a label" % side)
    if not (spec.get("passive") or {}).get("film_stops_growing"):
        err.append("the passive side must declare film_stops_growing: that is the whole claim, "
                   "and a card that does not assert it is only a decoration")
    return err


def _d_corrosion(c, spec, t, dur):
    """Two bars of the same years: ordinary iron keeps rusting, the pillar's film stops growing.

    The claim is the shape of the curve, not a millimetre figure, so the card states the shape and
    never invents a thickness.
    """
    S = STYLES[c.style]
    years = float(spec["years"])
    base = CARD_BOT - 190              # room for the name and the note above the credit strip
    top = CARD_TOP + 120
    h = base - top
    g = _out(_seg(t, 0.2, 0.85))

    for i, key in enumerate(("ordinary", "passive")):
        side = spec[key]
        cx = W * (0.32 if i == 0 else 0.68)
        bw = 150.0
        # the iron itself
        c.rect([cx - bw / 2, top, cx + bw / 2, base], fill=None, outline=S["ink"], width=4)
        # the rust: linear growth on the ordinary side, a film that stops on the pillar
        if key == "ordinary":
            grow = 0.72 * g
        else:
            grow = 0.06 * _out(_seg(t, 0.25, 0.55))       # a hairline, then it holds
        rh = h * grow
        c.rect([cx - bw / 2, base - rh, cx + bw / 2, base],
               fill=S["accent"] if c.style != "paper_collage" else S["mute"], outline=None)
        c.text(cx, base + 40, side["label"].upper(), 34, S["ink"])
        # the annotation sits under the name, not across the bar, so nothing covers the mark
        note = "RUST KEEPS GROWING" if key == "ordinary" else "FILM STOPS GROWING"
        if g > 0.6:
            c.text(cx, base + 86, note, 26, S["accent"])

    # one time axis for both, because both are the same years
    c.line([(W * 0.32, top - 60), (W * 0.68, top - 60)], S["mute"], width=2)
    # a filled bar with a year over it reads as a measurement, so the card says which it is
    c.text(W / 2.0, top - 92, "%s YEARS \u00b7 SHAPE, NOT A MEASUREMENT"
           % ("{:,}".format(int(years)) if years == int(years) else "%g" % years), 30, S["ink"])
    return

def _v_collapse(spec):
    """A deck on piers, one of which gives way. The geometry must be stated, never assumed."""
    err = []
    piers = spec.get("piers")
    if not isinstance(piers, int) or piers < 2:
        err.append("collapse needs piers (an integer, two or more)")
    if not str(spec.get("failing") or "").strip():
        err.append("collapse needs failing: which support gave way, named as the source names it")
    if not str(spec.get("deck") or "").strip():
        err.append("collapse needs deck: what the deck is, in the words the source uses")
    lab = spec.get("label")
    if not lab:
        err.append("collapse needs a label: a card with no label is a drawing of nothing in particular")
    if not str(spec.get("credit") or "").strip():
        err.append("collapse needs a credit: an illustration that cannot be credited is not used")
    return err


def _d_collapse(c, spec, t, dur):
    """The deck, its piers, and the one that fails: drawn from the spec's own geometry.

    Drawn to belong to the channel rather than to a drawing program: a dark ground, one amber accent,
    heavy filled shapes and type sized for a phone at arm's length. A hairline cannot show a support
    giving way, and the whole reason the card exists is that the viewer sees it happen.
    """
    S = STYLES[c.style]
    u = getattr(c, "u", 1)
    piers = int(spec.get("piers") or 2)
    deck = str(spec.get("deck") or "")
    failing = str(spec.get("failing") or "")
    # the whole composition lives in the band above the caption area (230..1000), centred,
    # with the credit given air above the ground line instead of sitting on it
    base = CARD_BOT - 130
    deck_y = CARD_TOP + 220
    left, right = 120, W - 120
    span = (right - left) / float(max(1, piers - 1))
    bad = int(failing.strip()) - 1 if failing.strip().isdigit() else piers // 2
    give = _out(_seg(t, 0.8, 2.6))
    sag = 150.0 * give
    pts = [(left + i * span, deck_y + (sag if i == bad else sag * 0.35)) for i in range(piers)]
    # the deck, drawn as one heavy slab that follows its supports
    thick = 62
    # The deck breaks at the pier that failed: one slab either side, the broken ends drooping, a gap
    # where the support was. One continuous slab bent through the failed pier reads as a deck that
    # flexes like rubber, and a collapse is a break, not a bend.
    for j in range(piers - 1):
        (x0, y0), (x1, y1) = pts[j], pts[j + 1]
        if give > 0 and j + 1 == bad:
            x1 -= 26 * give; y1 += 34 * give
        elif give > 0 and j == bad:
            x0 += 26 * give; y0 += 34 * give
        c.poly([(x0, y0), (x1, y1), (x1, y1 + thick), (x0, y0 + thick)],
               fill=S["ink"] if c.style != "glow_vector" else (200, 214, 235), outline=None)
    for i, (x, top) in enumerate(pts):
        if i == bad and give > 0:
            c.poly([(x - 28, base), (x + 28, base), (x + 28 + 52 * give, top + thick),
                    (x - 28 + 52 * give, top + thick)], fill=None, outline=S["accent"], width=14)
        else:
            c.rect([x - 28, top + thick, x + 28, base], fill=S["ink"] if c.style != "glow_vector"
                   else (150, 168, 196), outline=None)
    c.line([(80, base), (W - 80, base)], S["accent"], width=8)
    if give > 0.55:
        x = left + bad * span
        top, bot = pts[bad][1], pts[bad][1] + thick
        c.line([(x - 52, top - 6), (x - 16, top + thick * 0.30), (x - 44, top + thick * 0.60),
                (x - 8, bot + 6)], S["accent"], width=11)
    # type: heavy, sized for a phone
    # the label shrinks rather than running off the frame: it is the one line that says what the
    # card is, and half of it off the edge is worse than all of it smaller
    label = str(spec.get("label") or "")
    size = 62
    while size > 34 and c.measure(label, size) > (W - 200) * u:
        size -= 4
    # the label and the credit are the renderer's footer now, drawn once for every card
    if deck:
        c.text(100, deck_y - 64, deck, 38, S["mute"], anchor="lm")
    # the credit, wrapped against the canvas scale so it cannot run off the frame
    # label and credit come from the shared footer


# A comparison is not a mechanism: it says twice as fast and never why. It is allowed as a
# supporting beat and refused as the card that teaches how something works.
TEACHING = {"speed_compare": False}


def teaches(mechanism):
    return TEACHING.get(mechanism, True)




# ---------------------------------------------------------------------------
# The fraud family. A con is a mechanism too, but its parts are people: two parties, a thing that
# moves or fails to move, a thing that only looks like the thing you want, and an action that stops
# it. Owner, 31 Dec 2026, through the main agent: draw two parties, draw money moving, draw a lie
# being told, and draw a hand doing the right thing. name_reveal is the first of that family, for the
# NPCI name rule: the screen shows the bank's record where it used to show the payee's own words.
# ---------------------------------------------------------------------------

# The two tones a card can be painted in, and why each one exists.
#
# Slate is a screen: what the app showed you, or what the payee typed into it. Tan is paper: the bank's
# own record. A card turns from one to the other at its pivot, so the turn is the card's meaning and its
# second visual at the same time. Owner's note through main, 1 Jan 2027: give the grey a reason to be
# that colour, so it reads as an object in the frame instead of a rectangle behind text.
TONES = {"slate": (48, 60, 82), "tan": (178, 160, 132), "deep": (34, 44, 62)}


def _tone(v, default="slate"):
    if isinstance(v, str):
        return TONES.get(v, TONES[default])
    if isinstance(v, (list, tuple)) and len(v) == 3:
        return tuple(int(x) for x in v)
    return TONES[default]


def _panel(c, box, spec, colour=None):
    """The lit sheet behind a card.

    The owner's note, 31 Dec 2026: the black is right and a fraud watched at night on a phone needs it, so the
    luma floor is not fixed by a lighter palette. It is fixed by something bright being in the frame. The sheet
    is a screen, and a screen in a dark room is the brightest object in it.
    """
    S = STYLES[c.style]
    lit = _tone(colour if colour is not None else spec.get("panel"))
    c.rect(box, fill=lit, outline=None)
    return S


def _card_geometry(spec, band_top, band_bot, t, turned=False):
    """Where this card's sheet sits, and how big the card's own measurements are on it.

    Composition variety is the point, not decoration. Two cards that share one large field in one place
    differ only in their type, and a cut detector - and an eye - reads them as one shot. On 31 Dec 2026
    thirteen cards of the same grey form measured 6.85 seconds per cut against a 2.65 ceiling, and ten of
    the twelve boundaries changed the frame by 10 to 24 where the threshold is 25; the only two that
    registered were the two where a large lit field appeared or vanished.

    So a card is drawn 'bleed' (the sheet fills the band), 'inset' (a smaller sheet inside it) or 'split'
    (the sheet in the top half and a second slip in the bottom half), and consecutive cards never share a
    layout. The slow drift stays: it keeps the sheet alive without moving anything the viewer is reading.
    """
    # A card may also change its sheet at the turn: the composition it lands in is a second composition,
    # not the same one in another colour. Two cards that only change their type measure as one shot.
    lay = str((spec.get("layout_after") if turned else None) or spec.get("layout") or "bleed")
    # The drift is the card's own breathing: the sheet slides a little for the whole card so nothing on it
    # is ever completely still. At 34 px it measured under the gate's 1.5 frame-difference floor and a card
    # sat still for 0.58 s against a 0.5 ceiling; at 60 px over the same span the sheet keeps moving without
    # anything being added to the frame for the sake of the number.
    drift = 60 * math.sin(t * 2.6)
    top0, bot0 = band_top + 92 + drift, band_bot - 120 + drift
    if lay == "inset":
        rect = (190, top0 + 150, W - 190, bot0 - 210)
        return lay, rect, None, (rect[3] - rect[1]) / 1118.0
    if lay == "split":
        mid = top0 + int(0.60 * (bot0 - top0))
        return lay, (60, top0, W - 60, mid - 50), (60, mid + 50, W - 60, bot0), 1.0
    return lay, (60, top0, W - 60, bot0), None, 1.0


def _ink_on(tone, S):
    """Ink that can be read on the sheet it is drawn on.

    A warm sheet is not a dark screen: the same pale blue ink that reads on slate disappears on tan, and
    a name you cannot read is not a card. So a sheet above mid-luma gets dark ink, a dark mute and a
    deeper accent, and a slate sheet keeps the channel's pale ink.
    """
    lum = 0.299 * tone[0] + 0.587 * tone[1] + 0.114 * tone[2]
    if lum > 120:
        return (26, 22, 16), (104, 88, 66), (150, 92, 0)
    return S["ink"], S["mute"], S["accent"]


def _before_block(c, spec, rect, k, typed, amount, grow, tag, pal, strike=False, p=0.0):
    """What the app showed you: the amount, the field, and the name in it."""
    ink, mute, accent = pal
    left, top, right, bot = rect
    if amount:
        c.text(left + 44, top + 88 * k, amount, 76 * k, ink, anchor="lm")
        c.line([(left + 44, top + 156 * k), (right - 44, top + 156 * k)], mute, width=3)
    c.text(left + 44, top + 214 * k, "BENEFICIARY", 34 * k, mute, anchor="lm", track=6)
    row_y = top + 330 * k
    c.rect([left + 44, row_y - 64 * k, right - 44, row_y + 64 * k], fill=None, outline=mute, width=4)
    show = typed[:max(1, int(len(typed) * grow))] if grow < 1.0 else typed
    c.text(left + 76, row_y, show, 72 * k, ink, anchor="lm")
    if not strike and grow < 1.0:
        cx = left + 76 + c.measure(show, 72 * k) + 8
        c.line([(cx, row_y - 46 * k), (cx, row_y + 46 * k)], accent, width=6)
    if strike:
        w = c.measure(typed, 72 * k)
        tail = 18 * (1 + math.sin(p * 18.0))
        c.line([(left + 66, row_y), (left + 84 + w + tail, row_y)], accent, width=10)
    if tag:
        c.text(left + 76, row_y + 106 * k, tag, 38 * k, mute, anchor="lm")


def _record_block(c, spec, rect, k, bank, rule, pal, lock=True):
    """What the bank holds: the name, set as the biggest thing on the card, and the date it came from."""
    ink, mute, accent = pal
    left, top, right, bot = rect
    h = bot - top
    c.text(left + 44, top + 0.20 * h, "BANK RECORD", 34 * k, accent, anchor="lm", track=6)
    maxw = (right - 96) - (left + 76)
    size = 104 * k
    lines = _wrap(c, bank, size, maxw)
    while size > 64 * k and len(lines) > 2:
        size -= 6 * k
        lines = _wrap(c, bank, size, maxw)
    lh = int(size * 1.16)
    for i, ln in enumerate(lines[:2]):
        c.text(left + 76, top + 0.44 * h + i * lh, ln, size, ink, anchor="lm")
    if lock:
        lx, ly = right - 60, top + 0.44 * h - 20
        c.rect([lx - 30, ly - 34, lx + 30, ly + 28], fill=None, outline=ink, width=5)
        c.line([(lx - 18, ly - 34), (lx - 18, ly - 52), (lx + 18, ly - 52), (lx + 18, ly - 34)],
               ink, width=5)
    if rule:
        c.line([(left + 44, bot - 0.14 * h), (right - 44, bot - 0.14 * h)], mute, width=3)
        c.text(left + 44, bot - 0.08 * h, "From %s" % rule, 44 * k, accent, anchor="lm")
        c.text(right - 44, bot - 0.08 * h, "not editable", 40 * k, mute, anchor="rm")


def _d_name_reveal(c, spec, t, dur):
    """A payment sheet: the payee's own name for the account, and the bank's record in its place.

    The card turns at its pivot. Before the turn it is a slate screen carrying what you were shown; after
    it, a warm sheet carrying what the bank holds. The turn is a hard cut and not a fade, because the card
    has two things to say and the cut is what separates them: it is also the second visual the card needs
    to stay under the cut ceiling, which a single held composition cannot do at three seconds a card.
    """
    S = STYLES[c.style]
    typed = str(spec.get("typed_name") or "")
    bank = str(spec.get("bank_name") or "")
    rule = str(spec.get("rule_date") or "")
    amount = str(spec.get("amount") or "")
    only = str(spec.get("only") or "")
    p = max(0.0, min(1.0, t / max(1e-6, dur)))
    pivot = float(spec.get("pivot") or 0.45)
    turned = bool(spec.get("panel_after")) and p >= pivot
    band_top, band_bot = _band(spec)
    lay, rect, lower, k = _card_geometry(spec, band_top, band_bot, t, turned)
    left, top, right, bot = rect
    tone = _tone(spec.get("panel_after")) if turned else _tone(spec.get("panel"))
    pal = _ink_on(tone, S)
    ink, mute, accent = pal

    _panel(c, rect, spec, tone)
    c.rect(rect, fill=None, outline=ink, width=5)
    _living(c, spec, t, dur, rect, accent)
    tag = str(spec.get("before_tag") or "typed by the payee, or read off a QR code")

    if not turned:
        grow = min(1.0, p / max(1e-6, pivot * 0.9))
        _before_block(c, spec, rect, k, typed, amount, grow, tag, pal)
        return

    if only == "typed":
        # The payee's own words, struck out, on the sheet that says whose words they were. The strike
        # does not stop at the end of the name: it runs a little past it and back, so the card is never
        # a finished composition with nothing left to happen.
        _before_block(c, spec, rect, k, typed, amount, 1.0, "not the bank's record", pal, strike=True, p=p)
        return

    if lower is not None:
        # A split card shows both names at once: the payee's, struck, on the slip above, and the bank's
        # on the slip below. This is the episode's whole idea in one frame.
        _before_block(c, spec, rect, k, typed, amount, 1.0, "what you were shown", pal, strike=True, p=p)
        _panel(c, lower, spec, tone)
        c.rect(lower, fill=None, outline=ink, width=5)
        _record_block(c, spec, lower, 1.0, bank, rule, pal)
        return

    # A single sheet: the record takes the place of the field, and the amount and the header stay so the
    # viewer can see it is the same payment that changed.
    if amount:
        c.text(left + 44, top + 88 * k, amount, 76 * k, ink, anchor="lm")
        c.line([(left + 44, top + 156 * k), (right - 44, top + 156 * k)], mute, width=3)
    c.text(left + 44, top + 214 * k, "BENEFICIARY", 34 * k, mute, anchor="lm", track=6)
    inner = (left, top + 200 * k, right, bot)
    _record_block(c, spec, inner, k, bank, rule, pal)


def _d_hand_writes(c, spec, t, dur):
    """A name being written into a payment sheet, by the side that is not the bank.

    The pen is drawn, not a hand: a hand made of primitives reads as a mitten. A pen at the caret says
    the same thing and stays honest about what the card is. When the card has a lower slip, the turn is
    that slip arriving underneath the name: on the opening card it arrives empty, which is the whole
    line - he wrote the name, and the bank never wrote it.
    """
    S = STYLES[c.style]
    name = str(spec.get("written_name") or "")
    by = str(spec.get("by_whom") or "")
    p = max(0.0, min(1.0, t / max(1e-6, dur)))
    pivot = float(spec.get("pivot") or 0.45)
    turned = bool(spec.get("panel_after")) and p >= pivot
    band_top, band_bot = _band(spec)
    lay, rect, lower, k = _card_geometry(spec, band_top, band_bot, t, turned)
    left, top, right, bot = rect
    tone = _tone(spec.get("panel_after")) if turned else _tone(spec.get("panel"))
    ink, mute, accent = _ink_on(tone, S)

    _panel(c, rect, spec, tone)
    c.rect(rect, fill=None, outline=ink, width=5)
    _living(c, spec, t, dur, rect, accent)
    c.text(left + 44, top + 78 * k, "BENEFICIARY", 34 * k, mute, anchor="lm", track=6)
    row_y = top + 300 * k
    c.rect([left + 44, row_y - 70 * k, right - 44, row_y + 70 * k], fill=None, outline=mute, width=4)

    # the name arrives one letter at a time, and the pen rides the caret
    grow = min(1.0, p / max(1e-6, pivot * 1.35))
    show = name[:max(1, int(len(name) * grow))] if grow < 1.0 else name
    c.text(left + 76, row_y, show, 74 * k, ink, anchor="lm")
    cx = left + 76 + c.measure(show, 74 * k) + 6
    # the caret keeps blinking after the last letter, so the card is still doing something at the cut
    if p < 0.96 or (math.sin(p * 26.0) > -0.2):
        c.line([(cx, row_y - 48 * k), (cx, row_y + 48 * k)], accent, width=6)
    # the pen: a body angled up and to the right from the caret, with a nib at the tip
    c.line([(cx, row_y - 6), (cx + 86 * k, row_y - 128 * k)], ink, width=12)
    c.poly([(cx - 12 * k, row_y + 10 * k), (cx + 14 * k, row_y - 6 * k), (cx + 2 * k, row_y - 26 * k)],
           fill=accent, outline=None)
    if p > pivot:
        c.text(left + 76, row_y + 116 * k, by, 40 * k, mute, anchor="lm")

    if lower is not None and turned:
        _panel(c, lower, spec, tone)
        c.rect(lower, fill=None, outline=ink, width=5)
        lh = lower[3] - lower[1]
        c.text(lower[0] + 44, lower[1] + 0.22 * lh, "BANK RECORD", 34, accent, anchor="lm", track=6)
        c.text(lower[0] + 76, lower[1] + 0.54 * lh, str(spec.get("lower_text") or "\u2014"), 96,
               ink, anchor="lm")
        if spec.get("lower_note"):
            c.text(lower[0] + 76, lower[1] + 0.80 * lh, str(spec["lower_note"]), 40, mute, anchor="lm")


def _d_pin_pause(c, spec, t, dur):
    """A finger coming down to a keypad and stopping, because the name above it is worth reading.

    The countermeasure drawn as one action rather than a list: the hand does the right thing and the
    accent is on the name, not on the pad. The card turns at its pivot: the slate pad is what you are
    about to type into, and the warm sheet after it is the name you were supposed to read first.
    """
    S = STYLES[c.style]
    name = str(spec.get("name_shown") or "")
    p = max(0.0, min(1.0, t / max(1e-6, dur)))
    pivot = float(spec.get("pivot") or 0.45)
    turned = bool(spec.get("panel_after")) and p >= pivot
    band_top, band_bot = _band(spec)
    lay, rect, lower, k = _card_geometry(spec, band_top, band_bot, t, turned)
    left, top, right, bot = rect
    tone = _tone(spec.get("panel_after")) if turned else _tone(spec.get("panel"))
    ink, mute, accent = _ink_on(tone, S)

    _panel(c, rect, spec, tone)
    _living(c, spec, t, dur, rect, accent)

    if turned:
        # the pad is gone and the name has the sheet to itself: this is the frame the card exists for
        c.rect(rect, fill=None, outline=ink, width=5)
        h = bot - top
        c.text(left + 44, top + 0.22 * h, "PAYING", 34, mute, anchor="lm", track=6)
        size = 96 * k
        lines = _wrap(c, name, size, (right - 96) - (left + 76))
        while size > 56 * k and len(lines) > 2:
            size -= 6 * k
            lines = _wrap(c, name, size, (right - 96) - (left + 76))
        for i, ln in enumerate(lines[:2]):
            c.text(left + 76, top + 0.46 * h + i * int(size * 1.16), ln, size, ink, anchor="lm")
        c.ellipse(right - 70, top + 0.46 * h, 24, fill=None, outline=accent, width=5)
        if spec.get("after_note"):
            c.text(left + 44, bot - 0.10 * h, str(spec["after_note"]), 44, accent, anchor="lm")
        return

    # before the turn: the name band, read first and accented, and the pad under it
    c.rect(rect, fill=None, outline=ink, width=5)
    c.rect([left, top, right, top + 150], fill=None, outline=accent, width=5)
    c.text(left + 40, top + 48, "PAYING", 32, mute, anchor="lm", track=6)
    c.text(left + 40, top + 104, name, 60, accent, anchor="lm")

    pad_top = top + 220
    cols = 3
    bw, bh = (right - left - 80) / cols, 120
    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9"]
    for i, kk in enumerate(keys):
        r, col = divmod(i, cols)
        x0 = left + 40 + col * bw
        y0 = pad_top + r * (bh + 26)
        c.rect([x0 + 12, y0, x0 + bw - 12, y0 + bh], fill=None, outline=mute, width=3)
        c.text(x0 + bw / 2, y0 + bh / 2, kk, 52, ink, anchor="mm")

    # the finger: down towards the first key, then stopping short of it and holding
    target_x, target_y = left + 40 + bw / 2, pad_top + bh / 2
    stop = 0.80
    kk = min(1.0, p / stop) if p < stop else 1.0
    y = target_y - 240 * (1.0 - _out(kk))
    y += 10 * math.sin(p * 16.0)
    c.ellipse(target_x, y, 46, fill=None, outline=ink, width=6)
    c.ellipse(target_x, y, 18, fill=ink, outline=None)
    if p > stop:
        # it stops, and the ring on the name says why. The ring sits at the right of the band rather
        # than after the name: a long bank name would push it off the frame.
        c.ellipse(right - 60, top + 104, 22, fill=None, outline=accent, width=5)


def _living(c, spec, t, dur, box, accent=None):
    """Motion that keeps moving the whole card, not a detail inside it.

    The measured spec for the channel the owner named says the motion that holds a viewer is typographic and
    large - a number counting, an arc sweeping - and that a still with a push-in measures 0.03 to 0.05 frame
    difference where a text change measures 0.13 to 0.19. A pulsing lock is not motion by that measure. So the
    sheet breathes on a slow sine and a rule across its top fills for the card's whole length.
    """
    S = STYLES[c.style]
    x0, y0, x1, y1 = box
    c.line([(x0 + 6, y0 + 3), (x0 + 6 + (x1 - x0 - 12) * min(1.0, t / max(1e-6, dur)), y0 + 3)],
           accent or S["accent"], width=7)





def _v_name_reveal(spec):
    err = []
    typed = str(spec.get("typed_name") or "").strip()
    bank = str(spec.get("bank_name") or "").strip()
    if not typed:
        err.append("name_reveal needs typed_name: the name the payee supplied")
    if not bank:
        err.append("name_reveal needs bank_name: the name the bank's record carries")
    if typed and bank and squeeze_name(typed) == squeeze_name(bank):
        err.append("name_reveal draws a swap, so typed_name and bank_name must differ")
    if not str(spec.get("rule_date") or "").strip():
        err.append("name_reveal needs rule_date: the card is about a rule that changed on a date")
    return err




def squeeze_name(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())




def _v_hand_writes(spec):
    err = []
    if not str(spec.get("written_name") or "").strip():
        err.append("hand_writes needs written_name: the name going into the field")
    if not str(spec.get("by_whom") or "").strip():
        err.append("hand_writes needs by_whom: whose name it is not, said in the card's own words")
    return err




def _v_pin_pause(spec):
    err = []
    if not str(spec.get("name_shown") or "").strip():
        err.append("pin_pause needs name_shown: the name the viewer is being asked to read")
    return err




def _v_mule_trail(spec):
    err = []
    if not str(spec.get("amount") or "").strip():
        err.append("mule_trail needs amount: the credit that arrives, as the viewer would see it")
    if str(spec.get("phase") or "") not in ("in", "ask", "out", "freeze", "stop"):
        err.append("mule_trail needs phase: in, ask, out, freeze or stop")
    if not str(spec.get("from_label") or "").strip():
        err.append("mule_trail needs from_label: whose account the money actually left")
    return err


def _mule_row(c, rect, label, amount, pal, note=None, accent_row=False, lock=False, strike=False):
    """One account on the trail: what it is, what it carries, and what it looks like now."""
    ink, mute, accent = pal
    left, top, right, bot = rect
    h = bot - top
    c.rect(rect, fill=None, outline=accent if accent_row else mute, width=6 if accent_row else 4)
    c.text(left + 28, top + 0.26 * h, label, 30, mute, anchor="lm", track=4)
    size = 62
    lines = _wrap(c, amount, size, (right - 56) - (left + 28))
    while size > 40 and len(lines) > 1:
        size -= 6
        lines = _wrap(c, amount, size, (right - 56) - (left + 28))
    c.text(left + 28, top + 0.58 * h, lines[0], size, ink, anchor="lm")
    if strike:
        w = c.measure(lines[0], size)
        c.line([(left + 20, top + 0.58 * h), (left + 36 + w, top + 0.58 * h)], accent, width=9)
    if note:
        c.text(left + 28, bot - 0.13 * h, note, 26, mute, anchor="lm")
    if lock:
        lx, ly = right - 52, top + 0.62 * h - 8
        c.rect([lx - 24, ly - 26, lx + 24, ly + 22], fill=None, outline=accent, width=5)
        c.line([(lx - 14, ly - 26), (lx - 14, ly - 40), (lx + 14, ly - 40), (lx + 14, ly - 26)],
               accent, width=5)


def _mule_arrow(c, x, y0, y1, pal, label=None, dashed=False):
    """Money moving between two accounts, drawn as the move and not as an arrow on a diagram."""
    ink, mute, accent = pal
    if dashed:
        steps = 9
        for i in range(steps):
            a = y0 + (y1 - y0) * i / steps
            b = y0 + (y1 - y0) * (i + 0.55) / steps
            c.line([(x, a), (x, b)], accent, width=6)
    else:
        c.line([(x, y0), (x, y1)], accent, width=7)
    c.line([(x - 18, y1 - 24), (x, y1)], accent, width=7)
    c.line([(x + 18, y1 - 24), (x, y1)], accent, width=7)
    if label:
        c.text(x + 34, (y0 + y1) / 2.0, label, 30, mute, anchor="lm")


def _d_mule_trail(c, spec, t, dur):
    """Money that arrives unasked, and the payment that is the actual fraud.

    Two parties and one account in the middle: the money comes in from an account that is not the
    sender's, and the ask is a second transfer out to a different account. The card turns at its pivot
    from the credit arriving to the payment leaving, which is the moment the story is about. The freeze
    is drawn on the middle account and not described, because the freeze is what the viewer is being
    warned about.
    """
    S = STYLES[c.style]
    amount = str(spec.get("amount") or "")
    phase = str(spec.get("phase") or "in")
    from_label = str(spec.get("from_label") or "")
    to_label = str(spec.get("to_label") or "a different account")
    note = str(spec.get("note") or "")
    p = max(0.0, min(1.0, t / max(1e-6, dur)))
    pivot = float(spec.get("pivot") or 0.45)
    turned = bool(spec.get("panel_after")) and p >= pivot
    band_top, band_bot = _band(spec)
    lay, rect, lower, k = _card_geometry(spec, band_top, band_bot, t, turned)
    left, top, right, bot = rect
    tone = _tone(spec.get("panel_after")) if turned else _tone(spec.get("panel"))
    pal = _ink_on(tone, S)
    ink, mute, accent = pal

    _panel(c, rect, spec, tone)
    c.rect(rect, fill=None, outline=ink, width=5)
    _living(c, spec, t, dur, rect, accent)

    h = bot - top
    # three rows have to fit inside the sheet with room for the arrows between them: at 0.26 and 0.11
    # the third row ran off the bottom edge and was clipped by the sheet's own border
    rh = 0.24 * h
    gap = 0.08 * h
    x0, x1 = left + 40, right - 40
    row1 = (x0, top + 0.06 * h, x1, top + 0.06 * h + rh)
    row2 = (x0, top + 0.06 * h + rh + gap, x1, top + 0.06 * h + 2 * rh + gap)
    row3 = (x0, top + 0.06 * h + 2 * rh + 2 * gap, x1, top + 0.06 * h + 3 * rh + 2 * gap)
    mid_x = (x0 + x1) / 2.0

    # the account the money really came from, and the account in the middle: always both, because the
    # whole card is that the two are not the same party
    # The counter card must not draw the loss it is warning about. Main, 1 Jan 10:47: a closing card
    # that says "send nothing back" and then shows a debit in your account is the opposite instruction.
    # So on the stop phase nothing is struck, the credit stays in your account, and no outgoing line is
    # drawn at all.
    stopping = phase == "stop"
    _mule_row(c, row1, from_label, spec.get("from_amount") or amount, pal, note=spec.get("from_note"))
    _mule_row(c, row2, spec.get("your_label") or "your account",
              spec.get("your_amount") or ("+ " + amount if (not turned or stopping) else "\u2014 " + amount),
              pal, note=((spec.get("freeze_line") or "frozen when the first victim reports")
                         if (turned and phase in ("freeze", "mule"))
                         else (spec.get("stop_note") or "the credit stays, and you tell the bank")
                         if stopping else (note if turned else spec.get("before_note"))),
              accent_row=True, lock=(phase == "freeze" and turned))

    if not turned:
        # the credit arriving: the arrow draws itself into the middle account
        y0, y1 = row1[3] + 10, row2[1] - 12
        grow = min(1.0, p / max(1e-6, pivot * 0.85))
        if phase == "ask":
            # The request comes from the account that sent the money, drawn as a line out of that
            # account and not as a phone screen with a caption. The arrow stops short of it: an arrow
            # drawn through the words prints over them.
            _mule_arrow(c, mid_x, y0, y0 + (y1 - y0) * 0.52 * grow, pal, label=None)
            c.text(mid_x, y0 + (y1 - y0) * 0.78, spec.get("ask_line") or "send it back",
                   46, ink, anchor="mm")
        else:
            _mule_arrow(c, mid_x, y0, y0 + (y1 - y0) * grow, pal,
                        label=(spec.get("in_label") or "the credit") if grow > 0.5 else None)
        return

    if stopping:
        # nothing leaves: the third account is not drawn, because a card that shows it being paid is
        # the card that teaches the wrong thing
        return

    # after the turn: the second payment, out of the middle account and into a third one
    _mule_row(c, row3, to_label, spec.get("out_amount") or amount, pal, note=spec.get("to_note"))
    y0, y1 = row2[3] + 10, row3[1] - 12
    grow = min(1.0, (p - pivot) / max(1e-6, (1.0 - pivot) * 0.7))
    _mule_arrow(c, mid_x, y0, y0 + (y1 - y0) * grow, pal,
                label=(spec.get("out_label") or "your money") if grow > 0.4 else None,
                dashed=(phase == "stop"))


MECHANISMS = {
    "lift": (_v_lift, _d_lift),
    "bore": (_v_bore, _d_bore),
    "speed_compare": (_v_speed, _d_speed),
    "arch_close": (_v_arch, _d_arch),
    "staged_rise": (_v_rise, _d_rise),
    "corrosion": (_v_corrosion, _d_corrosion),
    "collapse": (_v_collapse, _d_collapse),
    "name_reveal": (_v_name_reveal, _d_name_reveal),
    "hand_writes": (_v_hand_writes, _d_hand_writes),
    "pin_pause": (_v_pin_pause, _d_pin_pause),
    "mule_trail": (_v_mule_trail, _d_mule_trail),
}


def validate(spec):
    """Everything that must be true before a frame is drawn."""
    err = []
    # A card is an illustration, and an illustration without a label and a credit is not usable on
    # this channel: the label says what the drawing is and the credit is the licence claim. Until
    # 28 Dec 2026 only the collapse card drew them; the older mechanisms drew neither, so a card
    # could render with no credit at all.
    if not str(spec.get("label") or "").strip():
        err.append("every card needs a label: it says what the drawing is")
    if not str(spec.get("credit") or "").strip():
        err.append("every card needs a credit: an illustration that cannot be credited is not used")
    mech = spec.get("mechanism")
    if mech not in MECHANISMS:
        err.append("unknown mechanism %r" % (mech,))
    elif spec.get("role") == "explanation" and not teaches(mech):
        err.append("%s compares two numbers and never explains a mechanism: it may support a beat, "
                   "it may not be the beat that teaches" % mech)
    if spec.get("style") not in STYLES:
        err.append("unknown style %r" % (spec.get("style"),))
    if not str(spec.get("source") or "").strip():
        err.append("no source: a card that cannot point at where its facts come from keeps the photo")
    dur = float(spec.get("dur", 0) or 0)
    # 4-8 s was the rule for a card that stands alone as a beat. An explainer cuts every two to three seconds -
    # the measured spec for the channel the owner named has a graphic event every two to six - so a beat card is
    # shorter than a standalone one. The floor drops to 1.5 s and the ceiling stays where it was; the cut rate is
    # measured by the engine's own gate, not here.
    if not 1.5 <= dur <= 8.0:
        err.append("duration %s s is outside the 1.5-8 s a beat card is allowed" % dur)
    if mech in MECHANISMS:
        err += MECHANISMS[mech][0](spec)
    return err


def _wrap(c, text, size, maxw):
    """Greedy wrap at a size, so a long label becomes two readable lines instead of one cut one."""
    out, line = [], ""
    for w in text.split():
        trial = (line + " " + w).strip()
        if line and c.measure(trial, size) > maxw:
            out.append(line); line = w
        else:
            line = trial
    if line:
        out.append(line)
    return out


def _padded(c, x, y, s, size, colour):
    """Text with the ground behind it, for a label that sits on top of the drawing's own lines."""
    S = STYLES[c.style]
    w = c.measure(s, size)
    box = [x - w / 2 - 12, y - size * 0.66, x + w / 2 + 12, y + size * 0.66]
    c.rect(box, fill=S["ground"], outline=None)
    # the glow layer is composited last, so an arrow drawn into it would print straight over the
    # name that sits in front of it: the pad has to clear both layers, not just the base image
    u = getattr(c, "u", 1)
    c.gd.rectangle([box[0] * u, box[1] * u, box[2] * u, box[3] * u], fill=(0, 0, 0, 0))
    c.text(x, y, s, size, colour)


FULL_BAND = (170, 1500)


def _band(spec):
    """Where a card may draw. 'full' fills the vertical frame.

    The owner, 31 Dec 2026, looking at the first fraud card on a phone: the card sat in the top third of
    1080x1920 with two thirds of black under it, and the two names that are the whole point needed
    squinting at. A card that says 'band': 'full' draws from 170 to 1500, which fills the frame and stays
    clear of the label above and the credit line at the foot. The older cards keep the band they were
    composed for until they are re-composed one at a time.
    """
    if str(spec.get("band") or "") == "full":
        return FULL_BAND
    return (CONTENT_TOP, CONTENT_BOT)



def _footer(c, spec):
    """The label above and the credit below, drawn once for every card rather than per mechanism."""
    S = STYLES[c.style]
    u = getattr(c, "u", 1)
    band_top, band_bot = _band(spec)
    label = str(spec.get("label") or "")
    # The label wraps before it shrinks: three of the seven mechanisms were drawing a sentence that
    # ran off the right edge at the smallest size, and half a label is worse than two short lines.
    size = 58
    lines = _wrap(c, label, size, (W - 200) * u)
    while len(lines) > 2 and size > 36:
        size -= 4
        lines = _wrap(c, label, size, (W - 200) * u)
    if len(lines) > 1:
        size = min(size, 46)
        lines = _wrap(c, label, size, (W - 200) * u)[:2]
        c.rect([60, band_top - 34, W - 60, band_top + 74], fill=S["ground"], outline=None)
        for k, ln in enumerate(lines):
            c.text(100, band_top + 4 + k * 46, ln, size, S["ink"], anchor="lm")
    else:
        c.rect([60, band_top + 2, W - 60, band_top + 66], fill=S["ground"], outline=None)
        c.text(100, band_top + 30, lines[0], size, S["ink"], anchor="lm")
    credit = "Illustration, not a photograph \u00b7 " + str(spec.get("credit") or "")
    maxw = (W - 200) * u
    words, line, lines = credit.split(), "", []
    for w in words:
        trial = (line + " " + w).strip()
        if c.measure(trial, 28) > maxw and line:
            lines.append(line); line = w
        else:
            line = trial
    if line:
        lines.append(line)
    # the credit sits on its own strip: the mechanisms were drawn to fill the frame before the footer
    # existed, and their own bottom labels ran straight through the licence line
    strip_top = band_bot - 96
    c.rect([60, strip_top, W - 60, band_bot - 6], fill=S["ground"], outline=None)
    for k, ln in enumerate(lines[:2]):
        c.text(100, strip_top + 18 + k * 34, ln, 28, S["mute"], anchor="lm")


def render(spec, t, dur, w=W, h=H):
    # One ground. The library had three grounds (near-black, navy, cream) and three cards in one
    # episode would flicker between three products. Near-black is the channel's ground; a variant
    # has to ask for itself and say why.
    style = spec["style"]
    if style != "glow_vector" and not (spec.get("variant") and str(spec.get("variant_why") or "").strip()):
        style = "glow_vector"
    c = Canvas(style)
    if spec["style"] == "blueprint":
        c.grid()
    MECHANISMS[spec["mechanism"]][1](c, spec, t, dur)
    _footer(c, spec)
    img = c.finish()
    return img.resize((w, h), Image.LANCZOS) if (w, h) != (W, H) else img


def _encode(spec, out, fps=30):
    dur = float(spec["dur"])
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", "%dx%d" % (W, H), "-r", str(fps), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(int(round(dur * fps))):
        enc.stdin.write(render(spec, i / float(fps), dur).convert("RGB").tobytes())
    enc.stdin.close()
    enc.wait()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--out")
    ap.add_argument("--stills", help="comma separated times, writes /tmp/card-<t>.png")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    errs = validate(spec)
    for e in errs:
        print("INVALID: " + e)
    if a.check_only:
        print("VALID" if not errs else "REJECTED (%d)" % len(errs))
        return 0 if not errs else 2
    if errs:
        print("not rendering: the beat keeps its photograph")
        return 2
    if a.stills:
        for s in a.stills.split(","):
            t = float(s)
            render(spec, t, float(spec["dur"])).convert("RGB").save("/tmp/card-%.1f.png" % t)
            print("wrote /tmp/card-%.1f.png" % t)
    if a.out:
        _encode(spec, a.out)
        print("wrote " + a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
