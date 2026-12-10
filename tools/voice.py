"""Stage 2: Sarvam TTS, one request per script line, pace applied as 0.92x atempo.
In:  episodes/NN/script.json (approved by the owner before this runs)
Out: episodes/NN/audio/segN.wav (0.92x) and durs.json (seconds per line)
Guard: never regenerates an existing segN.wav unless FORCE=1 is passed explicitly.
Needs SARVAM_API_KEY in the environment (repo secret, added by the owner)."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from draft_episode import CLOSER
except Exception:
    CLOSER = ""
d = sys.argv[1]; force = len(sys.argv) > 2 and sys.argv[2] == "--force"
key = os.environ.get("SARVAM_API_KEY")
if not key: print("FAIL: SARVAM_API_KEY not set"); sys.exit(1)
lines = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
out = os.path.join(d, "audio"); os.makedirs(out, exist_ok=True)
# The end card is silent text on screen. It must never be sent to Sarvam: no credits are spent on it,
# and the voice must not read a follow/subscribe line out loud. The strip is a pattern, not an exact
# string, so a reworded sign-off is still caught.
OUTRO = os.path.join("content", "assets", "outro_closer.wav")
SIGN_OFF = ("कल मिलते हैं", "मिलते हैं अगली", "अगली कहानी", "फ़ॉलो करें", "फॉलो करें", "फ़ॉलो",
            "फॉलो", "सब्सक्राइब", "subscribe", "follow us", "follow")
CHANNEL = ("funda mentality",)


def flat(text):
    """Lower case, punctuation and spaces removed, so a reworded line still matches."""
    return re.sub(r"[\s,।.!?\"'’“”()\[\]-]", "", str(text)).lower()


def is_end_card(line, index=None, total=None):
    n = flat(line)
    if CLOSER and n == flat(CLOSER):
        return True
    if any(flat(c) in n for c in CHANNEL) and any(flat(m) in n for m in SIGN_OFF):
        return True
    if index is not None and total and index >= total - 2 and any(flat(m) in n for m in SIGN_OFF):
        return True
    return False


SETTINGS = {"model": "bulbul:v3", "speaker": "shubh", "language": "hi-IN", "pace": 0.92, "pace_method": "ffmpeg atempo"}
USAGE = os.path.join("content", "usage.jsonl")
def log_use(chars):
    """One line per billed TTS request, so the credit report can project runway."""
    try:
        os.makedirs("content", exist_ok=True)
        with open(USAGE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": "tts", "provider": "sarvam", "model": "bulbul:v3",
                                "chars": chars,
                                "at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).replace(microsecond=0).isoformat()},
                               ensure_ascii=False) + "\n")
    except Exception as e:
        print("usage log skipped:", e)

def tts(text, dest):
    if is_end_card(text):
        raise SystemExit("REFUSED: the end card line must never be voiced: %r" % text[:60])
    body = json.dumps({"text": text, "target_language_code": "hi-IN", "speaker": "shubh",
        "model": "bulbul:v3", "output_audio_codec": "wav"}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=body,
        headers={"api-subscription-key": key, "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    log_use(len(text))
    import base64
    open(dest, "wb").write(base64.b64decode(r["audios"][0]))
def dur(p):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p]))
mp = os.path.join(d, "voice_manifest.json")
man = json.load(open(mp)) if os.path.exists(mp) else {"settings": SETTINGS, "segments": []}
man["settings"] = SETTINGS
stale = [i for i, seg in enumerate(man.get("segments", [])) if i < len(lines) and seg.get("text") != lines[i]]
if stale and not force:
    print("FAIL: text changed for segments", stale, "- script approval and force=YES needed to regenerate"); sys.exit(1)
durs = []; segs = man.get("segments", [])
while len(segs) < len(lines): segs.append({})
for i, line in enumerate(lines):
    raw = os.path.join(out, f"raw{i}.wav"); seg = os.path.join(out, f"seg{i}.wav")
    if is_end_card(line, i, len(lines)):
        # the outro is the segment Atal Setu (04) already paid for: same words, same voice, same pace.
        # Reuse the file, never the API. One segment per script line keeps the render aligned.
        if not os.path.exists(seg) or force:
            if not os.path.exists(OUTRO):
                raise SystemExit("FAIL: the cached outro is missing at %s; refusing to build a video "
                                 "with a silent end card" % OUTRO)
            shutil.copyfile(OUTRO, seg)
        dd = dur(seg); durs.append(dd)
        segs[i] = {"text": line, "duration": round(dd, 3), "end_card": True, "audio": OUTRO,
                   "sha256": hashlib.sha256(open(seg, "rb").read()).hexdigest()}
        print("end card: cached outro %.2fs, Sarvam not called" % dd)
        continue
    if os.path.exists(seg) and i not in stale and not force:
        print("keep", seg); durs.append(dur(seg)); continue
    if not os.path.exists(raw) or force or i in stale:
        print("tts line", i, len(line), "chars"); tts(line, raw)
    subprocess.run(["ffmpeg","-y","-v","error","-i",raw,"-filter:a","atempo=0.92",seg], check=True)
    dd = dur(seg); durs.append(dd)
    segs[i] = {"text": line, "duration": round(dd, 3), "sha256": hashlib.sha256(open(seg, "rb").read()).hexdigest()}
man["segments"] = segs
json.dump(man, open(mp, "w"), ensure_ascii=False, indent=1)
json.dump(durs, open(os.path.join(d, "durs.json"), "w"))
print("durs", [round(x,2) for x in durs])
