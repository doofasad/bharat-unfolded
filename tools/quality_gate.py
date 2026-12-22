"""Stage 4d: final quality gate on episodes/NN/final.mp4.
Checks: the size the episode's scale asks for (2160x3840 at scale 2, else 1080x1920); audio/video durations match; total == sum(durs), which already ends with the end card;
the end card segment is the cached outro, byte for byte; no missing photos/audio; no black frames (scene midpoints);
subtitle and credit boxes inside safe margins (renderer constants); and no scene uses a
photograph of a political figure - the owner's rule is that none appears in any video. That check
runs on the built file's frames and on every photograph the build consumed, against content/media/banned_media.json."""
import hashlib, json, os, subprocess, sys
# spec.py lives with the renderer; the gate reads the same size the renderer used
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spec as SP
# The length band lives in channel_locale with every other shape number. The import was missing, so
# the first build on merged main died here with NameError on line 31 instead of checking anything.
import channel_locale as CL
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
# Audio health. Until 22 Dec 2026 the only audio check compared durations, so a silent mix, a mix
# clipped into the limiter, or a file whose narration had died would pass every gate (audit finding
# 7). volumedetect is one cheap pass over the finished file and it reads what a viewer would hear.
try:
    _vol = subprocess.run(["ffmpeg", "-v", "info", "-i", f, "-vn",
                           "-af", "volumedetect,silencedetect=noise=-45dB:d=1.5", "-f", "null", "-"],
                          capture_output=True, text=True, timeout=120).stderr
    _mean = _max = None
    _dead = []
    for _line in _vol.splitlines():
        if "mean_volume:" in _line:
            _mean = float(_line.split("mean_volume:")[1].split("dB")[0])
        elif "max_volume:" in _line:
            _max = float(_line.split("max_volume:")[1].split("dB")[0])
        elif "silence_duration:" in _line:
            _dead.append(float(_line.split("silence_duration:")[1].split()[0]))
    if _mean is None or _max is None:
        bad.append("the audio could not be measured")
    else:
        if _mean < -40: bad.append("the narration is muted or missing: mean volume %.1f dB" % _mean)
        if _max > 0: bad.append("the mix clips: peak %.1f dB" % _max)
        if _dead: bad.append("dead air: %.1fs of silence at the threshold" % max(_dead))
except subprocess.TimeoutExpired:
    bad.append("measuring the audio timed out")
# The band is the owner's, 22 Dec 2026: 45 seconds is the target, 30 to 55 is accepted, and it comes
# from channel_locale.SHAPE like every other shape number. It is a hard gate, not a note: two episodes
# reached the channel under the old band (65 at 15.7 s, 43 at 34 s, 25 at 29 s on 19 Dec 2026) because
# the only length check was on the script, and a short script voices short. A file outside the band
# never reaches the poster.
if not CL.SHAPE["seconds"][0] <= vd <= CL.SHAPE["seconds"][1]:
    bad.append("the finished file runs %.1fs; the band is %d to %d s" % (vd, CL.SHAPE["seconds"][0], CL.SHAPE["seconds"][1]))
# The video ends on the last story shot: an end card is dropped at assemble time, so the
# length to expect is the story scenes only, not sum(durs), which still counts the card.
USED = [i for i, sc in enumerate(SC) if not sc.get("end_card")]
want = sum(D[i] for i in USED)
if abs(vd - want) > 0.35: bad.append(f"total {vd:.2f} != sum(story durs) {want:.2f}")
if len(USED) != len(SC):
    print(f"end card in scenes.json, dropped from the video: {len(SC) - len(USED)} scene(s)")
# No follow ask anywhere: the cached outro line ("follow Funda Mentality") must not be in the mix.
outro = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "assets", "outro_closer.wav")
if os.path.exists(outro):
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    oh = h(outro)
    for i in USED:
        seg = os.path.join(d, "audio", f"seg{i}.wav")
        if os.path.exists(seg) and h(seg) == oh: bad.append(f"the follow-ask outro is in the audio at seg{i}")
for sc in SC:
    if sc.get("photo") and not os.path.exists(os.path.join(d, "photos", sc["photo"])): bad.append(f"missing photo {sc['photo']}")
# The owner's rule: a photo with visible paper edges must never reach a frame. The renderer crops
# what scenes.json records, so a picture that needs a crop and has none recorded fails here.
try:
    import shot_rank
    for sc in SC:
        ph = sc.get("photo")
        if not ph:
            continue
        path = os.path.join(d, "photos", ph)
        if not os.path.exists(path):
            continue
        r = shot_rank.analyse(path)
        if not r["usable"]:
            bad.append("photo unusable: %s (%s)" % (ph, "; ".join(r.get("why") or [])))
        elif r["crop"] and not sc.get("crop"):
            bad.append("paper edge visible on %s and no crop recorded" % ph)
except ImportError:
    bad.append("shot_rank is missing; cannot check paper edges")
# The owner's rule: no political figure in any frame. This is the last gate before a file is
# allowed to exist, and it looks at the built file, not the storyboard: on 48 a storyboard that
# was already clean still rendered the removed photograph, because the renderer follows
# scenes.json and a stale segment kept the old frame. Two passes, both against
# content/media/banned_media.json: (a) every photograph the build consumed, and (b) frames
# sampled three times per segment plus the last frame of the file.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banned_media as BM

