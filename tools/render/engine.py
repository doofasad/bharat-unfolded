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

_META=json.load(open(os.path.join(d,"meta.json"),encoding="utf-8"))
K=SP.scale_of(_META)
W,H=SP.size(_META); FPS=SP.FPS
def px(v): return SP.px(v,K)
S=json.load(open(os.path.join(d,"script.json"),encoding="utf-8"))+[None]
# durs.json now ends with the end card's own length (the cached outro), so nothing is appended here.
D=json.load(open(os.path.join(d,"durs.json")))
SC=json.load(open(os.path.join(d,"scenes.json"),encoding="utf-8"))
KEY=json.load(open(os.path.join(d,"meta.json"),encoding="utf-8")).get("keywords",[])
F=lambda n:ImageFont.truetype(_DEV,n)
def ease(x): x=min(max(x,0),1); return 1-(1-x)**3
def kb(im,t,z0,z1,fx,fy,tx,ty):
    iw,ih=im.size; base=min(iw/W,ih/H); cw,ch=W*base,H*base
    z=z0+(z1-z0)*t; cw/=z; ch/=z
    cx=(fx+(tx-fx)*t)*iw; cy=(fy+(ty-fy)*t)*ih
    x0=min(max(cx-cw/2,0),iw-cw); y0=min(max(cy-ch/2,0),ih-ch)
    return im.crop((int(x0),int(y0),int(x0+cw),int(y0+ch))).resize((W,H),Image.BILINEAR)
def dim(im,a): return Image.alpha_composite(im,Image.new("RGBA",(W,H),(0,0,0,a)))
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


def caption(img,I,t):
    """Condensed captions: two or three words at a time, the phrase that carries the point.

    His spec, 14 Dec 2026: minimal subtitles, smaller than 42px, no black band, and only one text
    layer on screen. The narration still speaks the whole line; the screen shows what is worth
    reading. The words step through the line as the line is spoken, which is also the visual change
    the brief asks for every couple of seconds.
    """
    if not S[I]: return img
    words=[w for w in S[I].split() if w]
    if not words: return img
    wins=chunks(words)
    sp=D[I]-0.3; tot=max(1,len(wins)); step=sp/tot
    idx=min(len(wins)-1, int(max(0.0,t)/step))
    cur=wins[idx]
    f=F(44*K); tmp=ImageDraw.Draw(Image.new("RGBA",(8,8)))
    def lay(words):
        ws=[tmp.textlength(x,font=f) for x in words]; sw=tmp.textlength(" ",font=f)
        return ws, sw, sum(ws)+sw*(len(words)-1)
    ws,sw,tw=lay(cur)
    lines=[cur]
    if tw>W-px(160) and len(cur)>1:
        best=None
        for k in range(1,len(cur)):
            t1=lay(cur[:k])[2]; t2=lay(cur[k:])[2]
            if t1<=W-px(160) and t2<=W-px(160) and (best is None or abs(t1-t2)<best[0]): best=(abs(t1-t2),k)
        if best: lines=[cur[:best[1]],cur[best[1]:]]
    lws=[lay(l)[2] for l in lines]
    bw=min(max(lws)+px(56),W-px(60)); x0=(W-bw)/2; y=px(1180); bh=px(84) if len(lines)==1 else px(160)
    # His spec, 20 Dec 2026: yellow on a fifty percent black band, around 42px, clear of the Shorts
    # buttons in the bottom third. The band replaces the shadow, which was unreadable on the busy
    # 1802 cartoon.
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov)
    dd.rounded_rectangle((x0,y-px(16),x0+bw,y+bh-px(16)),px(18),fill=(0,0,0,128))
    for li,l in enumerate(lines):
        ws,sw,_=lay(l); x=(W-lws[li])/2
        for wd,w in zip(l,ws):
            key=any(k in wd for k in KEY)
            dd.text((x+px(2),y+px(8)+li*px(74)+px(2)),wd,font=f,fill=(0,0,0,150))
            dd.text((x,y+px(8)+li*px(74)),wd,font=f,fill=((255,255,255,255) if key else YEL)); x+=w+sw
    return Image.alpha_composite(img.convert("RGBA"),ov)
