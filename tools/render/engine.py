"""Stage 3a: base layer. Ken Burns photo moves + subtitles + credit, one mp4 per scene.
In:  episodes/NN/scenes.json, script.json, durs.json, photos/, ../../assets/fonts
Out: episodes/NN/build/baseI.mp4
Run: python3 tools/render/engine.py episodes/NN I   (one scene per invocation)"""
import json, os, subprocess, sys, math, re
import spec as SP
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageFilter, ImageOps

d = sys.argv[1]; I = int(sys.argv[2])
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


AMBER=(255,170,0,255); WHITE=(255,255,255,255)
_STOP=set("the a an and or of to in on at for with from was were is are it he she his her that this but so all had has have not no as by be been they their there then when what who".split())

def emphasis(words):
    """One or two words per card carry the amber and the rest stay quiet (owner, 22 Dec 2026).

    The rule picks the words that carry the point: a word the episode already lists as a keyword, then
    a long word, and a second one only when it scores as strongly. Everything else is white, because a
    card where half the words are lit is decoration, not emphasis.
    """
    scored=[]
    for i,w in enumerate(words):
        k=re.sub(r"[^0-9A-Za-z\u0900-\u097f]","",w)
        if not k: continue
        if k in KEY: s=3
        elif len(k)>=7: s=2
        elif len(k)>=5 and k.lower() not in _STOP: s=1
        else: s=0
        if s: scored.append((s,-i,i))
    scored.sort(reverse=True)
    if not scored:
        return {max(range(len(words)), key=lambda i: len(words[i]))} if words else set()
    picked=[scored[0][2]]
    if len(words)>=3 and len(scored)>1 and scored[1][0]>=2: picked.append(scored[1][2])
    return set(picked[:2])


def scrim(img,top,bottom,peak=0.58,fall=None):
    """A soft vertical gradient under the words: it rises from nothing to its darkest under the text
    and falls away again, so there is no edge to see. A gradient that simply stopped at the band's
    bottom drew a hard line across the photo, which is exactly the band this replaces."""
    fall = int(fall if fall is not None else (bottom - top) * 0.9)
    top=max(0,int(top)); bottom=min(H,int(bottom)); end=min(H,bottom+fall)
    if bottom<=top: return img
    col=Image.new("L",(1,H),0); d=ImageDraw.Draw(col)
    for y in range(top,bottom):
        d.point((0,y),fill=int(255*peak*((y-top)/float(bottom-top))**0.8))
    for y in range(bottom,end):
        v=1.0-((y-bottom)/float(max(1,end-bottom)))
        d.point((0,y),fill=int(255*peak*(v**1.4)))
    black=Image.new("RGBA",(W,H),(0,0,0,255)); black.putalpha(col.resize((W,H)))
    return Image.alpha_composite(img.convert("RGBA"),black)