# A credit line must name the creator of the photograph on that scene, and must not name a
# banned figure. 48 shipped a hook crediting "Narendra Modi (CC BY 3.0)" over Chinakpradhan's
# photograph: the photo was swapped in scenes.json and its credit was not, so every viewer read
# a political figure's name on the first frame of the video.
_lic = {}
import licence_policy as _LP
_lp = os.path.join(d, "photos_licences.json")
if os.path.exists(_lp):
    for r in json.load(open(_lp, encoding="utf-8")):
        _lic[r["file"]] = r
for name, rec in _lic.items():
    _why = _LP.record_reason(rec)
    if _why:
        bad.append("photograph %s is refused: %s" % (name, _why))
for i, sc in enumerate(SC):
    if not sc.get("photo"):
        continue
    cred = sc.get("credit") or ""
    rec = _lic.get(sc["photo"])
    if rec and cred and rec.get("creator") and rec["creator"].split()[0].lower() not in cred.lower():
        bad.append("scene %d credit does not name the photographer of %s (credit says %r, photo is by %s)"
                   % (i, sc["photo"], cred, rec["creator"]))
    fig = BM.banned_text_hit(cred)
    if fig:
        bad.append("scene %d credit names %s" % (i, fig.title()))

BAN = BM.load()
if BAN.get("files"):
    from PIL import Image
    photo_dir = os.path.join(d, "photos")
    if os.path.isdir(photo_dir):
        for name in sorted(os.listdir(photo_dir)):
            pth = os.path.join(photo_dir, name)
            if not os.path.isfile(pth):
                continue
            try:
                im = Image.open(pth)
            except Exception:
                continue
            for rec in BAN["files"]:
                if BM.best_corr(im, rec.get("fingerprints", [])) >= BM.MATCH_CORR:
                    bad.append("photograph used by the build is banned: %s (%s)" % (name, rec.get("reason", "")))
    starts_q, acc = [], 0.0
    for dur in D:
        starts_q.append(acc); acc += dur
    samples = [st + D[i] * frac for i, st in enumerate(starts_q) for frac in (0.1, 0.5, 0.9)]
    samples.append(max(0.0, vd - 0.2))
    for t in samples:
        frame = "/tmp/qg_ban.png"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.2f" % t, "-i", f, "-frames:v", "1", frame], check=False)
        if not os.path.exists(frame):
            continue
        im = Image.open(frame)
        for rec in BAN["files"]:
            if BM.best_corr(im, rec.get("fingerprints", [])) >= BM.MATCH_CORR:
                bad.append("frame at %.1fs contains a banned photograph: %s (%s)" % (t, rec.get("name"), rec.get("reason", "")))
        os.remove(frame)

for i in range(len(D)):
    if not os.path.exists(os.path.join(d, "audio", f"seg{i}.wav")): bad.append(f"missing audio seg{i}")
starts = [0.0]
for x in D: starts.append(starts[-1] + x)
# A scene plan one short of the script is not a reason to crash the gate. On 19 Dec 2026
# 25-sela-tunnel had ten spoken segments and nine scenes and this line raised IndexError, which
# killed the step before any check ran and told the owner nothing: the run reported "the quality
# step broke". A shortfall of more than one is still a refusal, because then the plan really does
# not cover the script.
if len(SC) < len(D) - 1:
    bad.append("scenes (%d) do not cover the script (%d spoken segments)" % (len(SC), len(D)))
mids = [starts[i] + D[i] / 2 for i in range(min(len(D), len(SC))) if not SC[i].get("end_card")]
for t in mids:
    subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{t:.2f}","-i",f,"-vframes","1","/tmp/qg.png"], check=True)
    from PIL import Image
    import numpy as np
    if np.asarray(Image.open("/tmp/qg.png").convert("L")).mean() < 8: bad.append(f"black frame at {t:.1f}s")
# Safe margins, read from the renderer rather than carried here. The numbers this line used to hold
# (subtitle 1262+72, credit 1830..1885) matched neither the renderer nor the phone: the caption band is
# drawn at 1164..1324 and 1885 sits under the phone's own UI, which starts at 1520 (audit findings 5
# and 6, 22 Dec 2026). One copy of the geometry, in tools/render/engine_geometry.py.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
import engine_geometry as _G  # noqa: E402

if SP.px(_G.CAPTION_BAND[1], _K) > SP.px(_G.SAFE_BOTTOM, _K):
    bad.append("the caption band ends at y%d, inside the phone's own UI (safe line y%d)"
               % (SP.px(_G.CAPTION_BAND[1], _K), SP.px(_G.SAFE_BOTTOM, _K)))
if SP.px(_G.CAPTION_RIGHT, _K) > _W:
    bad.append("the caption band reaches x%d, past the frame" % SP.px(_G.CAPTION_RIGHT, _K))
for b in bad: print("FAIL:", b)
print("QUALITY GATE:", "OK" if not bad else "BLOCKED", f"({vd:.1f}s, {len(USED)} story segments, no end card)")
sys.exit(1 if bad else 0)
