"""Voice a generated variant, to measure it rather than trust its stated timings.

The comparison the owner will see must not put an assumed timeline in front of him. A generated
variant states its own beat timings; this records the same lines with the channel's own voice
(Sarvam bulbul:v3, speaker shubh, 0.92x, exactly as tools/voice.py does) and writes the measured
seconds back into the variant file.

It writes only into the variant file and a temporary folder: no episode, no queue row, no video.

Run: python3 tools/voice_variant.py content/variants/<slug>.json [--variant 1]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

MODEL, SPEAKER, PACE = "bulbul:v3", "shubh", 0.92
UA = "BharatUnfolded/1.0 (+https://github.com/doofasad/bharat-unfolded)"


def tts(text, dest):
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise SystemExit("SARVAM_API_KEY not set")
    body = json.dumps({"text": text, "target_language_code": "hi-IN", "speaker": SPEAKER,
                       "model": MODEL, "pace": PACE, "speech_sample_rate": 22050,
                       "enable_preprocessing": True}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=body, method="POST",
                                 headers={"api-subscription-key": key, "Content-Type": "application/json",
                                          "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        payload = json.load(r)
    import base64
    audio = base64.b64decode(payload["audios"][0])
    open(dest, "wb").write(audio)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variants")
    ap.add_argument("--variant", type=int, default=0)
    a = ap.parse_args()
    obj = json.load(open(a.variants, encoding="utf-8"))
    v = obj["variants"][0] if not a.variant else next(x for x in obj["variants"] if x["id"] == a.variant)
    tmp = tempfile.mkdtemp(prefix="vv_")
    total, t = 0.0, 0.0
    for i, b in enumerate(v["beats"]):
        raw = os.path.join(tmp, "b%d.wav" % i)
        tts(b["narration"], raw)
        seg = os.path.join(tmp, "s%d.wav" % i)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-filter:a", "atempo=%s" % PACE, seg], check=True)
        d = dur(seg)
        b["measured_start"] = round(t, 2)
        b["measured_end"] = round(t + d, 2)
        b["measured_seconds"] = round(d, 2)
        t += d
    v["measured_total_seconds"] = round(t, 2)
    v["measured_with"] = {"model": MODEL, "speaker": SPEAKER, "pace": PACE}
    json.dump(obj, open(a.variants, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("voiced variant %s: %.1fs measured (stated %.1fs)"
          % (v["id"], v["measured_total_seconds"], v["beats"][-1].get("t_end", 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