def caption(img,I,t):
    """Condensed captions: two or three words at a time, the phrase that carries the point.

    His spec, 22 Dec 2026, replaces the earlier one (minimal subtitles, no black band, one text
    layer): one or two key words in amber, the rest bold white, over a subtle vertical gradient
    scrim. The block is capped inside the phone's safe area, so a wide card can never run under the
    like column. The narration still speaks the whole line; the screen shows what is worth reading.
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
    # The widest card the safe area allows: centred, so the block may be at most 2*(SAFE_RIGHT-540).
    capw=2*(SP.safe_right(K)-W//2)-px(40)
    ws,sw,tw=lay(cur)
    lines=[cur]
    if tw>capw and len(cur)>1:
        best=None
        for k in range(1,len(cur)):
            t1=lay(cur[:k])[2]; t2=lay(cur[k:])[2]
            if t1<=capw and t2<=capw and (best is None or abs(t1-t2)<best[0]): best=(abs(t1-t2),k)
        if best: lines=[cur[:best[1]],cur[best[1]:]]
    lws=[lay(l)[2] for l in lines]
    bw=min(max(lws)+px(56),capw); x0=(W-bw)/2; y=px(1180); bh=px(84) if len(lines)==1 else px(160)
    img=scrim(img,y-px(90),y+bh+px(10))
    lit=emphasis(cur)
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov)
    n=0
    for li,l in enumerate(lines):
        ws,sw,_=lay(l); x=(W-lws[li])/2
        for wd,w in zip(l,ws):
            hot=(n in lit); n+=1
            dd.text((x+px(2),y+px(8)+li*px(74)+px(3)),wd,font=f,fill=(0,0,0,170))
            dd.text((x,y+px(8)+li*px(74)),wd,font=f,fill=(AMBER if hot else WHITE)); x+=w+sw
    return Image.alpha_composite(img.convert("RGBA"),ov)


def annotate(im,a):
    """Drawn on the photo, before the move, so it belongs to the picture rather than floating over it.

    A spotlight dims everything but the thing the line is about; a ring circles it. No arrow, no
    label, no decoration: if the picture has nothing honest to point at, scenes.json carries no annot
    and nothing is drawn.
    """
    if not a: return im
    kind=a.get("kind"); cx=a.get("cx",0.5); cy=a.get("cy",0.5); rx=a.get("rx",0.12); ry=a.get("ry",0.12)
    iw,ih=im.size; box=[(cx-rx)*iw,(cy-ry)*ih,(cx+rx)*iw,(cy+ry)*ih]
    if kind=="spotlight":
        mask=Image.new("L",(iw,ih),int(a.get("dim",150))); ImageDraw.Draw(mask).ellipse(box,fill=0)
        mask=mask.filter(ImageFilter.GaussianBlur(max(2,iw*0.025)))
        black=Image.new("RGBA",(iw,ih),(0,0,0,255)); black.putalpha(mask)
        return Image.alpha_composite(im.convert("RGBA"),black)
    if kind=="ring":
        ov=Image.new("RGBA",(iw,ih),(0,0,0,0))
        ImageDraw.Draw(ov).ellipse(box,outline=(255,255,255,int(a.get("alpha",200))),width=max(2,int(iw*0.0035)))
        return Image.alpha_composite(im.convert("RGBA"),ov)
    return im


def credit(img,text):
    """The photo credit, just above the phone's bottom UI (y1885 was inside YouTube's own row)."""
    if not text: return img
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(ov); f=F(26*K)
    w=dd.textlength(text,font=f); y0=px(1428); h=px(46)
    x0=px(28); x1=min(x0+w+px(28), SP.safe_right(K)-px(10))
    dd.rounded_rectangle((x0,y0,x1,y0+h),px(12),fill=(0,0,0,120))
    dd.text((x0+px(14),y0+px(9)),text,font=f,fill=(225,225,225,235))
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
# Anything drawn on the photo is drawn before the move, so it stays with the picture.
im0=annotate(im0,sc.get("annot"))
os.makedirs(os.path.join(d,"build"),exist_ok=True)
_PRESET,_CRF=SP.x264(K, (json.load(open(os.path.join(d,"meta.json"),encoding="utf-8")) or {}).get("crf"))
enc=subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-c:v","libx264","-preset",_PRESET,"-crf",str(_CRF),"-pix_fmt","yuv420p",os.path.join(d,"build",f"base{I}.mp4")],stdin=subprocess.PIPE)
n=int(round(dur*FPS))
for fr in range(n):
    t=fr/FPS; p=fr/max(n-1,1)
    # Detail cuts (owner, 22 Dec 2026): a spoken line gets up to two visual beats, so something
    # changes every two to two and a half seconds, and each cut carries a short ease-out punch-in
    # instead of a flat hard cut. A shot still never runs past three seconds, which is why a line
    # longer than about 5.2s gets a third beat rather than a 3.1s shot.
    _B=[{"z0":1.00,"z1":1.10,"fx":0.50,"fy":0.50,"tx":0.50,"ty":0.50},
        {"z0":1.16,"z1":1.08,"fx":0.34,"fy":0.50,"tx":0.66,"ty":0.50},
        {"z0":1.06,"z1":1.18,"fx":0.50,"fy":0.34,"tx":0.50,"ty":0.62},
        {"z0":1.18,"z1":1.18,"fx":0.30,"fy":0.44,"tx":0.70,"ty":0.56}]
    beats=sc.get("beats") or _B
    nb=min(3,max(1,int(math.ceil(dur/2.6)))) if dur>2.8 else 1
    bl=dur/nb
    b=min(nb-1,int(t//bl)); q=min(max((t-b*bl)/max(bl,1e-6),0.0),1.0)
    pres=beats[b % len(beats)] if b else k
    z=pres["z0"]+(pres["z1"]-pres["z0"])*ease(q)
    punch=1.0
    if b:
        dt=t-b*bl
        if dt<0.40: punch=1.0+0.07*(1.0-(dt/0.40))**2      # strong at the cut, gone in four tenths
    fx=pres["fx"]+(pres["tx"]-pres["fx"])*q; fy=pres["fy"]+(pres["ty"]-pres["fy"])*q
    im=kb(im0,q,z*punch,z*punch,fx,fy,fx,fy).convert("RGBA")
    if sc.get("sepia"):
        g=ImageOps.colorize(im.convert("L"),"#241a10","#f2e3c2").convert("RGBA")
        im=Image.blend(im,g,sc["sepia"])
        im=ImageEnhance.Contrast(im).enhance(2.0)
    else:
        im=ImageEnhance.Contrast(im).enhance(1.2)
    im=dim(im,sc.get("dim",40))
    im=caption(im,I,t)
    im=credit(im,sc.get("credit"))
    a=1.0                     # no fade from black: frame one at 0.0s is the picture
    arr=np.asarray(im.convert("RGB"))
    if a<1: arr=(arr*a).astype(np.uint8)
    enc.stdin.write(arr.tobytes())
enc.stdin.close(); enc.wait()
print("base",I,"ok",dur)