def credit(img,text):
    if not text: return img
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov); f=F(28*K)
    w=dd.textlength(text,font=f); dd.rounded_rectangle((px(30),px(1830),px(50)+w+px(20),px(1885)),px(14),fill=(0,0,0,140))
    dd.text((px(50),px(1840)),text,font=f,fill=(230,230,230,255))
    return Image.alpha_composite(img,ov)

sc=SC[I]; dur=D[I]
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
k=sc.get("kb",{"z0":1.0,"z1":1.12,"fx":0.5,"fy":0.5,"tx":0.5,"ty":0.5})
os.makedirs(os.path.join(d,"build"),exist_ok=True)
_PRESET,_CRF=SP.x264(K, (json.load(open(os.path.join(d,"meta.json"),encoding="utf-8")) or {}).get("crf"))
enc=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-c:v","libx264","-preset",_PRESET,"-crf",str(_CRF),"-pix_fmt","yuv420p",os.path.join(d,"build",f"base{I}.mp4")],stdin=subprocess.PIPE)
n=int(round(dur*FPS))
for fr in range(n):
    t=fr/FPS; p=fr/max(n-1,1)
    # The plan decides the shots. When tools/visual_director.py has written sub_beats, the render
    # follows them: their durations and their moves, with the punch-in on the beats it marked. With no
    # plan the old rule stands, a still re-cut every three seconds from the next preset.
    sb=sc.get("sub_beats")
    if sb:
        _ends=[]; _acc=0.0
        for _b in sb:
            _acc+=_b["duration"]; _ends.append(_acc)
        b=0
        while b < len(_ends)-1 and t >= _ends[b]: b+=1
        _start=_ends[b]-sb[b]["duration"]
        q=min(max((t-_start)/max(sb[b]["duration"],1e-6),0.0),1.0)
        pres={"in":{"z0":1.00,"z1":1.12,"fx":0.5,"fy":0.5,"tx":0.5,"ty":0.5},
              "out":{"z0":1.16,"z1":1.06,"fx":0.34,"fy":0.5,"tx":0.66,"ty":0.5}}[sb[b].get("motion","in")]
        punch=1.0
        if sb[b].get("punch_in"):
            dt=t-_start
            punch=1.0+0.07*max(0.0,1.0-dt/0.40)**2
        fx=pres["fx"]+(pres["tx"]-pres["fx"])*q; fy=pres["fy"]+(pres["ty"]-pres["fy"])*q
        z=pres["z0"]+(pres["z1"]-pres["z0"])*ease(q)
        im=kb(im0,q,z*punch,z*punch,fx,fy,fx,fy).convert("RGBA")
    else:
        # A still may not hold longer than three seconds: inside a long scene the move is re-cut
        # every 3s from the next preset, so the picture changes even when the photo does not.
        seg=int(t//3)
        _ALT=[{"z0":1.12,"z1":1.12,"fx":0.25,"fy":0.5,"tx":0.75,"ty":0.5},
              {"z0":1.00,"z1":1.12,"fx":0.5,"fy":0.5,"tx":0.5,"ty":0.5}]
        pres=_ALT[(seg-1) % 2]
        if seg:
            im=kb(im0,p,pres["z0"],pres["z1"],pres["fx"],pres["fy"],pres["tx"],pres["ty"]).convert("RGBA")
        else:
            im=kb(im0,p,k["z0"],k["z1"],k["fx"],k["fy"],k["tx"],k["ty"]).convert("RGBA")
    if sc.get("sepia"):
        g=ImageOps.colorize(im.convert("L"),"#241a10","#f2e3c2").convert("RGBA")
        im=Image.blend(im,g,sc["sepia"])
        im=ImageEnhance.Contrast(im).enhance(2.0)
    else:
        im=ImageEnhance.Contrast(im).enhance(1.2)
    im=dim(im,sc.get("dim",40))
    im=caption(im,I,t)
    a=1.0                     # no fade from black: frame one at 0.0s is the picture
    arr=np.asarray(im.convert("RGB"))
    if a<1: arr=(arr*a).astype(np.uint8)
    enc.stdin.write(arr.tobytes())
enc.stdin.close(); enc.wait()
print("base",I,"ok",dur)
