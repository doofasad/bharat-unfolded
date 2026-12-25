"""Stage 2: voice the narration, and give the end card the outro that was already paid for.

In:  episodes/NN/script.json (the end card line may be in it)
Out: episodes/NN/audio/segN.wav and durs.json

What is voiced: the narration lines only. The end card line is never sent to Sarvam. It becomes the
last segment instead, copied from content/assets/outro_closer.wav, the closer voice episode 04 paid
for, so the video ends with one end card carrying real audio and no credits are spent on it.

durs.json has one entry per segment, narration first, then the end card, which is exactly the length
of scenes.json (narration scenes plus the renderer's end card scene).

Guard: never regenerates an existing narration segment unless --force is passed explicitly.
Needs SARVAM_API_KEY in the environment (repo secret, added by the owner)."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draft_episode import is_end_card, narration_indices, CLOSER   # one definition of the end card
import channel_locale as CL
from voice_plan import segment_plan

d = sys.argv[1]
force = "--force" in sys.argv
key = os.environ.get("SARVAM_API_KEY")
if not key:
    print("FAIL: SARVAM_API_KEY not set"); sys.exit(1)
lines = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
out = os.path.join(d, "audio"); os.makedirs(out, exist_ok=True)
# The channel voice, from one place: Hindi bulbul:v3 shubh at 0.92, English bulbul:v4-flash
# shubh_enhi_ads at 1.0. This was hard-coded to the Hindi voice, so the first English episode was
# voiced with the Hindi speaker and the hi-IN language code on English lines.
SETTINGS = dict(CL.VOICE)
SETTINGS["pace_method"] = "ffmpeg atempo"
OUTRO = os.path.join("content", "assets", "outro_closer.wav")
USAGE = os.path.join("content", "usage.jsonl")


def log_use(chars, provider="sarvam"):
    """One line per TTS request, so the credit report can project runway and the log says which voice
    made which episode. A Kokoro line is recorded at its characters but costs no credits."""
    try:
        os.makedirs("content", exist_ok=True)
        with open(USAGE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": "tts", "provider": provider,
                                "model": CL.VOICE["model"] if provider == "sarvam" else KOKORO_VOICE,
                                "chars": chars,
                                "at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).replace(microsecond=0).isoformat()},
                               ensure_ascii=False) + "\n")
    except Exception as e:
        print("usage log skipped:", e)


def tts(text, dest):
    """Voice one line. Sarvam while the credits last, Kokoro when they do not. The first line decides
    the voice for the episode, so an episode is never half one voice and half the other."""
    if is_end_card(text):
        raise SystemExit("REFUSED: the end card must never be voiced: %r" % text[:60])
    if VOICE_USED["provider"] == "kokoro":
        kokoro_tts(text, dest)
        return
    if VOICE_USED["provider"] is None:
        left = sarvam_left()
        if left is not None and left < MIN_EPISODE_CHARS / 1000.0 * SARVAM_PER_1K:
            VOICE_USED.update(provider="kokoro",
                              why="Sarvam balance Rs %.2f is under one episode's cost" % left)
            print("voice: %s, this episode is voiced by Kokoro" % VOICE_USED["why"])
            kokoro_tts(text, dest)
            return
    try:
        _sarvam_tts(text, dest)
        VOICE_USED["provider"] = VOICE_USED["provider"] or "sarvam"
    except Exception as exc:                      # noqa: BLE001 - a refusal is the handover, not a park
        VOICE_USED.update(provider="kokoro",
                          why="Sarvam refused (%s)" % type(exc).__name__)
        print("voice: %s, this episode is voiced by Kokoro" % VOICE_USED["why"])
        kokoro_tts(text, dest)


def _sarvam_tts(text, dest):
    body = json.dumps({"text": text, "target_language_code": CL.VOICE["language"],
                       "speaker": CL.VOICE["speaker"], "model": CL.VOICE["model"],
                       "output_audio_codec": "wav"}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=body,
                                 headers={"api-subscription-key": key, "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    log_use(len(text))
    import base64
    open(dest, "wb").write(base64.b64decode(r["audios"][0]))


# Kokoro, the fallback voice (owner, 22 Dec 2026: "keep Sarvam while the credits last, then fall fully
# to Kokoro, not alternating"). It is an open-weight 82M model under Apache-2.0, so it costs nothing
# per character; it runs on the runner. The contract is the same: a wav at dest, one segment per line,
# the pace step and the guards unchanged, so nothing downstream can tell which voice made the file.
# Kokoro's voice has to speak the language of the script. The first forced-Kokoro build on 22 Dec
# 2026 fed Devanagari lines to an English voice (af_heart), and the result ran 102 s for 547
# characters: the G2P was reading Hindi text as English, which is why the file missed the length band
# so badly. The language is now taken from the script itself, not from a default.
_CFG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "production_config.json")
try:
    _PCFG = json.load(open(_CFG_PATH, encoding="utf-8"))
except (OSError, ValueError):
    _PCFG = {}
KOKORO_VOICE_EN = os.environ.get("KOKORO_VOICE") or _PCFG.get("kokoro_voice", "af_heart")   # American English
KOKORO_VOICE_HI = os.environ.get("KOKORO_VOICE_HI", "hf_alpha")  # Hindi
KOKORO_LANG = os.environ.get("KOKORO_LANG", "")                 # '' = decide from the script
KOKORO_VOICE = KOKORO_VOICE_EN


def kokoro_for(text):
    """The (voice, lang_code) Kokoro needs for this script."""
    if KOKORO_LANG:
        return KOKORO_VOICE_EN, KOKORO_LANG
    devanagari = sum(1 for ch in text if "\u0900" <= ch <= "\u097f")
    if devanagari > len(text) * 0.2:
        return KOKORO_VOICE_HI, "h"
    return KOKORO_VOICE_EN, "a"

# Sarvam's published pay-as-you-go rate for the model this pipeline calls, read from their pricing
# page on 22 Dec 2026: Bulbul V4 Flash, Rs 2.00 per 1,000 characters. The repo's old figure was Rs 3
# for bulbul:v3, so every runway estimate before today was about a third too pessimistic.
SARVAM_PER_1K = 2.00
MIN_EPISODE_CHARS = 600          # the floor of the script band: below one episode's cost, hand over

VOICE_USED = {"provider": None, "why": None}
# A forced voice, so the fallback can be proved end to end without waiting for the credits to run
# out (owner's deadline, 22 Dec 2026: the day Sarvam runs dry the post has to keep going on Kokoro,
# so a fallback that has never carried an episode is the same as no fallback). BU_VOICE=kokoro or
# BU_VOICE=sarvam; anything else leaves the automatic choice alone.
_FORCED = (os.environ.get("BU_VOICE") or _PCFG.get("voice_provider") or "").strip().lower()
if _FORCED in ("kokoro", "sarvam"):
    VOICE_USED.update(provider=_FORCED, why="configured (%s)" % _FORCED)


def _kokoro_pipeline():
    """Import Kokoro with our own directory off sys.path.

    torch imports the standard library's `queue`, and tools/queue.py shadows it the moment the tools
    directory is on the path, which is exactly how the pipeline runs it. On 22 Dec 2026 that surfaced
    as "module 'torch.jit' has no attribute 'script'" during the model build, which reads like a
    version problem and is not one: torch was fine, it was importing the wrong queue. Nothing in
    tools/ imports `queue` as a module name, so stepping aside for the length of the import is safe.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    saved = list(sys.path)
    sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here]
    bad = sys.modules.get("queue")
    if bad is not None and not hasattr(bad, "Queue"):
        del sys.modules["queue"]
    try:
        from kokoro import KPipeline
    finally:
        sys.path[:] = saved
    return KPipeline


