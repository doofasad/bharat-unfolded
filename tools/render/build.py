"""Stage 3c: assemble. Concat base scenes, lay the WebM overlays at scene starts,
mix voice (already 0.92x) + music. The end card carries the cached outro audio. Out: episodes/NN/final.mp4
Run: python3 tools/render/build.py episodes/NN"""
import json, math, os, subprocess, sys
import spec as SP
d = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = os.path.join(d, "build")
# durs.json already ends with the end card's own length (the cached outro), so the audio
# timeline is exactly the scene timeline and nothing is padded past the last frame.
D = json.load(open(os.path.join(d, "durs.json")))
SC = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
ov = set(json.load(open(os.path.join(B, "overlays.json")))) if os.path.exists(os.path.join(B, "overlays.json")) else set()
# No end card, no closing question, no follow ask: the card scene is not in the video at all,
# and its cached outro audio is not in the mix. D is trimmed to the scenes that survive.
KEEP = [i for i, sc in enumerate(SC) if not sc.get("end_card")]
if len(KEEP) != len(SC):
    print("end card dropped:", len(SC) - len(KEEP), "scene(s) removed")
    SC = [SC[i] for i in KEEP]
    D = [D[i] for i in KEEP]
    ov = set(i for i in ov if i in KEEP)
    for j, i in enumerate(KEEP):
        pass
n = len(SC)
lst = os.path.join(B, "list.txt")
open(lst, "w").write("".join(f"file 'base{i}.mp4'\n" for i in KEEP))
subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",lst,"-c","copy",os.path.join(B,"base_all.mp4")], check=True)
starts = [0.0]
for x in D[:-1]: starts.append(starts[-1] + x)
cmd = ["ffmpeg","-y","-v","error","-i",os.path.join(B,"base_all.mp4")]
for i in sorted(ov): cmd += ["-itsoffset", f"{starts[i]:.3f}", "-i", os.path.join(B, f"ov{i}.mov")]  # align each overlay's t=0 to its scene start; without this the overlay EOF-repeats its last frame (frozen)
fc = []
last = "[0:v]"
for j, i in enumerate(sorted(ov)):
    st = starts[i]; en = starts[i] + D[i]
    fc.append(f"[{j+1}:v]format=rgba[ov{j}]")
    out = f"[v{j}]"
    fc.append(f"{last}[ov{j}]overlay=0:0:enable='between(t,{st:.3f},{en:.3f})'{out}")
    last = out
_M=json.load(open(os.path.join(d,"meta.json"),encoding="utf-8"))
_P,_C=SP.x264(SP.scale_of(_M), _M.get("crf"))
cmd += ["-filter_complex", ";".join(fc), "-map", last, "-c:v","libx264","-preset",_P,"-crf",str(_C),"-pix_fmt","yuv420p", os.path.join(B,"comp.mp4")] if fc else ["-c","copy", os.path.join(B,"comp.mp4")]
subprocess.run(cmd, check=True)
voice = os.path.join(B, "voice.wav")
parts = [os.path.abspath(os.path.join(d, "audio", f"seg{i}.wav")) for i in KEEP]   # every segment, the end card included
vl = os.path.join(B, "vlist.txt"); open(vl, "w").write("".join(f"file '{p}'\n" for p in parts))
subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",vl,"-c","copy",voice.replace(".wav","_raw.wav")], check=True)
subprocess.run(["ffmpeg","-y","-v","error","-i",voice.replace(".wav","_raw.wav"),"-af","apad","-t",str(sum(D)),voice], check=True)
music = os.path.join(ROOT, "assets", "music.mp3")


def tick_times():
    """Where a quiet tick goes: every overlay entrance, and where an episode has no overlays, the
    detail cuts. Spaced at least 2.5s apart rather than on every cut (owner, 22 Dec 2026)."""
    marks = sorted(starts[i] for i in sorted(ov))
    if not marks:
        for i, sc in enumerate(SC):
            d = D[i]
            nb = min(3, max(1, int(math.ceil(d / 2.6)))) if d > 2.8 else 1
            marks += [starts[i] + b * d / nb for b in range(1, nb)]
    out = []
    for m in sorted(marks):
        if not out or m - out[-1] >= 2.5:
            out.append(round(m, 3))
    return out


TICKS = tick_times()
total = sum(D)
tick_src = ("aevalsrc='0.6*exp(-t*95)*sin(2*PI*900*t)':d=0.12:s=48000")
cmd = ["ffmpeg", "-y", "-v", "error", "-i", os.path.join(B, "comp.mp4"), "-i", voice, "-i", music]
if TICKS:
    cmd += ["-f", "lavfi", "-i", tick_src]
fc = ["[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[v]",
      f"[2:a]volume=0.14,atrim=0:{total:.3f}[m]",
      "[v][m]amix=inputs=2:duration=first:dropout_transition=0[vm]"]
if TICKS:
    # One tick per mark, mixed in under the voice: the narration and the music bed keep the levels
    # they already had, because this stage is added with normalize=0 rather than folded into the mix.
    n = len(TICKS)
    fc.append("[3:a]" + f"asplit={n}" + "".join(f"[s{k}]" for k in range(n)))
    for k, at in enumerate(TICKS):
        fc.append(f"[s{k}]adelay={int(round(at*1000))}|{int(round(at*1000))},volume=0.06[t{k}]")
    fc.append("".join(f"[t{k}]" for k in range(n)) + f"amix=inputs={n}:duration=longest:normalize=0[tk]")
    fc.append("[vm][tk]amix=inputs=2:duration=first:normalize=0:dropout_transition=0[a]")
    out_label = "[a]"
else:
    out_label = "[vm]"
cmd += ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", out_label,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", os.path.join(d, "final.mp4")]
subprocess.run(cmd, check=True)
print("ticks:", len(TICKS), TICKS)
print("final.mp4 ok", round(sum(D),2), "s")
