"""Animated inserts: the beats a photograph cannot explain.

His word, 25 Dec 2026: "we can use animations in between wherever required". Photographs and clips
stay the spine of an episode; an insert replaces the still on the one or two lines that carry a
quantity, a change over time or a mechanism, and it obeys the seven style rules in docs/STYLE.md.

This module draws one insert frame as a pure function of (spec, t, dur). tools/render/engine.py
calls it, so an insert is a scene like any other: the same caption layer, the same credit line, the
same gates. With the switch off nothing here is called and the episode renders exactly as it does
today.

    from motion import render
    im = render(spec, t, dur, W, H, K, font_path)   # -> RGBA at W x H

Rules that live in this file:
  rule 2  one accent for the thing that carries meaning, everything else ink on paper
  rule 4  the subject fills the frame, never a small diagram in the middle of empty ground
  rule 5  every number is a pure function of t, eased and rounded, and it counts something the
          viewer can see (the marks), never a figure the story has not established
  rule 6  a carrier: the same mark changes, rather than one drawing fading into another
  rule 7  the frame keeps performing through the hold, with one stretch of stillness before the
          payoff; the last 0.34 s leaves upward so the cut lands mid-motion (rule 1)

Coordinates are written for 1080x1920 and multiplied by u = K * SS, where SS is the supersample
factor: shapes are drawn at 2x and reduced, so edges are clean at 1080p and at 4K.
"""
import math

from PIL import Image, ImageDraw, ImageFont

INK = (23, 19, 14)
PAPER = (242, 236, 225)
ACCENT = (255, 178, 20)   # the caption's own amber: one accent for the whole film (rule 2)
DIM = (150, 142, 130)
SOFT = (90, 84, 76)

SS = 2


def _clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def _seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return _clamp((t - a) / (b - a))


def _p4out(x):
    return 1 - (1 - x) ** 4


def _p4in(x):
    return x ** 4


def _cubic_out(x):
    return 1 - (1 - x) ** 3


def _expo_out(x):
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def _font(path, size):
    return ImageFont.truetype(path, max(8, int(size)))


def _centred(d, y, s, font, fill, W):
    w = d.textlength(s, font=font)
    d.text(((W - w) / 2.0, y), s, font=font, fill=fill)


def _fit(path, s, max_w, max_px, probe):
    """Largest size at which `s` fits max_w, never above max_px."""
    size = int(max_px)
    while size > 24:
        f = _font(path, size)
        if probe.textlength(s, font=f) <= max_w:
            return f
        size -= 4
    return _font(path, 24)


# --------------------------------------------------------------------------- the inserts
# Every function draws on a canvas of (W, H) that is already supersampled, so a coordinate written
# in 1080-space is multiplied by u.


def _unit_chart(spec, t, dur, W, H, u, fp):
    """A quantity made countable: N marks of M, the rest marked as scarred.

    spec: {"type":"unit_chart","value":3,"total":10,"label":"IN TEN","scar":true}
    """
    value = int(spec.get("value", 3))
    total = int(spec.get("total", 10))
    label = str(spec.get("label", "IN TEN")).upper()
    img = Image.new("RGBA", (W, H), PAPER + (255,))
    d = ImageDraw.Draw(img)

    cols = 5 if total > 5 else total
    rows = int(math.ceil(total / float(cols)))
    gap = 150.0 * u
    r = 60.0 * u
    top = 400.0 * u
    for k in range(total):
        cx = W / 2.0 + ((k % cols) - (cols - 1) / 2.0) * gap
        cy = top + (k // cols) * (gap * 1.15)
        a = _p4out(_seg(t, 0.10 + k * 0.035, 0.34 + k * 0.035))
        if a <= 0:
            continue
        pop = 1.0 + 0.10 * (1.0 - a)
        rr = r * pop
        if k < value:
            fill_a = _p4out(_seg(t, 0.85 + k * 0.18, 1.10 + k * 0.18))
            if fill_a > 0:
                fr = rr * (0.25 + 0.75 * fill_a)
                d.ellipse([cx - fr, cy - fr, cx + fr, cy + fr], fill=ACCENT)
        elif spec.get("scar", True):
            ha = _seg(t, 2.35 + (k - value) * 0.05, 2.65 + (k - value) * 0.05)
            if ha > 0:
                # the hatch is clipped to the mark, so it reads as a scar inside it and not as
                # lines crossing the row (a still cannot show this; that is why it is an insert)
                n = max(1, int(round(11 * ha)))
                layer = Image.new("RGBA", (int(2 * rr) + 4, int(2 * rr) + 4), PAPER + (255,))
                ld = ImageDraw.Draw(layer)
                for j in range(n):
                    off = (2 * rr) * (j / 10.0)
                    ld.line([off - 2 * rr, 2 * rr + 2, off + 2 * rr, -2], fill=DIM, width=max(1, int(4 * u)))
                mask = Image.new("L", layer.size, 0)
                ImageDraw.Draw(mask).ellipse([2, 2, 2 * rr, 2 * rr], fill=255)
                img.paste(layer, (int(cx - rr - 2), int(cy - rr - 2)), mask)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=INK, width=max(2, int(8 * u)))

    # the group frame draws on around the marks (rule 4: the subject holds the frame)
    fa = _p4out(_seg(t, 0.30, 0.75))
    if fa > 0:
        x0 = W / 2.0 - (cols - 1) / 2.0 * gap - r - 40 * u
        x1 = W / 2.0 + (cols - 1) / 2.0 * gap + r + 40 * u
        y0 = top - r - 40 * u
        y1 = top + (rows - 1) * gap * 1.15 + r + 40 * u
        mid = (y0 + y1) / 2.0
        h = (y1 - y0) / 2.0 * fa
        d.rectangle([x0, mid - h, x1, mid + h], outline=INK, width=max(2, int(6 * u)))

    q = spec.get("quiet") or [0, 0]
    if q[0] <= t < q[1]:
        return img                      # the caption layer holds the one big word here
    counted = int(round(_cubic_out(_seg(t, 0.85, 1.45)) * value))
    big = _font(fp, 190 * u)
    small = _font(fp, 60 * u)
    base = top + rows * gap * 1.15 + 40 * u
    num = str(counted)
    w = d.textlength(num, font=big)
    d.text((W / 2.0 - w - 20 * u, base), num, font=big, fill=ACCENT)
    d.text((W / 2.0 + 20 * u, base + 70 * u), label, font=small, fill=INK)
    return img