def kokoro_tts(text, dest):
    """Synthesise one line locally. Raises if Kokoro is not installed, so the caller can say so."""
    import numpy as np
    import soundfile as sf
    KPipeline = _kokoro_pipeline()
    voice, lang = kokoro_for(text)
    pipe = KPipeline(lang_code=lang)
    chunks = [np.asarray(audio, dtype="float32")
              for _g, _p, audio in pipe(text, voice=voice)]
    if not chunks:
        raise RuntimeError("kokoro returned no audio")
    sf.write(dest, np.concatenate(chunks), 24000)
    log_use(len(text), provider="kokoro")


def sarvam_left():
    """Rupees left in the Sarvam balance, from the anchor minus everything the usage log billed."""
    try:
        anchor = json.load(open(os.path.join("content", "credit_anchor.json"), encoding="utf-8"))
        start = float(anchor.get("balance") or 0.0)
        spent = 0.0
        for line in open(os.path.join("content", "usage.jsonl"), encoding="utf-8"):
            row = json.loads(line)
            if row.get("provider") == "sarvam":
                spent += float(row.get("chars") or 0) / 1000.0 * SARVAM_PER_1K
        return start - spent
    except (OSError, ValueError):
        return None


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]))


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


narr = [lines[i] for i in narration_indices(lines)]
skipped = len(lines) - len(narr)
print("script lines: %d, narration: %d, end card lines kept for the screen: %d" % (len(lines), len(narr), skipped))

