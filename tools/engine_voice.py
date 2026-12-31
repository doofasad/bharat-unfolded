#!/usr/bin/env python3
"""Voice the engine's cards with the channel's own Sarvam settings, one file per card.

The engine renders with gTTS as a stand-in so it can be built without a key. That voice never
publishes: the channel voice is Sarvam bulbul:v3, speaker shubh, Hindi, paced to 0.92 with ffmpeg
atempo, exactly as tools/voice.py does it for the pipeline's own episodes. This writes
c00.wav ... c07.wav into <episode>/voice and logs each request to content/usage.jsonl so the credit
report keeps counting.

Usage: python3 tools/engine_voice.py episodes/NN-slug/episode.json [--force]
Env:   SARVAM_API_KEY
Exit:  0 voiced, 1 the voice could not be made
"""
import base64
import datetime
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
USAGE = os.path.join("content", "usage.jsonl")
import channel_locale as CL

# The channel voice, from one place: Hindi is bulbul:v3 shubh at 0.92; English is bulbul:v4-flash
# on the same key (owner's decision, 20 Dec 2026). The tempo below is the ffmpeg atempo applied after.
SETTINGS = dict(CL.VOICE)
API = "https://api.sarvam.ai/text-to-speech"


def log_use(chars):
    try:
        os.makedirs("content", exist_ok=True)
        with open(USAGE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": "tts", "provider": "sarvam", "model": "bulbul:v3",
                                "chars": chars,
                                "at": datetime.datetime.now(IST).replace(microsecond=0).isoformat()},
                               ensure_ascii=False) + "\n")
    except OSError as e:
        print("usage log skipped: %s" % e)


def tts(key, text, dest):
    body = json.dumps({"text": text, "target_language_code": SETTINGS["language"],
                       "speaker": SETTINGS["speaker"], "model": SETTINGS["model"],
                       "output_audio_codec": "wav"}).encode()
    req = urllib.request.Request(API, data=body,
                                 headers={"api-subscription-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        payload = json.load(r)
    audios = payload.get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam returned no audio: %s" % str(payload)[:200])
    with open(dest, "wb") as f:
        f.write(base64.b64decode(audios[0]))
    log_use(len(text))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    force = "--force" in sys.argv
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        print("FAIL: SARVAM_API_KEY is not set; the channel voice cannot be made", file=sys.stderr)
        return 1
    episode = json.load(open(path, encoding="utf-8"))
    script = episode.get("script") or []
    # The engine splits any line longer than six words into three-word cards before it voices them, so
    # the wav files have to be made from the same split or the build looks for audio that was never
    # made. Card 4 of this episode is seven words and became two cards on the first attempt.
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine"))
    import bharat_engine
    cards = bharat_engine.cards_for_episode(episode)
    if not cards:
        print("FAIL: the episode has no cards to voice", file=sys.stderr)
        return 1
    out = os.path.join(os.path.dirname(os.path.abspath(path)), "voice")
    os.makedirs(out, exist_ok=True)
    for i, card in enumerate(cards):
        raw = os.path.join(out, "raw%02d.wav" % i)
        dest = os.path.join(out, "c%02d.wav" % i)
        if os.path.exists(dest) and not force:
            print("keep c%02d.wav" % i)
            continue
        try:
            tts(key, card, raw)
        except urllib.error.HTTPError as e:
            print("FAIL: Sarvam refused card %d (HTTP %s): %s" % (i, e.code, e.read()[:200]), file=sys.stderr)
            return 1
        except Exception as e:
            print("FAIL: card %d could not be voiced (%s)" % (i, e), file=sys.stderr)
            return 1
        # pace 0.92, the channel's setting, applied the same way the pipeline applies it
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-filter:a", "atempo=0.92", dest], check=True)
        os.remove(raw)
        print("voiced card %d (%d chars) -> %s" % (i, len(card), dest))
    print("voice ready in %s: %d card(s) from %d script line(s)" % (out, len(cards), len(script)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