def _word_origin(spec, t, dur, W, H, u, fp):
    """A word's origin, type led: the root draws, then grows into the word we use.

    spec: {"type":"word_origin","root":"VACCA","word":"VACCINATION","gloss":"Latin for cow"}
    """
    root = str(spec.get("root", "")).upper()
    word = str(spec.get("word", "")).upper()
    gloss = str(spec.get("gloss", ""))
    img = Image.new("RGBA", (W, H), PAPER + (255,))
    d = ImageDraw.Draw(img)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))

    grow = _expo_out(_seg(t, 1.05, 1.55))
    root_size = (250 - 96 * grow) * u
    fr = _font(fp, root_size)
    root_y = (560 - 150 * grow) * u
    root_a = _p4out(_seg(t, 0.05, 0.35))
    if root_a > 0:
        _centred(d, root_y, root, fr, INK if root_a > 0.5 else DIM, W)

    ra = _p4out(_seg(t, 0.35, 0.85))
    if ra > 0:
        y = root_y + fr.size * 1.24
        # the rule is exactly as wide as the root it underlines, so the two read as one mark
        half = (d.textlength(root, font=fr) / 2.0 + 6 * u) * ra
        d.line([W / 2.0 - half, y, W / 2.0 + half, y], fill=ACCENT, width=max(2, int(7 * u)))

    if grow > 0:
        fw = _fit(fp, word, 900 * u, 190 * u, probe)
        wy = (770 + 40 * (1 - grow)) * u
        total_w = d.textlength(word, font=fw)
        x = (W - total_w) / 2.0
        for i, ch in enumerate(word):
            a = _p4out(_seg(t, 1.05 + i * 0.035, 1.35 + i * 0.035))
            if a <= 0:
                continue
            cw = d.textlength(ch, font=fw)
            d.text((x, wy + (1 - a) * 40 * u), ch, font=fw, fill=INK if a > 0.4 else DIM)
            x += cw

    ga = _p4out(_seg(t, 1.95, 2.25))
    if ga > 0 and gloss:
        fg = _font(fp, 56 * u)
        _centred(d, 960 * u, gloss, fg, SOFT if ga > 0.5 else DIM, W)
    return img


def _bar_compare(spec, t, dur, W, H, u, fp):
    """Two shares of one whole, bars growing from a shared baseline.

    spec: {"type":"bar_compare","left":{"value":30,"label":"DIED"},"right":{"value":70,"label":"SURVIVED"}}
    """
    left = spec.get("left", {})
    right = spec.get("right", {})
    img = Image.new("RGBA", (W, H), PAPER + (255,))
    d = ImageDraw.Draw(img)
    vals = [float(left.get("value", 30)), float(right.get("value", 70))]
    top = 430.0 * u
    bottom = 980.0 * u
    for i, (v, side) in enumerate(zip(vals, (left, right))):
        cx = W * (0.30 if i == 0 else 0.70)
        g = _p4out(_seg(t, 0.15 + i * 0.12, 0.95 + i * 0.12))
        bw = 210.0 * u
        y0 = bottom - (bottom - top) * (v / 100.0) * g
        d.rectangle([cx - bw / 2, y0, cx + bw / 2, bottom], fill=ACCENT if i == 0 else INK)
        f = _font(fp, 96 * u)
        lab = _font(fp, 40 * u)
        pct = "%d%%" % int(round(v * g))
        w = d.textlength(pct, font=f)
        d.text((cx - w / 2, y0 - 140 * u), pct, font=f, fill=INK)
        t2 = str(side.get("label", "")).upper()
        w = d.textlength(t2, font=lab)
        d.text((cx - w / 2, bottom + 34 * u), t2, font=lab, fill=SOFT)
    d.line([120 * u, bottom, W - 120 * u, bottom], fill=INK, width=max(2, int(5 * u)))
    return img


TYPES = {"unit_chart": _unit_chart, "word_origin": _word_origin, "bar_compare": _bar_compare}


def render(spec, t, dur, W, H, K, font_path):
    """One insert frame, RGBA at W x H, a pure function of t."""
    fn = TYPES.get((spec or {}).get("type"))
    if fn is None:
        return Image.new("RGBA", (W, H), PAPER + (255,))
    u = float(K) * SS
    canvas = fn(spec, t, dur, W * SS, H * SS, u, font_path)
    out = canvas.resize((W, H), Image.LANCZOS)

    # rule 1: enter from below and leave upward, so both cuts land mid-motion
    off = 0.0
    if t < 0.43:
        off = 150.0 * K * (1.0 - _p4out(_seg(t, 0.0, 0.43)))
    elif t > dur - 0.34:
        off = -150.0 * K * _p4in(_seg(t, dur - 0.34, dur))
    if abs(off) > 0.5:
        moved = Image.new("RGBA", (W, H), PAPER + (255,))
        moved.paste(out, (0, int(off)))
        out = moved
    return out
