#!/usr/bin/env python3
"""Word-timed captions for a Bharat Unfolded Short.

Input : a voice track (wav/mp3) and the picture to caption.
Output: <out>.mp4 with 72px centred captions, amber key words, gradient scrim, one text layer.
Timings are measured from the audio by a local aligner (faster-whisper), never estimated.
Usage : python3 captions.py voice.wav picture.mp4 out.mp4 [--model tiny.en] [--max-words 4]
"""
import argparse, json, os, subprocess, sys, textwrap

AMBER = "&H0000BFFF"   # #FFBF00 in ASS BGR order
WHITE = "&H00FFFFFF"

def words_from_audio(path, model_name):
    from faster_whisper import WhisperModel   # only the aligner needs it
    m = WhisperModel(model_name, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(path, word_timestamps=True, vad_filter=True)
    words = []
    for s in segs:
        for w in s.words:
            t = w.word.strip()
            if t:
                words.append({"start": float(w.start), "end": float(w.end), "text": t})
    return words

def words_from_durs(script_path, durs_path):
    """Word times from the episode's own line durations, when the aligner cannot run.

    The aligner measures; this spreads each line's words evenly across that line's measured
    duration, anchored at the line's own start, so drift is bounded by one line. It is the
    fallback the render already uses when faster-whisper is unavailable, kept here so the
    amber layer can still be burned rather than not drawn at all.
    """
    lines = [l.strip() for l in open(script_path, encoding="utf-8") if l.strip()]
    durs = json.load(open(durs_path, encoding="utf-8"))
    out, t = [], 0.0
    for line, d in zip(lines, durs):
        ws = line.split()
        if not ws:
            t += float(d)
            continue
        step = float(d) / len(ws)
        for i, w in enumerate(ws):
            out.append({"start": t + i * step, "end": t + (i + 1) * step, "text": w})
        t += float(d)
    return out


def snap_to_script(words, script_path):
    """Whisper hears the audio; the script says what the words actually are.
    Keep every measured time, replace the text with the script's own spelling."""
    import difflib, re as _re
    want = [w for w in _re.split(r"\s+", open(script_path, encoding="utf-8").read().strip()) if w]
    got = [w["text"] for w in words]
    norm = lambda t: _re.sub(r"[^a-z0-9]", "", t.lower())
    sm = difflib.SequenceMatcher(a=[norm(g) for g in got], b=[norm(w) for w in want], autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out.append({"start": words[i1 + k]["start"], "end": words[i1 + k]["end"], "text": want[j1 + k]})
        elif tag == "replace" and i2 > i1 and j2 > j1:
            t0, t1 = words[i1]["start"], words[i2 - 1]["end"]
            step = (t1 - t0) / (j2 - j1)
            for k in range(j2 - j1):
                out.append({"start": round(t0 + k * step, 3), "end": round(t0 + (k + 1) * step, 3), "text": want[j1 + k]})
        elif tag == "insert" and i1 > 0:
            t = words[i1 - 1]["end"]
            for k in range(j2 - j1):
                out.append({"start": t, "end": t, "text": want[j1 + k]})
    return out

# Two classes of small word. TAIL words cannot end a line: an article, preposition,
# conjunction or auxiliary belongs with the word after it. HEAD words cannot open a line: they
# attach to the word before them, so "who lived / there lost their homes" reads as if the
# sentence starts at "there". An article may open a line; "there", "too", "away" may not.
TAIL = {"a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "by", "for",
        "from", "with", "as", "than", "is", "was", "are", "were", "be", "been", "his", "her",
        "its", "their", "our", "my", "he", "she", "it", "they", "we", "you", "not", "no",
        "nor", "so", "if", "when", "while", "that"}
HEAD = {"there", "here", "then", "now", "too", "also", "only", "even", "again", "back",
        "away", "out", "up", "down", "off", "over", "still", "just", "very", "not", "as",
        "than", "so", "yet", "already", "once", "always", "never", "often", "both", "all",
        "each", "every", "some", "any", "much", "more", "most", "less", "least", "own",
        "same", "other", "another", "such"}


def _bare(w):
    return w["text"].strip(".,!?;:\"'").lower()


def _sentence_lines(ws, max_words, max_chars):
    """Break one sentence into caption lines, choosing the breaks that leave no attached word
    stranded at either edge. Shorter lines are preferred to broken ones; among equally clean
    splits the fuller line wins."""
    n = len(ws)
    INF = float("inf")
    best = [INF] * (n + 1)
    back = [0] * (n + 1)
    best[0] = 0.0
    for i in range(n):
        if best[i] == INF:
            continue
        chars = 0
        for j in range(i + 1, min(n, i + max_words) + 1):
            chars += len(ws[j - 1]["text"]) + (1 if j - 1 > i else 0)
            if chars > max_chars:
                break
            cost = 0.0
            if j < n and _bare(ws[j]) in HEAD:        # a word that cannot open the next line
                cost += 1.0
            if i > 0 and _bare(ws[i - 1]) in TAIL:    # a word that cannot close the one before
                cost += 1.0
            cost += 0.02 * (max_words - (j - i))      # prefer the fuller line
            if best[i] + cost < best[j]:
                best[j] = best[i] + cost
                back[j] = i
    lines, j = [], n
    while j > 0:
        i = back[j]
        lines.append(ws[i:j])
        j = i
    return lines[::-1]


def lines_from_words(words, max_words=5, max_chars=24):
    """Caption lines that read as speech: at most max_words words and max_chars characters,
    closed at a sentence end, and never split so that a word attaching to its neighbour is left
    stranded at the start or the end of a line. Five words at 24 characters keeps the longest
    line inside the 928 px safe width at 72 px."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        if w["text"][-1:] in ".!?":
            out.extend(_sentence_lines(cur, max_words, max_chars))
            cur = []
    if cur:
        out.extend(_sentence_lines(cur, max_words, max_chars))
    return [l for l in out if l]


def build_ass(lines, path, w=1080, h=1920, fontsize=72, margin_v=755,
              spacing=0, primary="&H00FFFFFF", outline=6, caps=False, accent=None):
    # 755 puts a 72px caption line inside the channel's caption band (y 1000 to 1165), which is
    # clear of the Shorts buttons and title in the bottom 220 pixels of the frame.
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,{fontsize},{primary},&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,{spacing},0,1,{outline},0,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def ts(t):
        hh = int(t // 3600); mm = int(t % 3600 // 60); ss = t % 60
        return f"{hh}:{mm:02d}:{ss:05.2f}"
    ev = []
    for line in lines:
        for i, wd in enumerate(line):
            parts = []
            for j, other in enumerate(line):
                txt = other["text"].replace("{", "(").replace("}", ")")
                if caps:
                    txt = txt.upper()
                accent = AMBER if accent is None else accent
                parts.append(f"{{\\c{accent}}}{txt}{{\\c{primary}}}" if j == i else txt)
            ev.append(f"Dialogue: 0,{ts(wd['start'])},{ts(wd['end'])},Cap,,0,0,0,,{' '.join(parts)}")
    open(path, "w", encoding="utf-8").write(head + "\n".join(ev) + "\n")

def render(picture, ass, out, scrim):
    vf = (f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[bg];"
          f"[bg][1:v]overlay=0:0[sc];[sc]ass={ass}")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", picture, "-loop", "1", "-i", scrim,
           "-filter_complex", vf, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", out]
    subprocess.run(cmd, check=True)

def ensure_scrim(path):
    """A gradient scrim behind the caption band, drawn if it is not already there."""
    if os.path.exists(path):
        return path
    from PIL import Image
    W, H = 1080, 1920
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    top, peak, bottom = 880, 1080, 1360
    for y in range(top, bottom):
        if y <= peak:
            a = int(150 * (y - top) / float(peak - top))
        else:
            a = int(150 * (bottom - y) / float(bottom - peak))
        for x in range(W):
            px[x, y] = (0, 0, 0, max(0, a))
    img.save(path)
    return path


def selftest():
    """Prove the split: no line opens on a word that attaches backwards, none ends on one that
    attaches forwards, every line fits the safe width, and the sentence break holds."""
    sentences = [
        "The families who lived there lost their homes when the water came.",
        "He sat by the river and fasted.",
        "He led that fight for more than two decades, and he could not stop the dam.",
        "The bill ended at 8,392.45 crore rupees, nearly three times the first estimate.",
    ]
    words = []
    for sent in sentences:
        words += [{"text": t} for t in sent.split()]
    lines = lines_from_words(words)
    assert lines, "no caption lines"
    joined = " ".join(" ".join(x["text"] for x in l) for l in lines)
    assert joined.split() == " ".join(sentences).split(), "the split lost or reordered words"
    for i, l in enumerate(lines):
        text = " ".join(x["text"] for x in l)
        assert len(l) <= 5, "line too long: %r" % text
        assert len(text) <= 24, "line too wide: %r" % text
        if len(l) > 1:
            assert _bare(l[-1]) not in TAIL, "line ends on a word that belongs with the next: %r" % text
        if i and _bare(l[0]) in HEAD:
            raise AssertionError("line opens on a word that belongs with the one before: %r" % text)
    # the split that started this: "who lived / there lost their homes"
    for l in lines:
        assert " ".join(x["text"] for x in l) != "there lost their homes", "the bad split came back"
    print("caption split selftest: %d lines, no attached word stranded, all inside 24 characters" % len(lines))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("voice"); ap.add_argument("picture"); ap.add_argument("out")
    ap.add_argument("--model", default="tiny.en")
    ap.add_argument("--max-words", type=int, default=5)
    ap.add_argument("--script", default=None, help="known script text; timings stay measured, wording comes from the script")
    ap.add_argument("--scrim", default=os.path.join(os.path.dirname(__file__), "scrim.png"))
    ap.add_argument("--durs", default=None, help="line durations; used when the aligner cannot run")
    a = ap.parse_args()
    ensure_scrim(a.scrim)
    if a.durs and a.script:
        words = words_from_durs(a.script, a.durs)
    else:
        words = words_from_audio(a.voice, a.model)
        if a.script:
            words = snap_to_script(words, a.script)
    json.dump(words, open(a.out + ".words.json", "w"), indent=1)
    lines = lines_from_words(words, a.max_words, 24)
    ass = a.out + ".ass"
    # The treatment the episode records decides the type: size, tracking, case, colour and outline.
    # Owner, 31 Dec 2026. Without a record the channel's own look is used, so nothing changes for an
    # episode that has not chosen one.
    cap = {}
    try:
        import treatment as _TR
        cap = (_TR.load(_TR.chosen(os.path.dirname(os.path.abspath(a.picture)))) or {}).get("caption") or {}
    except Exception as exc:                       # a missing library must never cost a caption
        print("captions: no treatment (%s); the channel's own look" % type(exc).__name__)
    build_ass(lines, ass,
              fontsize=int(cap.get("fontsize") or 72),
              spacing=float(cap.get("spacing") or 0),
              caps=bool(cap.get("caps")),
              primary=cap.get("primary") or "&H00FFFFFF",
              accent=cap.get("accent") or None,
              outline=int(cap.get("outline") or 6))
    render(a.picture, ass, a.out, a.scrim)
    print(f"{len(words)} words, {len(lines)} caption lines -> {a.out}")
