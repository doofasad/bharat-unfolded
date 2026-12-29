"""Word times for the caption layer, from the audio we already have.

The owner's spec is captions "one word at a time, exactly as spoken". The voice call cannot give
that: Sarvam's text-to-speech answers with a base64 wav and no timings at all. So the times are
recovered from the audio itself, with faster-whisper (MIT licence, CPU, no key, no account) run in
word-timestamp mode over the narration segments the episode already has.

Two routes, and the fallback is not optional:
  align  real word times from the audio
  spread the words of a line spread evenly across that line's own segment

A line falls back to spread when the aligner is not installed, when it errors, or when the number
of words it hears does not match the number the script says - a count mismatch means the words
cannot be paired one to one, and a wrong pair is worse than an even one. The file always says which
route made each line, so nothing downstream has to guess, and a missing aligner can never cost a
post.

Out: episodes/NN/word_times.json
  {"source": "align"|"spread"|"mixed", "model": "...", "segments": [{"source": ..., "words": [
     {"w": "word", "start": 0.00, "end": 0.28}, ...]}, ...]}

  python3 tools/render/align.py episodes/NN [--model base.en] [--force]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAIL = 0.30
DEFAULT_MODEL = os.environ.get("BU_ALIGN_MODEL") or "base.en"


def script_lines(d):
    for name in ("script.json", "episode.json"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            raw = json.load(open(p, encoding="utf-8"))
            return [x.get("text", "") if isinstance(x, dict) else str(x) for x in raw]
    return []


def spread(words, dur):
    words = [w for w in words if w]
    if not words:
        return []
    span = max(0.4, float(dur) - TAIL)
    step = max(0.18, span / len(words))
    return [{"w": w, "start": round(i * step, 3), "end": round(min(float(dur), (i + 1) * step), 3)}
            for i, w in enumerate(words)]


def wav_dur(path):
    import wave
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def heard(model, path):
    """What the aligner hears in one segment: (words, language)."""
    segments, info = model.transcribe(path, word_timestamps=True, vad_filter=False,
                                      condition_on_previous_text=False)
    words = []
    for s in segments:
        for w in (s.words or []):
            t = (w.word or "").strip()
            if t:
                words.append({"w": t, "start": round(float(w.start), 3), "end": round(float(w.end), 3)})
    return words, getattr(info, "language", "")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    d = argv[0]
    force = "--force" in argv
    model_name = argv[argv.index("--model") + 1] if "--model" in argv else DEFAULT_MODEL
    out_path = os.path.join(d, "word_times.json")
    if os.path.exists(out_path) and not force:
        print("word times: %s already exists, use --force to redo" % out_path)
        return 0
    lines = script_lines(d)
    if not lines:
        print("word times: no script in %s" % d)
        return 2
    model = None
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
    except Exception as e:                       # no aligner, no wheel, no model, no network
        print("word times: no aligner (%s: %s); every line falls back to even spread"
              % (type(e).__name__, str(e)[:120]))
    segs, aligned = [], 0
    for i, line in enumerate(lines):
        path = os.path.join(d, "audio", "seg%d.wav" % i)
        words = line.split()
        if not os.path.exists(path):
            segs.append({"source": "spread", "words": spread(words, 0.0)})
            continue
        dur = wav_dur(path)
        if model is not None:
            try:
                got, _lang = heard(model, path)
                if len(got) == len(words):
                    segs.append({"source": "align", "words": got})
                    aligned += 1
                    continue
                print("  seg%d: aligner heard %d word(s), the script has %d; spread instead"
                      % (i, len(got), len(words)))
            except Exception as e:
                # The type alone hid the cause: every segment of every render since the aligner was
                # added said "TypeError" and nothing else, and a TypeError has a message.
                print("  seg%d: aligner failed (%s: %s); spread instead"
                      % (i, type(e).__name__, str(e)[:200]))
        segs.append({"source": "spread", "words": spread(words, dur)})
    source = "align" if aligned == len(segs) else ("spread" if not aligned else "mixed")
    json.dump({"source": source, "model": model_name if model is not None else "", "segments": segs},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("word times: %s (%d of %d lines aligned) -> %s" % (source, aligned, len(segs), out_path))
    return 0


def selftest():
    """The fallback is the part that must never fail: it runs when the aligner cannot."""
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    ts = spread("one two three four".split(), 2.0)
    check("spread gives every word a slot", len(ts) == 4)
    check("spread never runs past the line", ts[-1]["end"] <= 2.0)
    check("spread does not overlap", all(ts[i]["end"] <= ts[i + 1]["start"] + 1e-9
                                        for i in range(len(ts) - 1)))
    check("a very short line still gives each word a floor", spread("a b".split(), 0.2)[0]["end"] >= 0.18)
    check("an empty line spreads to nothing", spread([], 3.0) == [])
    print("ALIGN SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main(sys.argv[1:]))
