"""Stage 3a: base layer. Ken Burns photo moves + subtitles + credit, one mp4 per scene.
In:  episodes/NN/scenes.json, script.json, durs.json, photos/, ../../assets/fonts
Out: episodes/NN/build/baseI.mp4
Run: python3 tools/render/engine.py episodes/NN I   (one scene per invocation)"""
import json, os, subprocess, sys, math, re
import spec as SP
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageFilter, ImageOps

d = sys.argv[1]; I = int(sys.argv[2])
# A scene without a spoken segment is a broken episode, not a render: on 22 Dec 2026
# 37-brihadeeswara-temple had nine scenes and eight segments and this line raised IndexError, which
# killed the render step and told nobody what was wrong. Say what is wrong instead.
_SC = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
_D = json.load(open(os.path.join(d, "durs.json")))
if I >= len(_D):
    raise SystemExit("scene %d has no spoken segment: %d scene(s) in scenes.json, %d duration(s) in "
                     "durs.json. Re-voice the episode before rendering it." % (I, len(_SC), len(_D)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FD = os.path.join(ROOT, "assets", "fonts")
_LAT = os.path.join(FD, "NotoSans-Bold.ttf"); _DEV = os.path.join(FD, "NotoSansDevanagari-Bold.ttf")
_c = {}
def _lf(n):
    if n not in _c: _c[n] = ImageFont.truetype(_LAT, n)
    return _c[n]
def _runs(text):
    out=[];cur="";cd=None
    for ch in text:
        dv=("\u0900"<=ch<="\u097f") or ch in "\u200c\u200d"
        if ch in " ,.:-()0123456789": cur+=ch; continue
        if cd is None or dv==cd: cur+=ch; cd=dv
        else: out.append((cur,cd)); cur=ch; cd=dv
    out.append((cur, cd if cd is not None else True)); return out
class _D:
    def __init__(s, im): s.d=_Orig(im)
    def textlength(s, text, font=None):
        return sum(s.d.textlength(t, font=(font if dv else _lf(font.size))) for t,dv in _runs(text))
    def text(s, xy, text, font=None, fill=None, **k):
        x,y=xy
        for t,dv in _runs(text):
            f=font if dv else _lf(font.size)
            s.d.text((x,y),t,font=f,fill=fill); x+=s.d.textlength(t,font=f)
    def __getattr__(s,n): return getattr(s.d,n)
_Orig=ImageDraw.Draw
ImageDraw.Draw=lambda im,*a,**k:_D(im)

# Word times for the caption layer, from tools/render/align.py. Absent, every line falls back to
# the even spread inside captions.py, so a missing aligner can never stop a render.
try:
    _WT = json.load(open(os.path.join(d, "word_times.json"), encoding="utf-8"))
except (OSError, ValueError):
    _WT = {}
def _word_times(i):
    segs = _WT.get("segments") or []
    return segs[i] if 0 <= i < len(segs) else None

_META=json.load(open(os.path.join(d,"meta.json"),encoding="utf-8"))
K=SP.scale_of(_META)
# --- animated inserts -----------------------------------------------------------------------------
# His word, 25 Dec 2026: "we can use animations in between wherever required". One switch, default
# off: with it off an episode renders exactly as it did before this file knew about inserts, and a
# scene of kind "motion" falls back to its own still. The rules the inserts obey are docs/STYLE.md.
try:
    _PCFG = json.load(open(os.path.join(ROOT, "content", "production_config.json"), encoding="utf-8"))
except (OSError, ValueError):
    _PCFG = {}
# The environment wins both ways: the switch can be turned on for one run, and just as important
# turned off for one run, which is what the plain fallback in stage.py does when a gate fails.
MOTION_ON = (os.environ.get("BU_MOTION_INSERTS") == "1") if "BU_MOTION_INSERTS" in os.environ \
    else bool(_PCFG.get("enable_motion_inserts"))
import motion as _motion
import diagram as _diagram
W,H=SP.size(_META); FPS=SP.FPS
def px(v): return SP.px(v,K)
S=json.load(open(os.path.join(d,"script.json"),encoding="utf-8"))+[None]
# durs.json now ends with the end card's own length (the cached outro), so nothing is appended here.
D=json.load(open(os.path.join(d,"durs.json")))
SC=json.load(open(os.path.join(d,"scenes.json"),encoding="utf-8"))
KEY=json.load(open(os.path.join(d,"meta.json"),encoding="utf-8")).get("keywords",[])
F=lambda n:ImageFont.truetype(_DEV,n)
def ease(x): x=min(max(x,0),1); return 1-(1-x)**3
def ease_io(x): x=min(max(x,0),1); return 3*x*x-2*x*x*x
def _vignette(tint=(0,0,0)):
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    r=np.sqrt(((xx-W*0.5)/(W*0.65))**2+((yy-H*0.38)/(H*0.55))**2)
    v=np.clip((r-0.35)*155,0,165)
    scrim=np.clip((yy-H*0.48)/(H*0.25)*110,0,115)
    a=np.maximum(v,scrim).astype(np.uint8)
    rgba=np.zeros((H,W,4),dtype=np.uint8)
    rgba[:,:,0]=tint[0]; rgba[:,:,1]=tint[1]; rgba[:,:,2]=tint[2]; rgba[:,:,3]=a
    return Image.fromarray(rgba,"RGBA")
_VIG_MODES={
    "neutral":     _vignette((0,0,0)),
    "warm_lamp":   _vignette((22,12,4)),
    "dawn":        _vignette((28,16,8)),
    "cold_screen": _vignette((6,14,26)),
    "desert":      _vignette((26,18,8)),
}
_CAM={
    # The crash lands in a third of a second and then the frame used to sit still for the rest of
    # the scene, which the frame gate measured as "frozen 60% of scene" on the Tehri hook. The drift
    # keeps it moving to the end without making the crash any less of a crash.
    "crash_zoom":     lambda t:(1.00+0.22*(1-(1-min(1.0,t*2.8))**4)+0.06*min(1.0,t),0.50,0.50),
    "push_in":        lambda t:(1.02+0.13*ease_io(t),0.50,0.47),
    "slow_push":      lambda t:(1.02+0.13*ease_io(t),0.50,0.47),
    "pull_back":      lambda t:(1.16-0.14*ease_io(t),0.50,0.48),
    "drift_out":      lambda t:(1.16-0.14*ease_io(t),0.50,0.48),
    "slow_creep":     lambda t:(1.00+0.08*t,0.50,0.50),
    "whip_pan_left":  lambda t:(1.14,0.68-0.36*ease_io(t),0.50),
    "whip_pan_right": lambda t:(1.14,0.32+0.36*ease_io(t),0.50),
    "tilt_up":        lambda t:(1.16,0.50,0.64-0.28*ease_io(t)),
    "tilt_down":      lambda t:(1.16,0.50,0.36+0.28*ease_io(t)),
    "snap_and_settle":lambda t:(1.12-0.08*ease(min(1.0,t*3.2)),0.50,0.50),
    "step_zoom":      lambda t:(1.02+0.06*(1 if t>0.33 else 0)+0.06*(1 if t>0.66 else 0),0.50,0.48),
    "pendulum":       lambda t:(1.12,0.50+0.06*math.sin(math.pi*t),0.50),
    "breathing":      lambda t:(1.06+0.03*math.sin(2*math.pi*t),0.50,0.50),
    "handheld":       lambda t:(1.10,0.50+0.008*math.sin(11*t),0.50+0.008*math.cos(9*t)),
}
_TMAP = None
def _treatment_motion():
    """The motion map the episode's treatment asks for, read once."""
    global _TMAP
    if _TMAP is not None:
        return _TMAP
    _TMAP = {}
    try:
        import treatment as _TR
        ep = os.environ.get("BU_EPISODE") or ""
        if ep:
            t = _TR.load(_TR.chosen(ep))
            _TMAP = ((t.get("motion") or {}).get("map") or {})
    except Exception:
        _TMAP = {}
    return _TMAP

def kb_cam(im,t,preset,punch=0.0):
    preset = _treatment_motion().get(preset, preset)
    z,fx,fy=_CAM.get(preset,_CAM["push_in"])(t)
    z+=punch
    iw,ih=im.size; base=min(iw/W,ih/H); cw,ch=W*base/z,H*base/z
    x0=min(max(fx*iw-cw/2,0),iw-cw); y0=min(max(fy*ih-ch/2,0),ih-ch)
    return im.crop((int(x0),int(y0),int(x0+cw),int(y0+ch))).resize((W,H),Image.BILINEAR)
def paper_cutout(im,t):
    from PIL import ImageFilter
    bg=kb_cam(im,0.5,"slow_creep").resize((W//4,H//4),Image.BILINEAR).filter(ImageFilter.GaussianBlur(14)).resize((W,H),Image.BILINEAR).convert("RGBA")
    bg=Image.alpha_composite(bg,Image.new("RGBA",(W,H),(10,12,16,175)))
    iw,ih=im.size; sc=min(px(820)/iw,px(660)/ih)*(1.0+0.03*t)
    pw,ph=int(iw*sc),int(ih*sc)
    card=im.resize((pw,ph),Image.BILINEAR).convert("RGBA")
    pad=px(18)
    mat=Image.new("RGBA",(pw+pad*2,ph+pad*2),(242,232,210,255))
    mat.paste(card,(pad,pad))
    ang=-1.8+3.6*ease_io(t)
    rot=mat.rotate(ang,resample=Image.BILINEAR,expand=True)
    x0=(W-px(40)-rot.width)//2; y0=px(560)-rot.height//2+int(px(12)*(0.5-t))
    bg.alpha_composite(rot,(max(px(20),x0),max(px(180),y0)))
    return bg
def kb(im,t,z0,z1,fx,fy,tx,ty):
    iw,ih=im.size; base=min(iw/W,ih/H); cw,ch=W*base,H*base
    z=z0+(z1-z0)*t; cw/=z; ch/=z
    cx=(fx+(tx-fx)*t)*iw; cy=(fy+(ty-fy)*t)*ih
    x0=min(max(cx-cw/2,0),iw-cw); y0=min(max(cy-ch/2,0),ih-ch)
    return im.crop((int(x0),int(y0),int(x0+cw),int(y0+ch))).resize((W,H),Image.BILINEAR)
def dim(im,a,light="neutral"): return Image.alpha_composite(im,_VIG_MODES.get(light,_VIG_MODES["neutral"]))
def wrap(dd,text,font,maxw):
    ls=[];cur=""
    for w in text.split(" "):
        t=(cur+" "+w).strip()
        if dd.textlength(t,font=font)<=maxw: cur=t
        else: ls.append(cur); cur=w
    ls.append(cur); return ls
def chunks(text):
    parts=[p.strip() for p in re.split(r"(?<=[,;!])", text) if p.strip()]
    if len(parts)<2:
        w=text.split(" ")
        if len(w)>6:
            mid=len(w)//2; parts=[" ".join(w[:mid])," ".join(w[mid:])]
        else: parts=[text]
    while len(parts)>3:
        i=min(range(len(parts)-1), key=lambda j: len(parts[j])+len(parts[j+1]))
        parts[i:i+2]=[parts[i]+" "+parts[i+1]]
    out=[p.split(" ") for p in parts]
    assert all(isinstance(c,list) for c in out), "caption chunks must be word lists, not strings - drawing chars singly breaks raqm Devanagari shaping (dotted circles)"
    return out
YEL=(255,225,0,255)
# A chunk may not begin with a word that binds to the word before it. "में शामिल हुआ" on screen is
# the fragment the owner objected to on 14 Dec 2026: the postposition had been cut from the noun it
# belongs to. Three words stays the ceiling; a chunk may be shorter, and may run one word long, so
# that every chunk is something a person could say in one breath.
BIND_LEFT = {"का", "की", "के", "को", "में", "से", "पर", "ने", "तक", "और", "या", "कि", "जो", "ही", "भी"}


def chunks(words, ceil=3):
    wins, i = [], 0
    while i < len(words):
        wins.append(words[i:i + ceil])
        i += ceil
    for k in range(1, len(wins)):
        while wins[k] and wins[k][0] in BIND_LEFT:
            wins[k - 1].append(wins[k].pop(0))
    wins = [w for w in wins if w]
    if len(wins) > 1 and len(wins[-1]) == 1:
        wins[-2] += wins[-1]
        wins.pop()
    return wins


def caption(img,I,t,sc=None):
    """Condensed captions: two or three words at a time, the phrase that carries the point.

    His spec, 14 Dec 2026: minimal subtitles, smaller than 42px, no black band, and only one text
    layer on screen. The narration still speaks the whole line; the screen shows what is worth
    reading. The words step through the line as the line is spoken, which is also the visual change
    the brief asks for every couple of seconds.
    """
    if not S[I]: return img
    # Rule 3 (docs/STYLE.md): the caption is the only text layer. On the beat a word earns it, that
    # word is set at display size in the same layer and the chunk steps out of the way; the two are
    # never on screen together, so this stays one layer and not a second graphic.
    pr=((sc or {}).get("promote") or {}) if MOTION_ON else {}
    # On a paper insert the caption cannot be white with a black outline: it goes to the ink colour
    # with no outline, which is what he asked for (25 Dec). Amber does not survive on cream either,
    # so on paper the accent stays in the graphic and the type is ink throughout.
    _sp = (sc or {}).get("spec") or {}
    # A paper insert is a paper insert whatever field says so. The scenes carry visual_mode, not
    # kind, so this test used to answer False for every scene in the episode: with caption_style
    # burned_later the engine then drew nothing, the amber pass burned white type over cream paper,
    # and three paper_cutout scenes came back from the frame gate as "subtitle missing in a voiced
    # scene; subtitle band low legibility contrast" on 29 Dec 2026.
    _vm = str((sc or {}).get("visual_mode") or "")
    paper = bool(MOTION_ON and (
        (sc or {}).get("kind") == "motion"
        or _vm in ("paper_cutout", "paper_quote", "paper_collage")
        or _sp.get("type") == "diagram" and (_sp.get("spec") or {}).get("style") == "paper_collage"))
    if pr.get("text") and float(pr.get("from",0))<=t<float(pr.get("to",0)):
        probe=ImageDraw.Draw(Image.new("RGBA",(8,8)))
        import engine_geometry as _GP
        maxw=2*(px(_GP.CAPTION_RIGHT)-W//2)-px(40)
        size=int(190*K)
        f=None
        while size>60:
            f=F(size)
            if probe.textlength(pr["text"],font=f)<=maxw: break
            size-=6
        f=f or F(72*K)
        ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov)
        pop=0.94+0.06*ease(min(1.0,max(0.0,(t-float(pr.get("from",0)))/0.18)))
        f=F(int(size*pop))
        w=dd.textlength(pr["text"],font=f)
        dd.text(((W-w)//2,px(_GP.CAPTION_Y)-f.size*0.62),pr["text"],font=f,fill=(23,19,14,255) if paper else (255,178,20,255))
        return Image.alpha_composite(img.convert("RGBA"),ov)
    # Rule 3, other side of the same coin: an insert with no promoted word carries its own type, so
    # the caption steps out for that scene rather than putting a second text block on the frame.
    # His approved look, 27 Dec 2026: one word at a time, white in a black box, no amber on the
    # caption at all. The whole decision lives in captions.py so it can be drawn and looked at
    # without rendering an episode; the old chunked path below is untouched when this is off.
    _style = str((globals().get("_PCFG") or {}).get("caption_style") or "")
    if _style == "burned_later" and not paper:
        # The amber caption pass (tools/render/captions_amber.py) burns them after assembly, from
        # word times it measures itself. Drawing here as well would put two caption layers on one
        # frame, so this style draws none.
        return img
    if _style == "word_box" and not paper:
        import engine_geometry as _GPw
        import captions as _CAP
        return _CAP.draw(img, S[I].split(), D[I], t,
                         size_px=int((globals().get("_PCFG") or {}).get("caption_size_px", 72)),
                         y=px(_GPw.CAPTION_Y), k=K, seg=_word_times(I))
    words=[w for w in S[I].split() if w]
    if not words: return img
    wins=chunks(words)
    sp=D[I]-0.3; tot=max(1,len(wins)); step=sp/tot
    idx=min(len(wins)-1, int(max(0.0,t)/step))
    cur=wins[idx]
    age=max(0.0,t-idx*step)
    pop=0.90+0.10*ease(min(1.0,age/0.10))
    # His words, 22 Dec 2026: "As antigravity suggestes". So the caption is 72 px, centred on y1080,
    # with the amber highlight on the word that carries the number, and the earlier 42 px band rule
    # is replaced rather than layered. The geometry lives in engine_geometry.py and nowhere else, so
    # the renderer, frame_gate and quality_gate move together.
    import engine_geometry as _G
    try: _PCFG=json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),"content","production_config.json"),encoding="utf-8"))
    except (OSError,ValueError): _PCFG={}
    f=F(int(int(_PCFG.get("caption_size_px",72))*K*pop)); tmp=ImageDraw.Draw(Image.new("RGBA",(8,8)))
    def lay(words):
        ws=[tmp.textlength(x,font=f) for x in words]; sw=tmp.textlength(" ",font=f)
        return ws, sw, sum(ws)+sw*(len(words)-1)
    ws,sw,tw=lay(cur)
    lines=[cur]
    capw=2*(px(_G.CAPTION_RIGHT)-W//2)-px(40)
    if tw>capw and len(cur)>1:
        best=None
        for k in range(1,len(cur)):
            t1=lay(cur[:k])[2]; t2=lay(cur[k:])[2]
            if t1<=capw and t2<=capw and (best is None or abs(t1-t2)<best[0]): best=(abs(t1-t2),k)
        if best: lines=[cur[:best[1]],cur[best[1]:]]
    lws=[lay(l)[2] for l in lines]
    lh=px(_G.CAPTION_LINE_H); y=px(_G.CAPTION_Y)-(len(lines)*lh)//2
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov)
    for li,l in enumerate(lines):
        ws,sw,_=lay(l); x=max(px(70),(W-px(60)-lws[li])/2); cy=y+li*lh
        for wd,w in zip(l,ws):
            key=any(k.lower() in wd.lower() for k in KEY) or any(ch.isdigit() for ch in wd)
            if paper:
                dd.text((x,cy),wd,font=f,fill=(23,19,14,255)); x+=w+sw; continue
            col=(255,178,20,255) if key else (255,255,255,255)
            for ox,oy in ((-3,-3),(3,-3),(-3,3),(3,3),(0,5)):
                dd.text((x+px(ox),cy+px(oy)),wd,font=f,fill=(0,0,0,225))
            dd.text((x,cy),wd,font=f,fill=col); x+=w+sw
    return Image.alpha_composite(img.convert("RGBA"),ov)
def credit(img,text):
    if not text: return img
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov); f=F(26*K)
    w=dd.textlength(text,font=f); dd.rounded_rectangle((px(36),px(1420),px(64)+w,px(1474)),px(12),fill=(0,0,0,140))
    dd.text((px(50),px(1428)),text,font=f,fill=(230,230,230,255))
    return Image.alpha_composite(img,ov)

sc=SC[I]; dur=D[I]
_SP = sc.get("spec") if (sc.get("kind")=="motion" and MOTION_ON) else None
_MS = _SP if (_SP or {}).get("type") in getattr(_motion,"TYPES",{}) else None
# a diagram card: one script line, a mechanism drawn correct, same switch and same gates
_DG = _SP if (_SP or {}).get("type")=="diagram" else None
ph=sc.get("photo")
# Commons files carry EXIF orientation (this series already shipped one photo sideways because of it),
# and PIL does not apply the tag on its own.
im0=ImageOps.exif_transpose(Image.open(os.path.join(d,"photos",ph))).convert("RGB") if ph else Image.new("RGB",(W,H),(16,20,28))
# A paper edge is taken off here rather than in the file: the licensed photograph in the
# repository stays untouched, and the crop that was applied is recorded in scenes.json.
_cr=sc.get("crop")
if _cr and ph:
    _W0,_H0=im0.size
    im0=im0.crop((int(_cr[0]*_W0),int(_cr[1]*_H0),int((1-_cr[2])*_W0),int((1-_cr[3])*_H0)))
# keep enough photo pixels for a 4K crop: the 9:16 window of a 4000x3000 photo is 1687x3000 and is
# upscaled to 2160x3840, so do not throw the pixels away before the crop
_CAP = 2600 if K == 1 else 5200
if max(im0.size) > _CAP:
    r = _CAP / max(im0.size); im0 = im0.resize((int(im0.size[0]*r), int(im0.size[1]*r)), Image.LANCZOS)
_sb_cache={}
for _sb in sc.get("sub_beats") or []:
    _sph=_sb.get("photo")
    if _sph and _sph not in _sb_cache:
        _im=ImageOps.exif_transpose(Image.open(os.path.join(d,"photos",_sph))).convert("RGB")
        if max(_im.size)>_CAP:
            _r=_CAP/max(_im.size); _im=_im.resize((int(_im.size[0]*_r),int(_im.size[1]*_r)),Image.LANCZOS)
        _sb_cache[_sph]=_im
_broll_cache={}
for _sb in sc.get("sub_beats") or []:
    _br=_sb.get("broll")
    if _br and _br not in _broll_cache:
        _bp=os.path.join(d,"broll",_br)
        _frames=[]
        if os.path.exists(_bp):
            _need=max(1,int(round(float(_sb.get("dur",2.5))*FPS)))
            _p=subprocess.run(["ffmpeg","-v","error","-stream_loop","-1","-i",_bp,"-t",f"{float(_sb.get('dur',2.5)):.2f}",
                               "-vf",f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                               "-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True)
            _stride=W*H*3
            for _off in range(0,len(_p.stdout)-_stride+1,_stride):
                _im_b=Image.frombytes("RGB",(W,H),_p.stdout[_off:_off+_stride])
                if float(np.asarray(_im_b.convert("L")).mean())>=12.0:
                    _frames.append(_im_b.convert("RGBA"))
                if len(_frames)>=_need: break
        _broll_cache[_br]=_frames
k=sc.get("kb",{"z0":1.0,"z1":1.12,"fx":0.5,"fy":0.5,"tx":0.5,"ty":0.5})
os.makedirs(os.path.join(d,"build"),exist_ok=True)
_PRESET,_CRF=SP.x264(K, (json.load(open(os.path.join(d,"meta.json"),encoding="utf-8")) or {}).get("crf"))
enc=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-c:v","libx264","-preset",_PRESET,"-crf",str(_CRF),"-pix_fmt","yuv420p",os.path.join(d,"build",f"base{I}.mp4")],stdin=subprocess.PIPE)
n=int(round(dur*FPS))
for fr in range(n):
    t=fr/FPS; p=fr/max(n-1,1)
    sbs=sc.get("sub_beats") or []
    light=sc.get("light","neutral")
    if _DG is not None:
        im=_diagram.render(_DG["spec"],t,dur,W,H).convert("RGBA")
    elif _MS is not None:
        # an insert is a scene like any other: same caption, same credit, same gates
        im=_motion.render(_MS,t,dur,W,H,K,_LAT).convert("RGBA")
        # the insert keeps moving under its own type: a slow push-in, the same grammar the stills
        # use, so a settled graphic is never a frozen frame (frame_gate measures this)
        _z=1.0+0.085*(t/max(dur,0.1))
        _cw,_ch=int(W/_z),int(H/_z)
        im=im.crop(((W-_cw)//2,(H-_ch)//2,(W-_cw)//2+_cw,(H-_ch)//2+_ch)).resize((W,H),Image.LANCZOS)
    elif sbs:
        acc,sb=0.0,sbs[-1]
        for cand in sbs:
            if t<=acc+cand["dur"]: sb=cand; break
            acc+=cand["dur"]
        t_loc=(t-acc)/max(sb["dur"],0.1)
        punch=0.055*(1.0-ease(min(1.0,(t-acc)/0.20))) if sb.get("punch") else 0.0
        src=_sb_cache.get(sb.get("photo"),im0)
        light=sb.get("light",light)
        _bframes=_broll_cache.get(sb.get("broll") or "") or []
        if _bframes:
            _bf_idx=min(len(_bframes)-1,max(0,int((t-acc)*FPS)))
            im=_bframes[_bf_idx]
        elif sb.get("paper_cutout") or sc.get("visual_mode")=="paper_cutout":
            im=paper_cutout(src,t_loc)
        else:
            im=kb_cam(src,t_loc,sb.get("motion","push_in"),punch=punch).convert("RGBA")
    else:
        seg=int(t//3)
        _ALT=[{"z0":1.12,"z1":1.12,"fx":0.25,"fy":0.5,"tx":0.75,"ty":0.5},
              {"z0":1.00,"z1":1.12,"fx":0.5,"fy":0.5,"tx":0.5,"ty":0.5}]
        pres=_ALT[(seg-1) % 2]
        if seg:
            im=kb(im0,p,pres["z0"],pres["z1"],pres["fx"],pres["fy"],pres["tx"],pres["ty"]).convert("RGBA")
        else:
            im=kb(im0,p,k["z0"],k["z1"],k["fx"],k["fy"],k["tx"],k["ty"]).convert("RGBA")
    if _MS is None and _DG is None:
        if sc.get("sepia"):
            g=ImageOps.colorize(im.convert("L"),"#241a10","#f2e3c2").convert("RGBA")
            im=Image.blend(im,g,sc["sepia"])
            im=ImageEnhance.Contrast(im).enhance(2.0)
        else:
            im=ImageEnhance.Contrast(im).enhance(1.2)
        im=dim(im,sc.get("dim",40),light=light)
    # The annotation layer: a chip, a ring and a leader-line callout, from the block the visual
    # director put on this beat. Drawn over the picture and under the caption, so the caption
    # stays the only text layer at the bottom of the frame.
    if sc.get("annotation"):
        import annotate as _ANN
        im=_ANN.draw(im, sc["annotation"], k=K)
    im=caption(im,I,t,sc)
    im=credit(im,None if (_MS is not None or _DG is not None) else sc.get("credit"))
    a=1.0                     # no fade from black: frame one at 0.0s is the picture
    arr=np.asarray(im.convert("RGB"))
    if a<1: arr=(arr*a).astype(np.uint8)
    enc.stdin.write(arr.tobytes())
enc.stdin.close(); enc.wait()
print("base",I,"ok",dur)
