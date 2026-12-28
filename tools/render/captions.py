"""The caption layer the owner approved on 27 Dec 2026: one word at a time, white in a black box.

His words: "captions one word at a time, exactly as spoken, each word in a black box". That
replaces the amber-on-scrim captions of 22 Dec 2026, so amber comes off the caption entirely: the
accent stays in the graphics.

This module is the whole caption decision, in one place, so it can be drawn and looked at without
rendering an episode. engine.py calls draw() when content/production_config.json says
"caption_style": "word_box", and its old path is untouched otherwise.

Timing: the voice call returns audio, not word times (Sarvam text-to-speech answers with
base64 wav and nothing else), so the words of one line are spread evenly across that line's own
spoken segment. Every line re-anchors at its own start, so the drift is bounded by one line and
never accumulates across the film.

  python3 tools/render/captions.py --proof /tmp/caption_proof.png
  python3 tools/render/captions.py --selftest
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(ROOT, "assets", "fonts", "NotoSans-Bold.ttf")
FONT_DEV = os.path.join(ROOT, "assets", "fonts", "NotoSansDevanagari-Bold.ttf")

W, H = 1080, 1920
Y = 1080                  # the caption's centre line, engine_geometry.CAPTION_Y
SAFE_RIGHT = 940          # clear of the Shorts button column
TAIL = 0.30               # the last word holds this long before the scene cuts
MIN_WORD = 0.18           # no word flashes for less than this


def _devanagari(text):
    return any("\u0900" <= ch <= "\u097f" or ch in "\u200c\u200d" for ch in (text or ""))


def font(size, text=""):
    """The face the word needs. A Devanagari word in the Latin face draws as empty boxes: the
    caption layer has to pick its own font, because the channel still renders older Hindi
    episodes even though new scripts are English only."""
    path = FONT_DEV if _devanagari(text) and os.path.exists(FONT_DEV) else FONT
    return ImageFont.truetype(path, int(size))


def timings(words, dur):
    """(start, end) for every word of one spoken line, spread across that line's own segment."""
    words = [w for w in words if w]
    if not words:
        return []
    span = max(0.4, float(dur) - TAIL)
    step = span / len(words)
    if step < MIN_WORD:                       # a fast line: hold the pace and run into the tail
        step = MIN_WORD
    return [(i * step, min(float(dur), (i + 1) * step)) for i in range(len(words))]


def times_from(seg, words, dur):
    """The aligner's word times for this line, or the even spread when they do not pair up.

    A line only uses aligned times when the aligner's words pair one to one with the script's:
    a wrong pair would put the wrong word under the voice, which is worse than an even one.
    """
    if seg:
        got = [w for w in (seg.get("words") or []) if w.get("w")]
        if len(got) == len(words):
            return [(float(w["start"]), float(w["end"])) for w in got], "align"
    return timings(words, dur), "spread"


def current(words, dur, t, seg=None):
    """Which word is on screen at t, and when it came on."""
    ts, _how = times_from(seg, words, dur)
    if not ts:
        return None, 0.0
    t = max(0.0, min(float(dur), float(t)))
    for i, (a, b) in enumerate(ts):
        if a <= t < b:
            return words[i], a
    return words[-1], ts[-1][0]


def draw(img, words, dur, t, size_px=72, y=Y, k=1.0, seg=None):
    """One word, white on a black box, in the lower third and clear of the phone's UI."""
    ts, _how = times_from(seg, words, dur)
    if not ts:
        return img
    word, born = current(words, dur, t, seg)
    if not word:
        return img
    pop = 0.94 + 0.06 * min(1.0, max(0.0, (t - born) / 0.10))
    size = int(size_px * k * pop)
    f = font(size, word)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(ov)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    tw = probe.textlength(word, font=f)
    pad_x, pad_y = int(size * 0.30), int(size * 0.20)
    box_w, box_h = tw + 2 * pad_x, size + 2 * pad_y
    max_w = 2 * (SAFE_RIGHT - W // 2)
    if box_w > max_w:                         # one very long word: shrink it rather than run off
        while size > 40 and box_w > max_w:
            size -= 4
            f = font(size, word)
            tw = probe.textlength(word, font=f)
            pad_x, pad_y = int(size * 0.30), int(size * 0.20)
            box_w, box_h = tw + 2 * pad_x, size + 2 * pad_y
    x0 = (W - box_w) / 2
    y0 = y - box_h / 2
    dd.rounded_rectangle((x0, y0, x0 + box_w, y0 + box_h), radius=int(size * 0.14),
                         fill=(0, 0, 0, 235))
    dd.text((x0 + pad_x, y0 + pad_y - size * 0.10), word, font=f, fill=(255, 255, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), ov)


def selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    ts = timings("the bridge held for a hundred and nineteen years".split(), 3.0)
    check("every word gets a slot", len(ts) == 9, str(len(ts)))
    check("slots do not overlap and end inside the line",
          all(ts[i][1] <= ts[i + 1][0] + 1e-9 for i in range(len(ts) - 1)) and ts[-1][1] <= 3.0)
    check("a word is on screen for the middle of the line",
          current("a b c".split(), 1.5, 0.75)[0] == "b")
    check("past the end the last word still shows", current("a b c".split(), 1.5, 9.0)[0] == "c")
    im = Image.new("RGB", (W, H), (40, 40, 40))
    out = draw(im, "bridge".split(), 2.0, 0.4)
    dev = draw(Image.new("RGB", (W, H), (40, 40, 40)), ["सड़क".strip()], 2.0, 0.4)
    check("a Devanagari word draws too", dev.size == (W, H))
    check("drawing returns a frame of the same size", out.size == (W, H))
    px = out.load()
    box_hit = any(sum(px[x, Y][:3]) < 90 for x in range(0, W, 7))
    check("a black box is drawn behind the word", box_hit)
    print("CAPTION SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


def proof(dest):
    """A strip of frames from a real script line, over a plain grey field, so it can be looked at."""
    words = ("He built a bridge that had to carry a river, and it stood for a hundred years".split())
    dur = 4.2
    frames = []
    for t in (0.1, 0.9, 1.8, 2.7, 3.6):
        base = Image.new("RGB", (W, H), (58, 58, 58))
        frames.append(draw(base, words, dur, t))
    sheet = Image.new("RGB", (W * len(frames), H), (58, 58, 58))
    for i, f in enumerate(frames):
        sheet.paste(f.convert("RGB"), (i * W, 0))
    sheet.resize((sheet.width // 3, sheet.height // 3)).save(dest)
    print("wrote", dest, sheet.size)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--proof" in sys.argv:
        proof(sys.argv[sys.argv.index("--proof") + 1])
        sys.exit(0)
    print(__doc__)
