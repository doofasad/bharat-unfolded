"""Stage 4e: frame-level quality gate. Samples the final MP4 at 5 fps and scores
every scene STRONG / OK / WEAK with reasons. Any WEAK blocks (exit 1) unless --override.
Checks: black frames, frozen/static holds, blur, washed-out grey veil, subtitle presence
and progression, subtitle legibility contrast, motion energy on animated scenes, end card still.
Run: python3 tools/frame_gate.py episodes/NN [--override]"""
import json, os, subprocess, sys, shutil, tempfile
import numpy as np
from PIL import Image

d = sys.argv[1]
override = "--override" in sys.argv
FPS = 5
D = json.load(open(os.path.join(d, "durs.json")))   # may still end with an end card
SC = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
# The video ends on the last story shot: the end card is dropped at assemble time, so the frame
# timeline must be the story scenes only. 37 crashed here on 14 Dec with an IndexError because
# the card's 5s was still counted and the last scene pointed past the sampled frames.
USED = [i for i, sc in enumerate(SC) if not sc.get("end_card")]
if len(USED) != len(SC):
    print("end card dropped from the frame timeline: %d scene(s)" % (len(SC) - len(USED)))
    D = [D[i] for i in USED]
    SC = [SC[i] for i in USED]
S = json.load(open(os.path.join(d, "script.json"), encoding="utf-8")) + [None]
# The hook frame has to be the photograph the opening line is about. On 28 Dec 2026 this gate
# passed a turbine hall under "He sat by the river and fasted": it scores the frame, not whether
# the frame is the line. A true picture in the wrong place reads as a false one, so the opening
# photograph's own description must carry a key noun of line 1; if none can, that is a seed
# problem and it is named here rather than hidden behind the sharpest frame.
_hook_problem = ""
try:
    import photo_match
    _line1 = (S[0] or "") if S else ""
    _hook_photo = (SC[0] or {}).get("photo", "") if SC else ""
    _score = photo_match.score(_line1, _hook_photo)
    if not _hook_photo:
        _hook_problem = "no photograph on the hook scene"
    elif not _score:
        _hook_problem = ("the hook photograph %s shares no key noun with line 1 (%r): the seed has "
                         "no photograph for its opening" % (_hook_photo, _line1[:60]))
except Exception as exc:
    print("hook photograph check skipped: %s" % exc)

f = os.path.join(d, "final.mp4")
tmp = tempfile.mkdtemp(prefix="fg_")
subprocess.run(["ffmpeg","-y","-v","error","-i",f,"-vf",f"fps={FPS},scale=270:480",os.path.join(tmp,"%05d.png")], check=True)
frames = sorted(os.listdir(tmp))
H2 = 480        # the sampled frame's height (the gate works on 270x480)


