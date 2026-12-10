"""Stage 4d: final quality gate on episodes/NN/final.mp4.
Checks: the size the episode's scale asks for (2160x3840 at scale 2, else 1080x1920); audio/video durations match; total == sum(durs), which already ends with the end card;
the end card segment is the cached outro, byte for byte; no missing photos/audio; no black frames (scene midpoints);
subtitle and credit boxes inside safe margins (renderer constants)."""
import hashlib, json, os, subprocess, sys
# spec.py lives with the renderer; the gate reads the same size the renderer used
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
import spec as SP
d = sys.argv[1]
B = os.path.join(d, "build")
f = os.path.join(d, "final.mp4")
bad = []
def probe(v):
    r = subprocess.check_output(["ffprobe","-v","error","-select_streams",v,"-show_entries","stream=width,height,duration","-of","json",f])
    return json.loads(r)["streams"][0]
D = json.load(open(os.path.join(d, "durs.json")))
SC = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
v = probe("v:0"); a = probe("a:0")
_W,_H=SP.size(meta); _K=SP.scale_of(meta)
if (v["width"], v["height"]) != (_W, _H): bad.append(f"size {v['width']}x{v['height']}, expected {_W}x{_H}")
vd, ad = float(v["duration"]), float(a["duration"])
if abs(vd - ad) > 0.15: bad.append(f"a/v duration mismatch {vd:.2f} vs {ad:.2f}")
want = sum(D)                       # durs.json ends with the end card's own length
if abs(vd - want) > 0.35: bad.append(f"total {vd:.2f} != sum(durs) {want:.2f}")
if SC and SC[-1].get("end_card"):
    card = os.path.join(d, "audio", f"seg{len(D) - 1}.wav")
    outro = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "assets", "outro_closer.wav")
    if os.path.exists(card) and os.path.exists(outro):
        h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
        if h(card) != h(outro): bad.append("end card audio is not the cached outro")
for sc in SC:
    if sc.get("photo") and not os.path.exists(os.path.join(d, "photos", sc["photo"])): bad.append(f"missing photo {sc['photo']}")
for i in range(len(D)):
    if not os.path.exists(os.path.join(d, "audio", f"seg{i}.wav")): bad.append(f"missing audio seg{i}")
starts = [0.0]
for x in D: starts.append(starts[-1] + x)
mids = [starts[i] + D[i] / 2 for i in range(len(D)) if not SC[i].get("end_card")]
for t in mids:
    subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{t:.2f}","-i",f,"-vframes","1","/tmp/qg.png"], check=True)
    from PIL import Image
    import numpy as np
    if np.asarray(Image.open("/tmp/qg.png").convert("L")).mean() < 8: bad.append(f"black frame at {t:.1f}s")
# safe margins: renderer constants - subtitle box y=1262 h=72 (max width W-60), credit box y 1830-1885
if SP.px(1262,_K) + SP.px(72,_K) > _H - SP.px(40,_K) or SP.px(1885,_K) > _H - SP.px(20,_K): bad.append("subtitle/credit box outside safe margins")
for b in bad: print("FAIL:", b)
print("QUALITY GATE:", "OK" if not bad else "BLOCKED", f"({vd:.1f}s, {len(D)} segments, last one the end card)")
sys.exit(1 if bad else 0)