mp = os.path.join(d, "voice_manifest.json")
man = json.load(open(mp)) if os.path.exists(mp) else {"settings": SETTINGS, "segments": []}
man["settings"] = SETTINGS
segs = man.get("segments", [])
stale, no_record = segment_plan(narr, segs, out)
if stale and not force:
    print("FAIL: text changed for segments", stale, "- script approval and --force needed to regenerate")
    sys.exit(1)
for i in no_record:
    print("regenerate seg%d: the audio is there and no manifest entry says which text made it" % i)


durs, entries = [], []
for i, line in enumerate(narr):
    raw = os.path.join(out, "raw%d.wav" % i); seg = os.path.join(out, "seg%d.wav" % i)
    if os.path.exists(seg) and i not in stale and i not in no_record and not force:
        print("keep", seg)
    else:
        if not os.path.exists(raw) or force or i in stale or i in no_record:
            print("tts line", i, len(line), "chars"); tts(line, raw)
        # The pace is the channel voice's own: 0.92 for Hindi, 1.0 for the English voice the owner
        # approved. It was hard-coded to 0.92, which slowed the first English episode by 8 percent.
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-filter:a", "atempo=%s" % CL.VOICE["tempo"], seg], check=True)
    dd = dur(seg); durs.append(dd)
    entries.append({"text": line, "duration": round(dd, 3), "kind": "narration", "sha256": sha(seg)})

# --- pace -------------------------------------------------------------------------------------
# Kokoro at speed 1.0 is much slower than the Sarvam voice this channel was built around: the same
# narration ran 102.1 s against a 30 to 55 s band on 22 Dec 2026, and the tempo step that follows
# synthesis uses the channel's own pace of 1.0, so nothing corrected it. The correction is computed
# from the narration total rather than fixed, so it holds whatever voice is behind it, and it is
# recorded so a file can always be traced back to the pace that made it.
def assert_band(durs, narration_only=True):
    """The episode's length is known the moment the voice is done, so it is checked here.

    Before this, the only length check was in the quality gate, after the voice, the render, the
    overlays and the assembly had all been paid for. A script that voices to 62 seconds is a script
    that cannot post, and finding that out three stages later is the expensive way (audit finding 12,
    22 Dec 2026).
    """
    lo, hi = CL.SHAPE["seconds"]
    total = sum(durs)
    if not lo <= total <= hi:
        raise SystemExit("FAIL: the narration runs %.1fs; the channel's band is %d to %d s. The script "
                         "is the thing to fix, not the band." % (total, lo, hi))
    print("band: narration %.1fs, inside %d to %d s" % (total, lo, hi))


