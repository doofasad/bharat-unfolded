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
import json, math, os, subprocess, sys, tempfile, shutil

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
FONT_CANDIDATES = [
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


def font_path():
    """The first font this box has that can actually draw Hindi."""
    for f in FONT_CANDIDATES:
        if os.path.exists(f) and draws_devanagari(f):
            return f
    try:
        import subprocess
        out = subprocess.run(["fc-match", "-f", "%{file}", "sans:lang=hi"],
                             capture_output=True, text=True).stdout.strip()
        if out and os.path.exists(out) and draws_devanagari(out):
            return out
    except Exception:
        pass
    # Refusing the build is the point: a video with boxes on every caption must not be published.
    raise SystemExit("no Devanagari font on this box; the repo has assets/fonts/NotoSansDevanagari-Bold.ttf")
CAP_PX = 112             # caption size on a 1080 wide frame
CAP_Y = 0.63            # caption band centre, as a fraction of height


def sh(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("cmd failed: %s\n%s" % (cmd, p.stderr[-2000:]))
    return p.stdout


# ---------------------------------------------------------------- script -> cards
def cards_from_script(lines):
    """Split each line into caption cards of 2-4 words. A card is one thought on screen."""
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
            gTTS(c, lang="hi").save(raw)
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
def make_caption(text, path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    chosen = None
    for size in (CAP_PX, 100, 92, 84, 76):
        font = ImageFont.truetype(font_path(), size)
        words, lines, cur = text.split(), [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=font) <= W * 0.86:
                cur = trial
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        orphan = len(lines) > 1 and len(lines[-1].split()) == 1
        if len(lines) <= 2 and not orphan:
            chosen = (size, font, lines)
            break
    if chosen is None:
        size, font, lines = CAP_PX, ImageFont.truetype(font_path(), CAP_PX), [text]
        chosen = (size, font, lines)
    size, font, lines = chosen
    lh = int(size * 1.32)
    y0 = int(H * CAP_Y) - (len(lines) * lh) // 2
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=font)
        x = (W - tw) / 2
        y = y0 + i * lh
        for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (3, 3), (-3, 3), (3, -3), (-3, -3), (0, 8)):
            d.text((x + dx, y + dy), ln, font=font, fill=(0, 0, 0, 190))
        d.text((x, y), ln, font=font, fill=(255, 255, 255, 255))
    img.save(path)
    return len(lines)


# ---------------------------------------------------------------- shots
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
        z = "1+0.12*on/%d" % (frames - 1)
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif shot["motion"] == "out":
        z = "1.12-0.12*on/%d" % (frames - 1)
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif shot["motion"] == "left":
        z = "1.10"
        x, y = "(iw-iw/zoom)*(1-on/%d)" % (frames - 1), "ih/2-(ih/zoom/2)"
    else:
        z = "1.10"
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


def render(episode, workdir):
    cards = cards_from_script(episode["script"])
    out_path = episode["out"]
    vdir = episode.get("audio_dir") or os.path.join(os.path.dirname(os.path.abspath(out_path)), ".voice")
    os.makedirs(vdir, exist_ok=True)
    have = all(os.path.exists(os.path.join(vdir, "c%02d.wav" % i)) for i in range(len(cards)))
    real_voice = bool(episode.get("audio_dir"))
    if have:
        paths = [os.path.join(vdir, "c%02d.wav" % i) for i in range(len(cards))]
        durs = [float(sh(FFPROBE + ' -v error -show_entries format=duration -of csv=p=0 "%s"' % p).strip())
                for p in paths]
    else:
        paths, durs = synth_cards(cards, vdir)
    voice, windows, total = join_audio(paths, durs, workdir)
    photos = [p["path"] for p in episode["photos"]]
    shots = plan_shots(cards, photos, windows)
    caps = {}
    for i, c in enumerate(cards):
        p = os.path.join(workdir, "cap%02d.png" % i)
        make_caption(c, p)
        caps[c] = p
    jobs = [(s, os.path.join(workdir, "s%02d.mp4" % i), workdir, caps[s["card"]])
            for i, s in enumerate(shots)]
    for j in jobs:
        if os.path.exists(j[1]) and os.path.getsize(j[1]) > 10000:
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
            "voice_source": "audio_dir" if real_voice else "test_voice"}


# ---------------------------------------------------------------- gates
def frames_of(video, workdir, fps=12, scale="180:320"):
    d = os.path.join(workdir, "frames")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    sh(FFMPEG + ' -y -v error -i "%s" -vf scale=%s -r %d "%s/%%04d.png"' % (video, scale, fps, d))
    return d, fps


def gate(video, workdir, voice_factor=1.0):
    from PIL import Image, ImageChops, ImageStat
    d, fps = frames_of(video, workdir)
    files = sorted(os.listdir(d))
    imgs = [Image.open(os.path.join(d, f)).convert("L") for f in files]
    luma = [ImageStat.Stat(im).mean[0] for im in imgs]
    diffs = [ImageStat.Stat(ImageChops.difference(imgs[i], imgs[i - 1])).mean[0] for i in range(1, len(imgs))]
    first_second = max(1, fps)
    black = sum(1 for v in luma[:first_second] if v < 15)
    cuts = sum(1 for v in diffs if v > 25)
    run = best = 0
    for v in diffs:
        run = run + 1 if v < 1.5 else 0
        best = max(best, run)
    loop = 1.0 - ImageStat.Stat(ImageChops.difference(imgs[0], imgs[-1])).mean[0] / 255.0
    dur = len(imgs) / fps
    res = {
        "first_frame_luma": round(luma[0], 1),
        "black_frames_first_second": black,
        "motion_first_second": round(sum(diffs[:first_second]) / max(1, len(diffs[:first_second])), 2),
        "cuts": cuts,
        "seconds_per_cut": round(dur / max(1, cuts), 2),
        "longest_static_run_s": round(best / fps, 2),
        "loop_similarity": round(loop, 3),
    }
    target = TARGET
    res["duration_s"] = round(dur, 1)
    res["est_seconds"] = round(dur * voice_factor, 1)
    res["voice_factor_applied"] = voice_factor
    res["pass"] = (res["first_frame_luma"] >= 40 and black == 0
                   and target[0] <= dur * voice_factor <= target[1]
                   and res["motion_first_second"] >= 3
                   and res["seconds_per_cut"] <= MAX_CARD + 0.15
                   and res["longest_static_run_s"] <= 0.5
                   and res["loop_similarity"] >= 0.90)
    return res


# ---------------------------------------------------------------- topic screen
def screen(episode):
    """The one thing the old pipeline never asked: why would a stranger want the answer?"""
    missing = [k for k in ("why_watch", "script", "photos") if not episode.get(k)]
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
        g = gate(ep["out"], work, factor)
        info.pop("shots")
        print(json.dumps({"episode": argv[2], "render": info, "gate": g}, indent=1, ensure_ascii=False))
        return 0 if g["pass"] else 1
    if cmd == "gate":
        work = tempfile.mkdtemp(prefix="bg_")
        print(json.dumps(gate(argv[2], work), indent=1))
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
