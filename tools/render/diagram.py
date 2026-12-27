"""Diagram cards: one script line in, one 4-8 s animated mechanism card out, 1080x1920.

A card is data first and pixels second. The spec carries the geometry, the numbers, the direction
of the motion and where those facts came from. validate() checks the physics before a single frame
is drawn: water in a lift goes up at every stage, a bore advances from its portal and never
backwards, an arch's two halves meet at the crown with the deck under it, a staged rise never
falls. A card that fails validation is not rendered at all, and the beat keeps its photograph.

    python3 tools/render/diagram.py --spec card.json --check-only
    python3 tools/render/diagram.py --spec card.json --out /tmp/card.mp4
    python3 tools/render/diagram.py --spec card.json --stills 0.5,2.0,3.5

Six mechanisms ship: lift, bore, speed_compare, arch_close, staged_rise, corrosion, and teardown.
A teardown (added 27 Dec 2026, from a reference reel's exploded-view style) takes an object apart on
the axis it is built on: every part keeps its place in the assembly order, none turns or scales, and
only the one part the story turns on may leave. Specs live in tools/render/cards/.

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
    top, bot = CONTENT_TOP + 120, CONTENT_BOT - 60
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

    for i, s in enumerate(st):
        a = _out(_seg(t, 0.35 + i * 0.5, 0.8 + i * 0.5))
        if a <= 0:
            continue
        px, py = pt[i]
        py += (1 - a) * 90
        c.rect([px - 24, py - 24, px + 24, py + 24], fill=S["ground"], outline=S["ink"],
               width=4, rot=-2.0 if c.style == "paper_collage" else 0)
        c.ellipse(px, py, 9, fill=S["accent"])
        c.text(px, py - 56, s.get("label", "STAGE %d" % (i + 1)), 34, S["ink"])
        if s.get("elev_label"):
            c.text(px, py + 58, s["elev_label"], 28, S["mute"])
        # the lift: water leaves this station and arrives higher up the route, never lower
        ga = _out(_seg(t, 0.6 + i * 0.5, 1.15 + i * 0.5))
        if ga > 0 and i + 1 < n:
            nx, ny = pt[i + 1]
            mx, my = (px + nx) / 2.0, (py + ny) / 2.0
            c.arrow(px + 34, py - 34, mx + 34 * ga, my - 34 * ga, S["accent"], width=6)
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
    base, crown = CONTENT_BOT - 60, CONTENT_TOP + 120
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
    c.text(x_in, mid + r + 40, spec["portal_label"], 30, S["mute"],
           anchor="lm" if left else "rm")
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
    base = CONTENT_BOT - 120
    full = 620.0
    for i, (d, v) in enumerate(((l, lv), (r, rv))):
        x = 220 if i == 0 else 620
        g = _out(_seg(t, 0.25 + i * 0.25, 0.95 + i * 0.25))
        h = full * (v / mx) * g
        c.rect([x, base - h, x + 170, base], fill=S["accent"] if i == 0 else S["ink"],
               outline=None, rot=(-1.5 if i == 0 else 1.2) if c.style == "paper_collage" else 0)
        c.text(x + 85, base - h - 40, "%s %s" % (int(round(v * g)), spec["unit"]), 40, S["ink"])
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
    return err


def _d_arch(c, spec, t, dur):
    S = STYLES[c.style]
    n = int(spec.get("segments", 6))
    span, rise = float(spec["span"]), float(spec["rise"])
    cx = W / 2.0
    spring = CONTENT_BOT - 90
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
    base = CONTENT_BOT - 100
    top_y = base - 560
    dam_x = 760
    water = {"blueprint": (30, 88, 142), "paper_collage": (206, 196, 178),
             "glow_vector": (22, 30, 44)}[c.style]
    lvl_y = lambda m: base - 560 * (float(m) / final)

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
    base = CONTENT_BOT - 90
    top = CONTENT_TOP + 120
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
    c.text(W / 2.0, top - 92, "%s YEARS" % ("{:,}".format(int(years)) if years == int(years) else "%g" % years), 36, S["ink"])
    return

# ---------------------------------------------------------------------------
# teardown: an object taken apart along the axis it is built on
#
# The reel's ninth style, and the only one of the ten that carries information rather than an
# effect: an object's parts separate along their real assembly axis, each one named. What makes it
# honest is what it refuses to do. A part never leaves its axis, never overtakes the part above it,
# never turns or scales, and only the part the story turns on may leave the object at all. The
# exploded order is the assembly order, so the card says how the thing is put together, not how a
# camera feels about it.
# ---------------------------------------------------------------------------

TEARDOWN_SHAPES = ("bar", "rod", "plate", "body", "valve", "pipe")
PART_H = {"bar": 46, "rod": 124, "plate": 32, "body": 224, "valve": 28, "pipe": 150}
PART_W = {"bar": 320, "rod": 30, "plate": 196, "body": 240, "valve": 168, "pipe": 64}
TEARDOWN_GAP = 28.0


def _v_teardown(spec):
    err = []
    if spec.get("axis") != "y":
        err.append("a teardown separates parts on the axis the object is built on; only axis 'y' is drawn")
    parts = spec.get("parts") or []
    if not 2 <= len(parts) <= 6:
        err.append("a teardown shows 2 to 6 parts; %d is not a card a viewer can read in one beat"
                   % len(parts))
    ids = [p.get("id") for p in parts]
    if len(set(ids)) != len(ids):
        err.append("part ids must be unique")
    if not str(spec.get("parts_source") or "").strip():
        err.append("a teardown needs parts_source: the parts come from a source, not from the drawer")
    for p in parts:
        if not str(p.get("label") or "").strip():
            err.append("part %r has no label: an unlabelled part is decoration, not a teardown"
                       % (p.get("id"),))
        if not str(p.get("from") or "").strip():
            err.append("part %r has no from: a name no source gives is an invented name"
                       % (p.get("id"),))
        if p.get("shape") not in TEARDOWN_SHAPES:
            err.append("part %r has shape %r; known shapes are %s"
                       % (p.get("id"), p.get("shape"), ", ".join(TEARDOWN_SHAPES)))
    drivers = [p for p in parts if p.get("driver")]
    if len(drivers) != 1:
        err.append("exactly one part must be marked driver: the part the story turns on")
    rm = spec.get("removal")
    if rm:
        if rm.get("id") not in ids:
            err.append("removal names %r, which is not a part" % (rm.get("id"),))
        elif not any(p.get("driver") for p in parts if p.get("id") == rm.get("id")):
            err.append("only the driver may leave the object: %r is not the driver" % (rm.get("id"),))
        if rm.get("dir") not in ("left", "right"):
            err.append("a removal needs dir left or right")
    total = sum(PART_H.get(p.get("shape"), 0) for p in parts)
    tall = total + TEARDOWN_GAP * max(0, len(parts) - 1)
    band = CONTENT_BOT - CONTENT_TOP - 40
    if tall > band:
        err.append("the exploded stack is %d px tall; a card has %d px of band" % (tall, band))
    return err


def _paper(c, S):
    return S["ground"] if c.style == "paper_collage" else None


def _part(c, S, shape, cx, y, w, h, live):
    """One part of the object, drawn where it sits. Geometry only: the part never turns or scales."""
    f = _paper(c, S)
    x0, x1 = cx - w / 2.0, cx + w / 2.0
    if shape == "bar":
        # the lever: one bar with its pivot at the end that meets the rod
        c.rect([x0, y, x1, y + h], fill=f, outline=S["ink"], width=4,
               rot=(-7.0 if c.style == "paper_collage" else 0.0))
        c.ellipse(x1 - 6, y + h / 2.0, 11, fill=S["accent"] if live else f, outline=S["ink"], width=3)
    elif shape == "rod":
        c.rect([cx - w / 2.0, y, cx + w / 2.0, y + h], fill=f, outline=S["ink"], width=4)
        for yy in (y + 10, y + h - 10):
            c.rect([cx - w, yy - 5, cx + w, yy + 5], fill=f, outline=S["ink"], width=3)
    elif shape == "plate":
        c.rect([x0, y, x1, y + h], fill=f, outline=S["ink"], width=4)
        c.ellipse(cx, y + h / 2.0, 6, fill=None, outline=S["mute"], width=3)
    elif shape == "body":
        c.rect([x0, y, x1, y + h], fill=f, outline=S["ink"], width=5)
        c.rect([x0 + 14, y + 12, x1 - 14, y + h - 12], fill=None, outline=S["mute"], width=2)
        # the spout leaves the head on its right, where the water comes out
        c.rect([x1 - 2, y + 26, x1 + 66, y + 44], fill=f, outline=S["ink"], width=4)
        c.rect([x1 + 54, y + 42, x1 + 66, y + 78], fill=f, outline=S["ink"], width=4)
    elif shape == "valve":
        c.rect([x0, y, x1, y + h], fill=f, outline=S["ink"], width=4)
        c.ellipse(cx, y + h / 2.0, 9, fill=S["accent"], outline=S["ink"], width=3)
    else:  # pipe
        c.rect([cx - w / 2.0, y, cx + w / 2.0, y + h], fill=f, outline=S["ink"], width=4)
        for yy in range(int(y + 18), int(y + h - 10), 22):
            c.line([(cx - w / 2.0 + 4, yy), (cx + w / 2.0 - 4, yy)], S["mute"], width=2)


def _d_teardown(c, spec, t, dur):
    S = STYLES[c.style]
    parts = spec["parts"]
    n = len(parts)
    hs = [float(PART_H[p["shape"]]) for p in parts]
    ws = [float(PART_W[p["shape"]]) for p in parts]
    A = sum(hs)
    G = TEARDOWN_GAP * (n - 1)
    cy = (CONTENT_TOP + CONTENT_BOT) / 2.0
    px = 336.0                      # the object's axis; the names live to the right of it
    lx = 556.0                      # where a name starts

    u = t / max(dur, 1e-6)
    # the object comes apart, stays apart, and keeps performing: a slow drift, never a frozen frame
    e = _out(_seg(u, 0.06, 0.34))
    drift = 3.0 * math.sin(2.0 * math.pi * u)

    rm = spec.get("removal") or {}
    rd = _inout(_seg(u, 0.60, 0.86)) if rm else 0.0
    sgn = -1.0 if rm.get("dir") == "left" else 1.0

    if e > 0.15:
        # the axis the object is built on, dash and dot, so the gaps read as one stack
        ya = cy - A / 2.0 - e * G / 2.0 + drift
        yb = cy + A / 2.0 + e * G / 2.0 + drift
        yy = ya
        while yy < yb:
            c.line([(px, yy), (px, min(yy + 14, yb))], S["mute"], width=2)
            yy += 26

    for i, p in enumerate(parts):
        y = cy - A / 2.0 + sum(hs[:i]) + e * TEARDOWN_GAP * (i - (n - 1) / 2.0) + drift
        dx = 0.0
        live = False
        if rm and p.get("id") == rm.get("id"):
            # the one part allowed to leave: it goes sideways, out of the object it was driving
            dx = sgn * 900.0 * rd
            live = True
        _part(c, S, p["shape"], px + dx, y, ws[i], hs[i], live)

        # the name: a leader from the part to its label, drawn as the part settles
        la = _out(_seg(u, 0.26 + 0.045 * i, 0.36 + 0.045 * i))
        if rm and p.get("id") == rm.get("id") and rd > 0.35:
            la = 0.0          # the part has left; its name leaves with it, and the slot stays empty
        if la > 0:
            edge = px + dx + ws[i] / 2.0 + (66 if p["shape"] == "body" else 10)
            my = y + hs[i] / 2.0
            c.line([(edge, my), (edge + (lx - 24 - edge) * la, my)], S["mute"], width=3)
            c.rect([lx - 22, my - 9, lx - 4, my + 9], fill=S["accent"] if la > 0.9 else None,
                   outline=S["accent"], width=3)
            c.text(lx + 6, my, p["label"], 40, S["ink"], anchor="lm", track=1)

    # what the object was made of, said once, under the stack
    if _seg(u, 0.44, 0.60) > 0:
        c.text(px, CONTENT_BOT - 18, spec.get("object", "THE OBJECT").upper(), 30, S["mute"], track=2)
    return


MECHANISMS = {
    "lift": (_v_lift, _d_lift),
    "bore": (_v_bore, _d_bore),
    "speed_compare": (_v_speed, _d_speed),
    "arch_close": (_v_arch, _d_arch),
    "staged_rise": (_v_rise, _d_rise),
    "corrosion": (_v_corrosion, _d_corrosion),
    "teardown": (_v_teardown, _d_teardown),
}


def validate(spec):
    """Everything that must be true before a frame is drawn."""
    err = []
    mech = spec.get("mechanism")
    if mech not in MECHANISMS:
        err.append("unknown mechanism %r" % (mech,))
    if spec.get("style") not in STYLES:
        err.append("unknown style %r" % (spec.get("style"),))
    if not str(spec.get("source") or "").strip():
        err.append("no source: a card that cannot point at where its facts come from keeps the photo")
    dur = float(spec.get("dur", 0) or 0)
    if not 4.0 <= dur <= 8.0:
        err.append("duration %s s is outside the 4-8 s a card is allowed" % dur)
    if mech in MECHANISMS:
        err += MECHANISMS[mech][0](spec)
    return err


def render(spec, t, dur, w=W, h=H):
    c = Canvas(spec["style"])
    if spec["style"] == "blueprint":
        c.grid()
    MECHANISMS[spec["mechanism"]][1](c, spec, t, dur)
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
