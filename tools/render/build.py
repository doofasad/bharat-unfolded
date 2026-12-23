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

# --- sound cues ---------------------------------------------------------------------------------
# A cue is placed on a cut and nowhere else: the first frame of the episode is not a cut, so it gets
# nothing, and a beat only gets a cue when the picture before it was a different shot. A whoosh on a
# held frame is worse than silence (owner's brief, 22 Dec 2026).
import wave as _wave
import numpy as _np

SR = 48000
_total = sum(D)
_sfx = _np.zeros(int(_total * SR) + SR, dtype=_np.float32)
_drops = []
_cue_n = 0
_rng = _np.random.default_rng(7)          # the same episode sounds the same twice
_t = 0.0
for _i, (_sc, _d) in enumerate(zip(SC, D)):
    _beats = _sc.get("sub_beats") or [{"dur": _d}]
    _bt = _t
    for _k, _b in enumerate(_beats):
        _bd = float(_b.get("dur") or _b.get("duration") or _d)
        _cut = (_k > 0) or (_i > 0)        # a cut before this beat, or the very first frame
        if _cut:
            _i0 = int(_bt * SR)
            if _i == len(SC) - 1 and _k == 0:
                _n = int(0.22 * SR)        # the last scene lands on a low hit
                _tt = _np.linspace(0, 0.22, _n, dtype=_np.float32)
                _f = 75.0 - 40.0 * (_tt / 0.22)
                _sfx[_i0:_i0 + _n] += _np.sin(2 * _np.pi * _np.cumsum(_f) / SR) * _np.exp(-14.0 * _tt) * 0.22
                _cue_n += 1
            elif _k == 0:
                _n = int(0.26 * SR)        # a scene change gets the whoosh
                _env = _np.sin(_np.pi * _np.linspace(0, 1, _n)) ** 2
                _soft = _np.convolve(_rng.standard_normal(_n).astype(_np.float32),
                                     _np.ones(45, dtype=_np.float32) / 45.0, mode="same")
                _sfx[_i0:_i0 + _n] += _soft * _env * 0.16
                _cue_n += 1
        _bt += _bd
    if _i == len(SC) - 1:
        _drops.append((_t, min(_total, _t + _d)))   # the bed drops under the closing beat
    _t += _d
_sfx_path = os.path.join(B, "sfx.wav")
with _wave.open(_sfx_path, "wb") as _wf:
    _wf.setnchannels(1); _wf.setsampwidth(2); _wf.setframerate(SR)
    _wf.writeframes(_np.clip(_sfx[:_total and int(_total * SR)] * 32767, -32767, 32767).astype(_np.int16).tobytes())
try: _PCFG = json.load(open(os.path.join(ROOT, "content", "production_config.json"), encoding="utf-8"))
except (OSError, ValueError): _PCFG = {}
_mvol = float(_PCFG.get("music_volume", 0.14))
_use_sfx = bool(_PCFG.get("enable_sound_cues", True))
_duck = "".join(f",volume=enable='between(t,{a:.3f},{b:.3f})':volume=0.15" for a, b in _drops) if _use_sfx else ""
cmd = ["ffmpeg", "-y", "-v", "error", "-i", os.path.join(B, "comp.mp4"), "-i", voice, "-i", music, "-i", _sfx_path]
fc = ["[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[v]",
      f"[2:a]volume={_mvol:.3f}{_duck},atrim=0:{_total:.3f}[m]",
      f"[3:a]volume={'0.35' if _use_sfx else '0.0'}[s]",
      # normalize=0: the voice and the bed keep the levels they already had. amix divides by the
      # number of inputs by default, so adding a third input would have dropped the narration by
      # about 3.5 dB without anyone asking for it.
      "[v][m][s]amix=inputs=3:duration=first:normalize=0:dropout_transition=0[a]"]
cmd += ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{_total:.3f}", os.path.join(d, "final.mp4")]
subprocess.run(cmd, check=True)
print("sound:", _cue_n, "cue(s),", len(_drops), "music drop(s)")
print("final.mp4 ok", round(sum(D),2), "s")