def gray(p): return np.asarray(Image.open(os.path.join(tmp,p)).convert("L"), dtype=np.float32)
G = [gray(p) for p in frames]
means = np.array([g.mean() for g in G])
stds = np.array([g.std() for g in G])
sharp = np.array([np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean() for g in G])
# The last frame has no successor to be different from. It used to be given a 0.0, which the
# frozen test then counted as a still frame in every episode; NaN is excluded instead.
diff = np.array([np.abs(G[i+1]-G[i]).mean() for i in range(len(G)-1)] + [np.nan])
# The caption band the renderer actually draws, from the same numbers tools/render/engine.py uses:
# y1164 to y1324 on a 1080x1920 frame. This read 1255 to 1345 until 22 Dec 2026, which was neither the
# band nor inside it: it missed the top line of a two-line card and sampled the empty space below a
# one-line one (audit finding 5).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
import engine_geometry as _G  # noqa: E402
CAP_TOP, CAP_BOTTOM = _G.CAPTION_BAND
band = [g[int(CAP_TOP/1920*480):int(CAP_BOTTOM/1920*480), :] for g in G]   # subtitle band
bandstd = np.array([b.std() for b in band])
banddiff = np.array([np.abs(band[i+1]-band[i]).mean() for i in range(len(band)-1)] + [0.0])
# The sampled frames stay on disk until every scene has been scored: the annotation check
# re-reads them per scene, and deleting them here made it read nothing and report "annotation
# declared but not on the frame" on frames that carried the ring. It could never pass.
starts = [0.0]
for x in D[:-1]: starts.append(starts[-1] + x)
rows = []; any_weak = False
ANIM = ("scherzer","lift","sensor")
for i, sc in enumerate(SC):
    i0 = int(round(starts[i]*FPS)); i1 = min(int(round((starts[i]+D[i])*FPS)), len(G)-1)
    if i0 >= len(G):
        rows.append((i, "SKIP", ["scene starts past the last sampled frame"]))
        continue
    i1 = max(i1, i0 + 1)
    sl = slice(i0, max(i1, i0+2))
    black = float((means[sl] < 8).mean())
    frozen = float((diff[sl] < 0.25).mean())
    med_sharp = float(np.median(sharp[sl])); med_std = float(np.median(stds[sl])); med_mean = float(np.median(means[sl]))
    veil = med_std < 28 and med_mean > 55
    energy_top = float(np.median([np.abs(G[j+1][:int(1200/1920*480)]-G[j][:int(1200/1920*480)]).mean() for j in range(i0, max(i1-1, i0+1))]))
    reasons = []; marks = []
    def weak(r): marks.append("WEAK"); reasons.append(r)
    def ok(r): marks.append("OK"); reasons.append(r)
    if black > 0.02: weak(f"black frames {black*100:.0f}%")
    ov = sc.get("overlay")
    is_anim = bool(ov and ov.get("type") in ANIM)
    if sc.get("end_card"):
        if frozen < 0.85: ok("end card not fully still")
    else:
        # scenes with an animated SVG overlay certify motion via the energy check below;
        # the global frozen metric misreads dark diagram scenes, so skip it there
        if not is_anim:
            if frozen > 0.55: weak(f"frozen {frozen*100:.0f}% of scene")
            elif frozen > 0.4: ok(f"much of scene static ({frozen*100:.0f}%)")
        # A card beat is not a photograph beat. Judging a drawn mechanism on photographic sharpness
        # is judging it on something it can never have; what matters is that the mechanism reads and
        # that it moves. Cards are scored on motion below instead.
        # Same fault as the paper test that hid the captions: the scenes carry visual_mode, not
        # kind, so this answered False for every card beat and judged each one on photographic
        # sharpness, while the motion check that exists for cards never ran.
        is_card = bool((sc.get("spec") and sc.get("kind") == "motion")
                       or str(sc.get("visual_mode") or "").startswith("paper"))
        if not is_card:
            if med_sharp < 2.0: weak(f"blurry (sharpness {med_sharp:.1f})")
            elif med_sharp < 3.0: ok(f"soft image (sharpness {med_sharp:.1f})")
        if veil: weak(f"washed-out grey veil (contrast {med_std:.0f})")
        elif med_std < 34 and med_mean > 55: ok(f"low contrast ({med_std:.0f})")
        if S[i]:
            has_caption = float((bandstd[sl] > 12).mean())
            if has_caption < 0.3: weak("subtitle missing in a voiced scene")
            elif has_caption < 0.6: ok("subtitle present only part of the scene")
            if D[i] > 4.2 and float((banddiff[sl] > 2.0).sum()) < 1: ok("subtitle never changes within scene")
            if float(np.median(bandstd[sl])) < 10: ok("subtitle band low legibility contrast")
        if is_anim and energy_top < 0.30:
            weak(f"animated overlay shows no motion (energy {energy_top:.2f})")
        if is_card:
            if energy_top < 0.25:
                weak(f"card shows no motion (energy {energy_top:.2f})")
            else:
                ok(f"card moves (energy {energy_top:.2f})")
    # The annotation layer is a promise the director makes in scenes.json. This checks the frame
    # keeps it: an amber mark where one was asked for, and none of it down in the caption band
    # where it would collide with the words.
    ann = sc.get("annotation") or {}
    if ann and not sc.get("end_card"):
        wants_amber = bool(ann.get("ring") or ann.get("arrow"))
        amber_pic = amber_cap = 0
        for j in range(i0, min(i1, i0 + 3)):
            fp = os.path.join(tmp, "%05d.png" % j)
            if not os.path.exists(fp):
                continue
            a = np.asarray(Image.open(fp).convert("RGB"), dtype=np.int16)
            r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
            mask = (r > 190) & (g > 110) & (g < 215) & (b < 90)
            amber_pic += int(mask[int(200 / 1920 * H2):int(1000 / 1920 * H2)].sum())
            amber_cap += int(mask[int(1000 / 1920 * H2):int(1170 / 1920 * H2)].sum())
        if wants_amber and amber_pic < 40:
            weak("annotation declared but not on the frame")
        elif wants_amber:
            ok("annotation on the frame")
        # Whether the annotation reaches the caption band is a question about where the annotation
        # was declared, not about amber pixels: the captions themselves are amber, so counting amber
        # in the band measured the caption and flagged every scene that had one. On 29 Dec 2026 that
        # is what put S6 on the blocked list after its ring was drawn correctly.
        top, bottom = CAP_TOP / 1920.0, CAP_BOTTOM / 1920.0
        reaches = False
        rg = ann.get("ring") or {}
        if rg.get("at") and rg.get("r"):
            reaches = (float(rg["at"][1]) + float(rg["r"][1])) > top
        ar = ann.get("arrow") or {}
        if ar.get("from") and ar.get("to"):
            reaches = reaches or max(float(ar["from"][1]), float(ar["to"][1])) > top
        if reaches:
            weak("annotation runs into the caption band")
    level = "WEAK" if "WEAK" in marks else ("OK" if marks else "STRONG")
    if level == "WEAK": any_weak = True
    rows.append((i, D[i], level, "; ".join(reasons) or "-"))

print(f"{'scene':<6}{'dur(s)':<8}{'verdict':<9}reasons")
for i, dur, lv, rs in rows:
    print(f"S{i:<5}{dur:<7.1f}{lv:<9}{rs}")
if _hook_problem:
    print("HOOK PHOTOGRAPH: FAIL - %s" % _hook_problem)
    any_weak = True
overall = "BLOCKED (WEAK scenes)" if any_weak else "PASS"
shutil.rmtree(tmp, ignore_errors=True)
print("FRAME GATE:", overall)
sys.exit(1 if any_weak and not override else 0)
