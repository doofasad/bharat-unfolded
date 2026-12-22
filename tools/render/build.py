"""Stage 3c: assemble. Concat base scenes, lay the WebM overlays at scene starts,
mix voice (already 0.92x) + music. The end card carries the cached outro audio. Out: episodes/NN/final.mp4
Run: python3 tools/render/build.py episodes/NN"""
import json, os, subprocess, sys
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
import wave, numpy as np
_sr = 48000; _tot_s = sum(D); _sfx = np.zeros(int(_tot_s * _sr) + _sr, dtype=np.float32)
_drops = []
_t0 = 0.0
for _sc, _d in zip(SC, D):
    _sbs = _sc.get("sub_beats") or [{"dur": _d, "sound_cue": _sc.get("sound_cue", "none")}]
    _bt = _t0
    for _sb in _sbs:
        _cue = _sb.get("sound_cue", "none")
        _bd = float(_sb.get("dur", _d))
        if _cue == "music_drop":
            _drops.append((_bt, min(_tot_s, _bt + _bd)))
        elif _cue in ("whoosh", "low_hit"):
            _i0 = int(_bt * _sr)
            if _cue == "whoosh":
                _n = int(0.26 * _sr)
                if _i0 + _n < len(_sfx):
                    _env = np.sin(np.pi * np.linspace(0, 1, _n)) ** 2
                    _soft = np.convolve(np.random.randn(_n).astype(np.float32), np.ones(45, dtype=np.float32) / 45.0, mode="same")
                    _sfx[_i0:_i0 + _n] += _soft * _env * 0.16
            else:
                _n = int(0.22 * _sr)
                if _i0 + _n < len(_sfx):
                    _tt = np.linspace(0, 0.22, _n, dtype=np.float32)
                    _freq = 75.0 - 40.0 * (_tt / 0.22)
                    _hit = np.sin(2 * np.pi * np.cumsum(_freq) / _sr) * np.exp(-14.0 * _tt)
                    _sfx[_i0:_i0 + _n] += _hit * 0.22
        _bt += _bd
    _t0 += _d
_sfx_wav = os.path.join(B, "sfx.wav")
with wave.open(_sfx_wav, "wb") as _wf:
    _wf.setnchannels(1); _wf.setsampwidth(2); _wf.setframerate(_sr)
    _wf.writeframes(np.clip(_sfx[:int(_tot_s * _sr)] * 32767, -32767, 32767).astype(np.int16).tobytes())
_duck = "".join(f",volume=enable='between(t,{a:.3f},{b:.3f})':volume=0.15" for a, b in _drops)
subprocess.run(["ffmpeg","-y","-v","error","-i",os.path.join(B,"comp.mp4"),"-i",voice,"-i",music,"-i",_sfx_wav,
  # The narration is normalised to about -14 LUFS before the bed is mixed under it, which is the level
  # YouTube plays back at. Without it a quiet voice and a loud one land at different volumes, and the
  # music sits differently under each.
  "-filter_complex",f"[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[v];[2:a]volume=0.14{_duck},atrim=0:{sum(D):.3f}[m];[3:a]volume=0.35[s];[v][m][s]amix=inputs=3:duration=first:dropout_transition=0[a]",
  "-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-b:a","160k","-t",str(sum(D)), os.path.join(d,"final.mp4")], check=True)
print("final.mp4 ok", round(sum(D),2), "s")