def pace_correct(entries, durs, out):
    """Bring the narration into the channel's band. Returns the factor applied, or 1.0."""
    lo, hi = CL.SHAPE["seconds"]
    target = (lo + hi) / 2.0
    total = sum(durs)
    if total <= 0 or abs(total - target) / target <= 0.06:
        return 1.0
    f = min(1.6, max(0.75, total / target))
    print("pace: narration runs %.1fs against a %.1fs target, atempo %.3f on every segment"
          % (total, target, f))
    for i, e in enumerate(entries):
        seg = os.path.join(out, "seg%d.wav" % i)
        tmp = seg + ".pace.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", seg,
                        "-filter:a", "atempo=%.4f" % f, tmp], check=True)
        os.replace(tmp, seg)
        e["duration"] = round(dur(seg), 3)
        e["sha256"] = sha(seg)
        durs[i] = e["duration"]
    SETTINGS["pace_correction"] = round(f, 4)
    print("pace: narration now %.1fs" % sum(durs))
    return f


if VOICE_USED["provider"] == "kokoro" and durs:
    pace_correct(entries, durs, out)

# the end card: the cached outro, never the API. It is a Hindi clip, so an English episode does not
# get one at all: the channel ends on the story and the frame loops. A stale end-card segment from an
# earlier run is removed from the folder and from the manifest so nothing can pick it up later.
if CL.EN:
    stale_card = os.path.join(out, "seg%d.wav" % len(narr))
    if os.path.exists(stale_card):
        os.remove(stale_card)
        print("end card: removed the stale Hindi outro segment")
    # The record of what was voiced is written before the band check, not after it. A run that fails
    # the band still leaves its audio in the folder; without the manifest the next run cannot tell
    # which text made that audio, and on 25 Dec 2026 it kept 29.9 s of audio from a 492-character
    # script against a 549-character one. The band is still the gate: it exits non-zero below.
    man["segments"] = entries
    man["voice"] = dict(VOICE_USED, speaker=(KOKORO_VOICE if VOICE_USED["provider"] == "kokoro"
                                             else CL.VOICE["speaker"]))
    json.dump(man, open(mp, "w"), ensure_ascii=False, indent=1)
    json.dump(durs, open(os.path.join(d, "durs.json"), "w"))
    assert_band(durs)
    print("voice: %s%s" % (VOICE_USED["provider"] or "sarvam",
                           " (%s)" % VOICE_USED["why"] if VOICE_USED["why"] else ""))
    print("segments %d (narration only, no end card), voiced chars this run %d"
          % (len(durs), sum(len(x) for x in narr) if force else 0))
    print("durs", [round(x, 2) for x in durs])
    sys.exit(0)

card = os.path.join(out, "seg%d.wav" % len(narr))
if not os.path.exists(OUTRO):
    raise SystemExit("FAIL: the cached outro is missing at %s; refusing to build a video with a "
                     "silent or missing end card" % OUTRO)
if not os.path.exists(card) or sha(card) != sha(OUTRO):
    shutil.copyfile(OUTRO, card)
    print("end card: copied the cached outro, Sarvam not called")
else:
    print("end card: cached outro already in place")
dd = dur(card); durs.append(dd)
entries.append({"text": CLOSER, "duration": round(dd, 3), "kind": "end_card", "audio": OUTRO,
                "sha256": sha(card)})

assert_band(durs[:-1] if entries and entries[-1].get("kind") == "end_card" else durs)
man["segments"] = entries
man["voice"] = dict(VOICE_USED, speaker=(KOKORO_VOICE if VOICE_USED["provider"] == "kokoro"
                                         else CL.VOICE["speaker"]))
# settings carried the Sarvam model name even when Kokoro voiced the episode, which would mislead
# anyone reading the manifest alone. It now names the voice that actually made the file.
man["settings"] = dict(man["settings"], voice=man["voice"]["provider"] or "sarvam",
                       model=(KOKORO_VOICE if VOICE_USED["provider"] == "kokoro"
                              else CL.VOICE["model"]))
json.dump(man, open(mp, "w"), ensure_ascii=False, indent=1)
json.dump(durs, open(os.path.join(d, "durs.json"), "w"))
print("voice: %s" % (VOICE_USED["provider"] or "sarvam"))
print("segments %d (narration %d + end card 1), voiced chars this run %d"
      % (len(durs), len(narr), sum(len(x) for x in narr) if force else 0))
print("durs", [round(x, 2) for x in durs])
