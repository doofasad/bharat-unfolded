"""Stage 3c: assemble. Concat base scenes, lay the WebM overlays at scene starts,
mix voice (already 0.92x) + music, keep the silent end card. Out: episodes/NN/final.mp4
Run: python3 tools/render/build.py episodes/NN"""
import json, os, subprocess, sys
d = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = os.path.join(d, "build")
D = json.load(open(os.path.join(d, "durs.json"))) + [3.0]
SC = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
ov = set(json.load(open(os.path.join(B, "overlays.json")))) if os.path.exists(os.path.join(B, "overlays.json")) else set()
n = len(SC)
lst = os.path.join(B, "list.txt")
open(lst, "w").write("".join(f"file 'base{i}.mp4'\n" for i in range(n)))
subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",lst,"-c","copy",os.path.join(B,"base_all.mp4")], check=True)
starts = [0.0]
for x in D[:-1]: starts.append(starts[-1] + x)
cmd = ["ffmpeg","-y","-v","error","-i",os.path.join(B,"base_all.mp4")]
for i in sorted(ov): cmd += ["-i", os.path.join(B, f"ov{i}.webm")]
fc = []
last = "[0:v]"
for j, i in enumerate(sorted(ov)):
    st = starts[i]; en = starts[i] + D[i]
    fc.append(f"[{j+1}:v]format=rgba,colorchannelmixer=aa=1[ov{j}]")
    out = f"[v{j}]"
    fc.append(f"{last}[ov{j}]overlay=0:0:enable='between(t,{st:.3f},{en:.3f})'{out}")
    last = out
cmd += ["-filter_complex", ";".join(fc), "-map", last, "-c:v","libx264","-preset","veryfast","-crf","14","-pix_fmt","yuv420p", os.path.join(B,"comp.mp4")] if fc else ["-c","copy", os.path.join(B,"comp.mp4")]
subprocess.run(cmd, check=True)
voice = os.path.join(B, "voice.wav")
parts = [os.path.join(d, "audio", f"seg{i}.wav") for i in range(len(D) - 1)]
sil = os.path.join(B, "sil.wav")
subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i","anullsrc=r=24000:cl=mono","-t","3","-q:a","9","-acodec","libmp3lame",sil.replace(".wav",".mp3")], check=True)
vl = os.path.join(B, "vlist.txt"); open(vl, "w").write("".join(f"file '{p}'\n" for p in parts))
subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",vl,"-c","copy",voice.replace(".wav","_raw.wav")], check=True)
subprocess.run(["ffmpeg","-y","-v","error","-i",voice.replace(".wav","_raw.wav"),"-af","apad","-t",str(sum(D)),voice], check=True)
music = os.path.join(ROOT, "assets", "music.mp3")
subprocess.run(["ffmpeg","-y","-v","error","-i",os.path.join(B,"comp.mp4"),"-i",voice,"-i",music,
  "-filter_complex",f"[1:a]volume=1.0[v];[2:a]volume=0.14,atrim=0:{sum(D):.3f}[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
  "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","160k","-t",str(sum(D)), os.path.join(d,"final.mp4")], check=True)
print("final.mp4 ok", round(sum(D),2), "s")
