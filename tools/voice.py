"""Stage 2: Sarvam TTS, one request per script line, pace applied as 0.92x atempo.
In:  episodes/NN/script.json (approved by the owner before this runs)
Out: episodes/NN/audio/segN.wav (0.92x) and durs.json (seconds per line)
Guard: never regenerates an existing segN.wav unless FORCE=1 is passed explicitly.
Needs SARVAM_API_KEY in the environment (repo secret, added by the owner)."""
import json, os, subprocess, sys, urllib.request
d = sys.argv[1]; force = len(sys.argv) > 2 and sys.argv[2] == "--force"
key = os.environ.get("SARVAM_API_KEY")
if not key: print("FAIL: SARVAM_API_KEY not set"); sys.exit(1)
lines = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
out = os.path.join(d, "audio"); os.makedirs(out, exist_ok=True)
def tts(text, dest):
    body = json.dumps({"text": text, "target_language_code": "hi-IN", "speaker": "shubh",
        "model": "bulbul:v3", "output_audio_codec": "wav"}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=body,
        headers={"api-subscription-key": key, "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    import base64
    open(dest, "wb").write(base64.b64decode(r["audios"][0]))
def dur(p):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p]))
durs = []
for i, line in enumerate(lines):
    raw = os.path.join(out, f"raw{i}.wav"); seg = os.path.join(out, f"seg{i}.wav")
    if os.path.exists(seg) and not force:
        print("keep", seg); durs.append(dur(seg)); continue
    if not os.path.exists(raw) or force:
        print("tts line", i, len(line), "chars"); tts(line, raw)
    subprocess.run(["ffmpeg","-y","-v","error","-i",raw,"-filter:a","atempo=0.92",seg], check=True)
    durs.append(dur(seg))
json.dump(durs, open(os.path.join(d, "durs.json"), "w"))
print("durs", [round(x,2) for x in durs])
