#!/usr/bin/env python3
"""Bharat Engine - one file, one job: make a Short a stranger cannot swipe past.

The pipeline this replaces built every episode correctly and none of them was watched.
So the engine has three rules and refuses an episode that breaks them:

  1. The first frame carries the whole video. Best image, hook spoken over it, no black, no title card.
  2. Nothing holds. A visual change on every spoken card, capped at 2.5 s.
  3. It loops. The last frame is the first frame, so a replay is seamless and free.

Everything else (facts, sources, licences) is inherited from the existing pipeline and is not
re-implemented here. This engine assumes it is handed a fact-checked script.

Usage:
  python3 bharat_engine.py build episodes/chand.json
  python3 bharat_engine.py gate out/chand.mp4
"""
import json, math, os, re, subprocess, sys, tempfile, shutil

def _bin(name, fallbacks):
    found = shutil.which(name)
    if found:
        return found
    for f in fallbacks:
        if os.path.exists(f):
            return f
    return name


FFMPEG = _bin("ffmpeg", ["/opt/instinct/media/bin/ffmpeg", "/usr/local/bin/ffmpeg"])
FFPROBE = _bin("ffprobe", ["/opt/instinct/media/bin/ffprobe", "/usr/local/bin/ffprobe"])

W, H, FPS = 1080, 1920, 30
MAX_CARD = 2.5          # seconds a visual may hold
TARGET = (40.0, 62.0)   # the series runs 45 to 60 s; a 15 s cut is a different product
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import channel_locale as CL  # noqa: E402  - which language the channel speaks
_FONTS_HI = [
    # The repo's own font comes first. It was committed on 15 Dec 2026 and never used, because this
    # list only looked at the system: on 16 Dec 2026 the Kailasa build fell through to DejaVuSans,
    # which has no Devanagari, and every caption on the uploaded video was a box.
    os.path.join(ROOT, "assets", "fonts", "NotoSansDevanagari-Bold.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Medium.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
]
# English needs a Latin face: Devanagari Bold has no Latin letters worth reading at 96 px. The repo
# carries Noto Sans Bold for this, so the build never depends on the runner's fonts.
_FONTS_EN = [
    os.path.join(ROOT, "assets", "fonts", "NotoSans-Bold.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_CANDIDATES = _FONTS_EN if CL.EN else _FONTS_HI
# DejaVu and plain NotoSans are gone from this list on purpose: neither has a Devanagari glyph, so
# either one produces boxes on every caption. A font that cannot draw Hindi is not a fallback.


def draws_devanagari(path):
    """True when the font really has a Devanagari glyph, not just a file that exists.

    A missing glyph draws the .notdef box, which is what every caption on the 16 Dec 2026 upload
    was. Comparing the mask of a Devanagari letter with the mask of a private-use codepoint that no
    font covers tells the two apart without guessing.
    """
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(path, 64)
        return bytes(f.getmask("\u0915")) != bytes(f.getmask("\ue000"))
    except Exception:
        return False


def draws_latin(path):
    """True when the font really has Latin letters, the same test as draws_devanagari."""
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(path, 64)
        return bytes(f.getmask("A")) != bytes(f.getmask("\ue000"))
    except Exception:
        return False


def font_path():
    """The first font this box has that can actually draw the channel's script."""
    check = draws_latin if CL.EN else draws_devanagari
    for f in FONT_CANDIDATES:
        if os.path.exists(f) and check(f):
            return f
    try:
        import subprocess
        out = subprocess.run(["fc-match", "-f", "%{file}", "sans:lang=%s" % ("en" if CL.EN else "hi")],
                             capture_output=True, text=True).stdout.strip()
        if out and os.path.exists(out) and check(out):
            return out
    except Exception:
        pass
    # Refusing the build is the point: a video with boxes on every caption must not be published.
    raise SystemExit("no Devanagari font on this box; the repo has assets/fonts/NotoSansDevanagari-Bold.ttf")
CAP_PX = CL.CAPTION["px"]   # starting caption size on a 1080 wide frame: 112 Hindi, 96 English
CAP_MIN = 64                # never smaller than this; below it the text is not readable on a phone
CAP_SAFE = 0.86             # a caption line may use this much of the width, no more
CAP_Y = 0.63            # caption band centre, as a fraction of height


def sh(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("cmd failed: %s\n%s" % (cmd, p.stderr[-2000:]))
    return p.stdout


# ---------------------------------------------------------------- script -> cards
def cards_from_script(lines):
    """Split each line into caption cards of 2-4 words. A card is one thought on screen."""
    if CL.EN:
        return _cards_measured(lines)
    cards = []
    for line in lines:
        words = line.split()
        if len(words) <= 6:
            cards.append(line.strip())
            continue
        # chunk into 3-word cards, keeping the last chunk >= 2 words
        n = max(1, round(len(words) / 3))
        size = math.ceil(len(words) / n)
        for i in range(0, len(words), size):
            cards.append(" ".join(words[i:i + size]))
    return [c for c in cards if c.strip()]


def _cards_measured(lines):
    """English cards, split by measured width rather than by word count.

    English needs more characters than Hindi for the same meaning, so a three-word card can run past
    the safe area while a Hindi one of the same shape fits. Each card here is built until the next
    word would stop fitting two lines at the starting size, so a split card is a second card, never
    an overflowing line.
    """
    cards = []
    for line in lines:
        words = line.split()
        cur = ""
        for w in words:
            trial = (cur + " " + w).strip()
            if cur and fit_caption(trial) is None:
                cards.append(cur)
                cur = w
            else:
                cur = trial
        if cur:
            cards.append(cur)
    return [c for c in cards if c.strip()]


# ---------------------------------------------------------------- voice
def synth_cards(cards, workdir, audio_dir=None, tempo=0.95):
    """One audio file per card. Production passes audio_dir with Sarvam wavs (c00.wav...);
    otherwise gTTS is the stand-in voice."""
    from gtts import gTTS
    paths, durs = [], []
    for i, c in enumerate(cards):
        raw = os.path.join(workdir, "raw%02d.mp3" % i)
        if audio_dir:
            src = [os.path.join(audio_dir, "c%02d%s" % (i, ext)) for ext in (".wav", ".mp3")]
            src = next((s for s in src if os.path.exists(s)), None)
            if not src:
                raise SystemExit("missing audio for card %d in %s" % (i, audio_dir))
            sh(FFMPEG + ' -y -v error -i "%s" -ar 24000 -ac 1 "%s"' % (src, raw))
        else:
            gTTS(c, lang="en" if CL.EN else "hi").save(raw)
        p = os.path.join(workdir, "c%02d.wav" % i)
        sh(FFMPEG + ' -y -v error -i "%s" -filter:a atempo=%.3f -ar 24000 -ac 1 "%s"' % (raw, tempo, p))
        paths.append(p)
        durs.append(float(sh(FFPROBE + ' -v error -show_entries format=duration -of csv=p=0 "%s"' % p).strip()))
    return paths, durs


def join_audio(paths, durs, workdir, gap=0.10):
    """Concat cards with a short breath between. Returns the joined wav and each card's window."""
    sil = os.path.join(workdir, "gap.wav")
    sh(FFMPEG + ' -y -v error -f lavfi -i anullsrc=r=24000:cl=mono -t %.3f "%s"' % (gap, sil))
    parts, t = [], 0.0
    windows = []
    for p, d in zip(paths, durs):
        parts.append(p); windows.append((t, t + d)); t += d
        parts.append(sil); t += gap
    t -= gap
    lst = os.path.join(workdir, "audio.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write("file '%s'\n" % p)
    out = os.path.join(workdir, "voice.wav")
    sh(FFMPEG + ' -y -v error -f concat -safe 0 -i "%s" -ar 24000 -ac 1 "%s"' % (lst, out))
    return out, windows, t


# ---------------------------------------------------------------- captions
def fit_caption(text, px=None):
    """The size and lines for one card, or None when it will not fit two lines above the floor.

    Returning None is the point. The old code fell back to one line at the full size, which draws a
    card off both edges of the frame - invisible on a phone, and it reached a build unnoticed. A
    card that cannot fit is now a card that has to be split, and the caller is told so.
    """
    from PIL import Image, ImageDraw, ImageFont
    if CL.EN and re.search(r"[\u0900-\u097F]", text):
        # An English caption drawn in a Latin font turns every Devanagari letter into a box. That is
        # exactly what the 16 Dec upload did, and it must never be possible again.
        raise SystemExit("caption is not English, it carries Devanagari: %r" % text)
    px = px or CAP_PX
    d = ImageDraw.Draw(Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    for size in range(px, CAP_MIN - 1, -6):
        font = ImageFont.truetype(font_path(), size)
        words, lines, cur = text.split(), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=font) <= W * CAP_SAFE:
                cur = trial
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        orphan = len(lines) > 1 and len(lines[-1].split()) == 1
        widest = max(d.textlength(l, font=font) for l in lines)
        if len(lines) <= 2 and not orphan and widest <= W * CAP_SAFE:
            return size, font, lines
    return None


def caption_fits(text):
    """(ok, widest_px, size, lines) for one card, measured, without drawing anything."""
    from PIL import Image, ImageDraw
    got = fit_caption(text)
    if got is None:
        return False, None, None, None
    size, font, lines = got
    d = ImageDraw.Draw(Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    return True, max(d.textlength(l, font=font) for l in lines), size, lines


def make_caption(text, path):
    from PIL import Image, ImageDraw
    got = fit_caption(text)
    if got is None:
        raise SystemExit(
            "caption does not fit two lines above %d px: %r. Split the card; never draw past the edge."
            % (CAP_MIN, text))
    size, font, lines = got
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lh = int(size * 1.32)
    y0 = int(H * CAP_Y) - (len(lines) * lh) // 2
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=font)
        if tw > W * CAP_SAFE + 1:
            raise SystemExit("caption line is %d px wide, wider than the safe area: %r" % (tw, ln))
        x = (W - tw) / 2
        y = y0 + i * lh
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (3, 3), (-3, 3), (3, -3), (-3, -3), (0, 8)):
            d.text((x + dx, y + dy), ln, font=font, fill=(0, 0, 0, 190))
        d.text((x, y), ln, font=font, fill=(255, 255, 255, 255))
    img.save(path)
    return len(lines)


def plan_shots(cards, photos, windows):
    """A shot for every beat, capped at the ceiling. Hero first; the closer is shot 1 with its
    motion reversed, so the last frame is the opening frame and the replay is seamless."""
    shots, k = [], 0
    for i, (card, (s, e)) in enumerate(zip(cards, windows)):
        span = max(0.9, e - s + 0.10)
        parts = max(1, math.ceil(span / (MAX_CARD - 0.1)))
        for j in range(parts):
            st = s + span * j / parts
            dur = span / parts
            if k == 0:
                photo, crop, motion = photos[0], (0.5, 0.42, 1.00), "in"
            else:
                photo = photos[k % len(photos)]
                crop = [(0.5, 0.5, 1.00), (0.36, 0.46, 1.18), (0.64, 0.56, 1.18),
                        (0.5, 0.34, 1.10), (0.42, 0.62, 1.22), (0.58, 0.40, 1.12)][k % 6]
                motion = ["in", "out", "left", "right", "in", "out"][k % 6]
            shots.append({"photo": photo, "card": card, "start": st, "dur": dur,
                          "crop": crop, "motion": motion, "first": k == 0})
            k += 1
    # the closer: same photograph and crop as shot 1, motion reversed
    last = shots[-1]
    last["photo"], last["crop"] = shots[0]["photo"], shots[0]["crop"]
    last["motion"] = "out" if shots[0]["motion"] == "in" else "in"
    return shots


def prescale(photo, workdir):
    """One decode per photograph, not one per shot: the source JPEGs are 5000 px wide and decoding
    them forty times is what made a long episode take two minutes."""
    import hashlib
    h = hashlib.sha1(os.path.abspath(photo).encode()).hexdigest()[:10]
    out = os.path.join(workdir, "src_%s.jpg" % h)
    if not os.path.exists(out):
        sh(FFMPEG + ' -y -v error -i "%s" -vf "scale=2400:2400:force_original_aspect_ratio=decrease" -q:v 2 "%s"'
           % (photo, out))
    return out


def render_shot(shot, out, workdir, cap=None):
    dur = shot["dur"]
    cx, cy, zoom = shot["crop"]
    src = prescale(shot["photo"], workdir)
    pre = os.path.join(workdir, "pre_%s.png" % os.path.basename(out).replace(".mp4", ""))
    sh(('ffmpeg -y -v error -i "%s" -vf "scale=1350:2400:force_original_aspect_ratio=increase,'
        'crop=1350:2400:(iw-1350)*%.3f:(ih-2400)*%.3f" "%s"') % (src, cx, cy, pre))
    frames = max(2, int(round(dur * FPS)))
    if shot["motion"] == "in":
        z = "1+0.30*on/%d" % (frames - 1)
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif shot["motion"] == "out":
        z = "1.30-0.30*on/%d" % (frames - 1)
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif shot["motion"] == "left":
        z = "1.22"
        x, y = "(iw-iw/zoom)*(1-on/%d)" % (frames - 1), "ih/2-(ih/zoom/2)"
    else:
        z = "1.22"
        x, y = "(iw-iw/zoom)*on/%d" % (frames - 1), "ih/2-(ih/zoom/2)"
    zp = ("zoompan=z='%s':x='%s':y='%s':d=%d:s=%dx%d:fps=%d" % (z, x, y, frames, W, H, FPS))
    if cap:
        fc = "[0:v]%s[bg];[bg][1:v]overlay=0:0,format=yuv420p[v]" % zp
        cmd = (FFMPEG + ' -y -v error -loop 1 -i "%s" -loop 1 -i "%s" -filter_complex "%s" -map "[v]" '
               '-t %.3f -r %d -c:v libx264 -preset ultrafast -crf 18 "%s"') % (pre, cap, fc, dur, FPS, out + ".tmp.mp4")
    else:
        cmd = (FFMPEG + ' -y -v error -loop 1 -i "%s" -vf "%s,format=yuv420p" -t %.3f -r %d '
               '-c:v libx264 -preset ultrafast -crf 18 "%s"') % (pre, zp, dur, FPS, out + ".tmp.mp4")
    sh(cmd)
    os.replace(out + ".tmp.mp4", out)


def read_time(card):
    """How long one card stays on screen when nothing is spoken.

    A voice sets the pace of a narrated episode; a silent one has only the reader. This is a reading
    pace with a floor and a ceiling, so a two-word card does not blink past and a long one does not
    sit there: 0.9 s to land plus 0.30 s a word, held between 1.8 s and 2.5 s, which is the engine's
    own card ceiling and the owner's rule of a cut every two to three seconds.
    """
    words = max(1, len(card.split()))
    return max(1.8, min(MAX_CARD, 0.9 + 0.30 * words))


def music_track(total, workdir, path):
    """The only audio a silent episode has: the licensed bed, looped to length, faded at both ends.

    A narrated episode uses the bed at 0.10 under a voice. With no voice that level is inaudible, so
    the bed is the soundtrack here and sits at a level you can hear on a phone speaker.
    """
    out = os.path.join(workdir, "music.m4a")
    fade = max(0.5, total - 2.0)
    sh(FFMPEG + ' -y -v error -stream_loop -1 -i "%s" -t %.3f -af '
       '"volume=0.45,afade=t=in:st=0:d=0.8,afade=t=out:st=%.3f:d=2" '
       '-c:a aac -b:a 128k "%s"' % (path, total, fade, out))
    return out


def cards_for_episode(episode):
    """The cards this episode shows. One per script line when the beats are drawn.

    A photographed episode splits a line into two or three word cards because the caption is the only
    thing on screen. A drawn episode puts a mechanism on screen for the whole line, so splitting the line
    would restart the drawing mid-thought. The voicing step and the render step both call this, so the wav
    files and the shots cannot disagree about how many cards there are.
    """
    if episode.get("silent"):
        # One line per shot: with no voice the line IS the shot, and splitting it into two- and
        # three-word cards is what made the old format look like a caption track with pictures
        # behind it. The line has to fit two lines at the caption floor or it is a line too long.
        return [l.strip() for l in (episode.get("script") or []) if l.strip()]
    if episode.get("drawn_cards"):
        return [l.strip() for l in (episode.get("script") or []) if l.strip()]
    return cards_from_script(episode.get("script") or [])


def drawn_shot(spec, out, dur, cap=None, fps=12, words=None, wav=None, accent="", tag_wanted=True,
               wash=False):
    """Render one drawn card as a shot: every frame comes from diagram.render, not from a photograph."""
    # tools/render is not on the path when the engine runs as a script, and the drawn-beat library lives
    # there. A bare `import diagram` was a ModuleNotFoundError on the runner, after every gate had passed.
    render_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "render")
    if render_dir not in sys.path:
        sys.path.insert(0, render_dir)
    import diagram
    n = max(2, int(round(dur * fps)))
    frames = os.path.join(os.path.dirname(out), "dr_" + os.path.basename(out).replace(".mp4", ""))
    os.makedirs(frames, exist_ok=True)
    for i in range(n):
        img = diagram.render(spec, i / float(fps), dur).convert("RGB")
        if wash and i < 2:
            # A section break is a warm wash over a drawing that is still visible, at two or three boundaries in
            # an episode. It is not a full frame of cream: the owner complained about "flashing white" on the
            # explainer series before any of this existed, and a cream frame at every cut is that complaint.
            from PIL import Image as _Im
            tint = _Im.new("RGB", img.size, (247, 232, 206))
            img = _Im.blend(img, tint, 0.22)
        img.save(os.path.join(frames, "f%04d.png" % i))
    tmp = out + ".tmp.mp4"
    vf = "format=yuv420p"
    if words:
        wins = word_windows(wav, words, dur) if (wav and os.path.exists(wav)) else []
        if not wins:                       # no voice to follow: fall back to the length-weighted split
            n = max(1, len(words.split()))
            wins = [(w, dur * i / n, dur * (i + 1) / n) for i, w in enumerate(words.split())]
        vf = vf + "," + caption_filters(wins, os.path.dirname(out),
                                        tag=os.path.basename(out).replace(".mp4", ""), accent=accent)
    sh(FFMPEG + ' -y -v error -framerate %d -i "%s/f%%04d.png" -vf "%s" -r %d '
       '-c:v libx264 -preset ultrafast -crf 18 "%s"' % (fps, frames, vf, FPS, tmp))
    if cap:
        # the caption rides the same overlay path a photographed shot uses
        sh(FFMPEG + ' -y -v error -i "%s" -loop 1 -i "%s" -filter_complex "[0:v][1:v]overlay=0:0,format=yuv420p[v]" '
           '-map "[v]" -t %.3f -r %d -c:v libx264 -preset ultrafast -crf 18 "%s"' % (tmp, cap, dur, FPS, out + ".cap.mp4"))
        os.replace(out + ".cap.mp4", out)
    else:
        os.replace(tmp, out)


def speech_segments(wav, dur):
    """Where the voice is actually speaking, from the audio itself.

    An even division of a line's duration drifts out of sync by the third word, and the owner's rule is that
    the words follow the voice. So the windows come from the voice: silencedetect gives the speech intervals,
    and the words are laid inside them.
    """
    try:
        import subprocess
        p = subprocess.run([FFMPEG, "-v", "error", "-i", wav, "-af",
                            "silencedetect=noise=-32dB:d=0.08", "-f", "null", "-"],
                           capture_output=True, text=True)
        starts, ends = [], []
        for line in (p.stderr or "").splitlines():
            if "silence_start:" in line:
                try:
                    starts.append(float(line.split("silence_start:")[1].split()[0]))
                except (IndexError, ValueError):
                    pass
            elif "silence_end:" in line:
                try:
                    ends.append(float(line.split("silence_end:")[1].split()[0]))
                except (IndexError, ValueError):
                    pass
    except Exception:
        return []
    # speech runs between a silence end (or 0) and the next silence start (or the end of the file)
    marks = sorted(set([0.0] + starts + ends + [dur]))
    speech = []
    speaking = True
    for i in range(len(marks) - 1):
        a, b = marks[i], marks[i + 1]
        if b - a < 0.05:
            continue
        mid = (a + b) / 2.0
        silent = any(abs(mid - st) < (b - a) for st in starts)
        if not silent:
            speech.append((a, b))
    return speech


def word_windows(wav, text, dur):
    """(word, start, end) for each word, inside the line's own voice."""
    words = [w for w in str(text or "").split() if w]
    if not words:
        return []
    segs = speech_segments(wav, dur) or [(0.0, dur)]
    # drop segments that carry no speech worth a word (a click, a breath)
    segs = [s for s in segs if s[1] - s[0] > 0.06] or [(0.0, dur)]
    # spread the words across the segments in order, weighted by length inside each segment
    per = [max(1, round(len(words) * (s[1] - s[0]) / max(1e-6, dur))) for s in segs]
    while sum(per) > len(words):
        per[per.index(max(per))] -= 1
    while sum(per) < len(words):
        per[per.index(min(per))] += 1
    out, i = [], 0
    for (a, b), n in zip(segs, per):
        if n <= 0:
            continue
        chunk = words[i:i + n]
        i += n
        wts = [len(w) + 1 for w in chunk]
        tot = float(sum(wts)) or 1.0
        t = a
        for w, wt in zip(chunk, wts):
            d = max(0.10, (b - a) * wt / tot)
            out.append((w, t, min(b, t + d)))
            t += d
    while len(out) < len(words):          # anything left over gets the tail
        out.append((words[len(out)], out[-1][2] if out else 0.0, dur))
    return out[:len(words)]


def caption_filters(windows, workdir, tag="", accent=""):
    """One word at a time, each in its own window, the accent word in the accent colour.

    windows is a list of (word, start, end) taken from the voice, so a pause in the voice is a pause in the
    words. The accent is set per word rather than baked into the card: it has to land when the word is
    spoken, not before, or the frame tells the viewer the answer before the sentence does.
    """
    if not windows:
        return ""
    accent = str(accent or "").strip().upper()
    out = []
    for i, (w, a, b) in enumerate(windows):
        path = os.path.join(workdir, "w%s_%02d.txt" % (tag, i))
        with open(path, "w", encoding="utf-8") as f:
            f.write(w.upper().replace("'", "\u2019"))
        colour = "0xFFB214" if accent and w.upper().strip(".,:;!?") == accent.strip(".,:;!?") else "white"
        # The word sits in the caption band at the foot of the drawing, not in the middle of it, and it
        # carries its own dark box so it reads as a caption laid over the picture rather than as text
        # that belongs to the sheet.
        out.append("drawtext=fontfile='%s':textfile='%s':fontsize=46:fontcolor=%s:"
                   "x=(w-text_w)/2:y=1594:"
                   "enable='between(t,%.3f,%.3f)'" % (font_path(), path, colour, a, b))
    return ",".join(out)

def render(episode, workdir):
    cards = cards_for_episode(episode)
    drawn = {d["card"]: d["spec"] for d in (episode.get("drawn_cards") or []) if d.get("card")}
    out_path = episode["out"]
    vdir = episode.get("audio_dir") or os.path.join(os.path.dirname(os.path.abspath(out_path)), ".voice")
    os.makedirs(vdir, exist_ok=True)
    silent = bool(episode.get("silent"))
    have = all(os.path.exists(os.path.join(vdir, "c%02d.wav" % i)) for i in range(len(cards)))
    real_voice = bool(episode.get("audio_dir"))
    if silent:
        # No narrator, so no voice to time the cuts and no voice gate to pass. Each card gets its own
        # reading time and the bed is the whole soundtrack.
        durs = [read_time(c) for c in cards]
        windows, t = [], 0.0
        for d in durs:
            windows.append((t, t + d))
            t += d
        total = t
        paths = []
        voice = music_track(total, workdir,
                            episode.get("music") or os.path.join(ROOT, "assets", "music.mp3"))
    elif have:
        paths = [os.path.join(vdir, "c%02d.wav" % i) for i in range(len(cards))]
        durs = [float(sh(FFPROBE + ' -v error -show_entries format=duration -of csv=p=0 "%s"' % p).strip())
                for p in paths]
    else:
        # Say what is missing before trying the stand-in voice: a bare gTTS traceback hid the real cause
        # for two builds, which was audio_dir pointing at a path that does not exist once it is joined to
        # the episode folder. tools/queue.py also shadows the stdlib queue module that gTTS imports, so the
        # stand-in cannot even be imported while tools/ is on the path.
        print("engine: no voice files in %s for %d card(s); trying the stand-in voice" % (vdir, len(cards)))
        try:
            paths, durs = synth_cards(cards, vdir)
        except Exception as exc:
            raise SystemExit("REFUSED: no voice. %d card(s) expected in %s and the stand-in voice is "
                             "unavailable (%s: %s)" % (len(cards), vdir, type(exc).__name__, exc))
    if not silent:
        voice, windows, total = join_audio(paths, durs, workdir)
    photos = [p["path"] for p in (episode.get("photos") or [])]
    if drawn:
        # one shot per card, in order, each as long as its own voice window
        # a window is (start, end), not a duration: the drawn shot needs the length of it
        shots = [{"card": c,
                  "dur": ((windows[i][1] - windows[i][0]) if i < len(windows) else 3.0),
                  "photo": None, "crop": (0.5, 0.5, 1.0), "motion": "in"} for i, c in enumerate(cards)]
    else:
        shots = plan_shots(cards, photos, windows)
        if silent:
            shots[-1]["card"] = shots[0]["card"]
    caps = {}
    for i, c in enumerate(cards):
        p = os.path.join(workdir, "cap%02d.png" % i)
        if not drawn:
            make_caption(c, p)
        else:
            # A drawn episode captions one word at a time, so the thing that has to fit the frame is the
            # longest word, not the whole line. Measuring the line here refused an eight-line script whose
            # every word fits comfortably, which is a leftover from the photographed format.
            for w in c.split():
                got = fit_caption(w.upper())
                if got is None:
                    raise SystemExit(
                        "caption word does not fit above %d px: %r. Shorten it; never draw past the edge."
                        % (CAP_MIN, w))
        caps[c] = p
    jobs = [(s, os.path.join(workdir, "s%02d.mp4" % i), workdir, caps[s["card"]])
            for i, s in enumerate(shots)]
    for idx, j in enumerate(jobs):
        if os.path.exists(j[1]) and os.path.getsize(j[1]) > 10000:
            continue
        spec = drawn.get(j[0]["card"])
        if spec is not None:
            drawn_shot(spec, j[1], j[0]["dur"], cap=None, words=j[0]["card"],
                       wav=paths[i] if i < len(paths) else None,
                       accent=(episode.get("accent_words") or {}).get(j[0]["card"], ""),
                       tag_wanted=(idx != 0), wash=(idx in (3, 7)))
            continue
        render_shot(*j)
    lst = os.path.join(workdir, "shots.txt")
    with open(lst, "w") as f:
        for i in range(len(shots)):
            f.write("file '%s'\n" % os.path.join(workdir, "s%02d.mp4" % i))
    base = os.path.join(workdir, "base.mp4")
    sh(FFMPEG + ' -y -v error -f concat -safe 0 -i "%s" -c copy "%s"' % (lst, base))
    sh(FFMPEG + ' -y -v error -i "%s" -i "%s" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 128k '
       '-shortest -movflags +faststart "%s"' % (base, voice, out_path))
    return {"cards": cards, "shots": shots, "windows": windows, "total": total, "out": out_path,
            "voice_source": "music" if silent else ("audio_dir" if real_voice else "test_voice")}


# ---------------------------------------------------------------- gates
def frames_of(video, workdir, fps=12, scale="180:320"):
    d = os.path.join(workdir, "frames")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    sh(FFMPEG + ' -y -v error -i "%s" -vf scale=%s -r %d "%s/%%04d.png"' % (video, scale, fps, d))
    return d, fps


def gate(video, workdir, voice_factor=1.0, payoffs=None, shots=None):
    """The build gate. One place, so the format and the check cannot argue at every build.

    Rewritten on 1 Jan 2027 after the reference study of fourteen top videos across three channels.
    The old gate was written for the drawn format and demanded a cut every 2.5 s, no static run
    longer than half a second, and a last frame that matched the first. The study measured the
    opposite: the top performers hold their payoff for sixteen and seventeen seconds with no cut,
    and fast cutting belongs to the setup only.

      first cut within 1.5 s, and at least three shots in the first five seconds
      a static run may last up to 17 s, but only inside a payoff window the timeline declares
      outside those windows the old half-second limit stands
      the loop number is reported and never blocks
      motion in the first second must reach 1.5, because a code typed slowly reads as motion
        to a viewer even when it does not score as motion
      duration, luma, black frames and the fact and licence gates are unchanged

    payoffs is a list of (start, end) seconds from the episode's timeline.
    shots is the list of shot start times the timeline declares. The editorial cut rule is read
    from it rather than inferred from pixels: every scene in this format is a light phone screen,
    so a hard cut between two of them moves the mean brightness by less than the pixel threshold
    and the picture cannot be trusted to count its own cuts. The pixel count is still reported.
    """
    from PIL import Image, ImageChops, ImageStat
    payoffs = [(float(a), float(b)) for a, b in (payoffs or [])]
    d, fps = frames_of(video, workdir)
    files = sorted(os.listdir(d))
    imgs = [Image.open(os.path.join(d, f)).convert("L") for f in files]
    luma = [ImageStat.Stat(im).mean[0] for im in imgs]
    diffs = [ImageStat.Stat(ImageChops.difference(imgs[i], imgs[i - 1])).mean[0] for i in range(1, len(imgs))]
    first_second = max(1, fps)
    black = sum(1 for v in luma[:first_second] if v < 15)
    cut_at = [(i + 1) / float(fps) for i, v in enumerate(diffs) if v > 25]
    cuts_detected = len(cut_at)
    if shots:
        bounds = sorted(float(x) for x in shots if float(x) > 0)
        first_cut = bounds[0] if bounds else None
        shots_first_5 = sum(1 for t in bounds if t <= 5.0) + 1
        cuts = len(bounds)
    else:
        first_cut = cut_at[0] if cut_at else None
        shots_first_5 = sum(1 for t in cut_at if t <= 5.0) + 1
        cuts = cuts_detected

    def in_payoff(t):
        return any(a <= t <= b for a, b in payoffs)

    run_out = best_out = 0
    run_in = best_in = 0
    for i, v in enumerate(diffs):
        t = (i + 1) / float(fps)
        if v < 1.5:
            if in_payoff(t):
                run_in += 1
                run_out = 0
            else:
                run_out += 1
                run_in = 0
        else:
            run_out = run_in = 0
        best_out = max(best_out, run_out)
        best_in = max(best_in, run_in)

    loop = 1.0 - ImageStat.Stat(ImageChops.difference(imgs[0], imgs[-1])).mean[0] / 255.0
    dur = len(imgs) / fps
    res = {
        "first_frame_luma": round(luma[0], 1),
        "black_frames_first_second": black,
        "motion_first_second": round(sum(diffs[:first_second]) / max(1, len(diffs[:first_second])), 2),
        "first_cut_s": round(first_cut, 2) if first_cut is not None else None,
        "shots_in_first_5s": shots_first_5,
        "cuts": cuts,
        "cuts_detected_by_pixels": cuts_detected,
        "seconds_per_cut": round(dur / max(1, cuts), 2),
        "static_run_outside_payoff_s": round(best_out / fps, 2),
        "static_run_inside_payoff_s": round(best_in / fps, 2),
        "payoff_windows": payoffs,
        "loop_similarity": round(loop, 3),
        "loop_is_advisory": True,
    }
    target = TARGET
    res["duration_s"] = round(dur, 1)
    res["est_seconds"] = round(dur * voice_factor, 1)
    res["voice_factor_applied"] = voice_factor
    res["pass"] = (
        res["first_frame_luma"] >= 40
        and black == 0
        and target[0] <= dur * voice_factor <= target[1]
        and res["motion_first_second"] >= 1.5
        and first_cut is not None and first_cut <= 1.5
        and shots_first_5 >= 3
        and res["static_run_outside_payoff_s"] <= 0.5
        and res["static_run_inside_payoff_s"] <= 17.0
    )
    return res


# ---------------------------------------------------------------- topic screen
def screen(episode):
    """The one thing the old pipeline never asked: why would a stranger want the answer?"""
    # An episode whose beats are drawn carries no photographs on purpose: the drawing is the picture and
    # the explainer shape does not ask for one. A photographed episode still has to carry them.
    need = ("why_watch", "script") if episode.get("drawn_cards") else ("why_watch", "script", "photos")
    missing = [k for k in need if not episode.get(k)]
    if missing:
        raise SystemExit("REFUSED: episode has no %s" % ", ".join(missing))
    if not episode.get("facts_checked"):
        raise SystemExit("REFUSED: no fact-check flag; accuracy gate is not this engine's to skip")


def main(argv):
    if len(argv) < 3:
        print(__doc__); return 2
    cmd = argv[1]
    if cmd == "build":
        ep = json.load(open(argv[2], encoding="utf-8"))
        base = os.path.dirname(os.path.abspath(argv[2]))
        for p in ep.get("photos", []):
            if not os.path.isabs(p["path"]):
                p["path"] = os.path.join(base, p["path"])
        if ep.get("audio_dir") and not os.path.isabs(ep["audio_dir"]):
            ep["audio_dir"] = os.path.join(base, ep["audio_dir"])
        if not os.path.isabs(ep["out"]):
            ep["out"] = os.path.join(base, ep["out"])
        screen(ep)
        work = ep.get("build_dir") or os.path.join(os.path.dirname(os.path.abspath(argv[2])), ".build")
        os.makedirs(work, exist_ok=True)
        info = render(ep, work)
        factor = ep.get("voice_factor", 1.0) if info["voice_source"] == "test_voice" else 1.0
        g = gate(ep["out"], work, factor, ep.get("payoffs"))
        info.pop("shots")
        print(json.dumps({"episode": argv[2], "render": info, "gate": g}, indent=1, ensure_ascii=False))
        return 0 if g["pass"] else 1
    if cmd == "gate":
        work = tempfile.mkdtemp(prefix="bg_")
        payoffs = []
        if len(argv) > 3:
            # gate <video> "5.0-21.0,23.2-39.2" - the windows the timeline declares as payoffs
            for part in argv[3].split(","):
                a, b = part.split("-")
                payoffs.append((float(a), float(b)))
        shots = [float(x) for x in argv[4].split(",")] if len(argv) > 4 else None
        print(json.dumps(gate(argv[2], work, 1.0, payoffs, shots), indent=1))
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
