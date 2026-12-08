"""Stage 3b: transparent overlays. Turns scenes.json overlay specs into HTML+GSAP pages,
rendered to WebM by the hyperframes CLI (npm i hyperframes, needs Chrome).
Overlay types: bars, counters, pills, title, stamp, route, join, reveal, diagram.
Run: python3 tools/render/overlays.py episodes/NN   (writes build/ovI/ + ovI.webm)"""
import json, os, shutil, subprocess, sys
d = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FD = os.path.join(ROOT, "assets", "fonts")
S = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
D = json.load(open(os.path.join(d, "durs.json"))) + [3.0]
GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js"
CSS = """@font-face{font-family:'DevaBold';src:url('NotoSansDevanagari-Bold.ttf')}@font-face{font-family:'LatB';src:url('NotoSans-Bold.ttf')}
*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:transparent}
body{font-family:'LatB','DevaBold',sans-serif;font-weight:700}
.pill{position:absolute;left:0;right:0;margin:0 auto;width:fit-content;white-space:nowrap;border-radius:34px;padding:18px 40px;opacity:0}
.amber{background:rgba(255,170,0,.95);color:#141414}.navy{background:rgba(10,40,80,.92);color:#fff}.red{background:rgba(180,30,30,.95);color:#fff}.white{background:rgba(255,255,255,.93);color:#141414}"""
def pills(items, t0=0.4, step=1.4):
    body = "".join(f'<div id="q{k}" class="pill {it.get("style","amber")}" style="top:{it["y"]}px;font-size:{it.get("size",68)}px">{it["text"]}</div>' for k, it in enumerate(items))
    js = ";".join(f'tl.fromTo("#q{k}",{{opacity:0,x:{120 if k%2 else -120}}},{{opacity:1,x:0,duration:.45,ease:"power3.out"}},{t0+k*step})' for k in range(len(items)))
    return body, js
def build(o):
    ty = o["type"]
    if ty == "bars":
        p = o; h1 = p["h1"]; h2 = p["h2"]
        body = f'''<div id="b1" style="position:absolute;left:210px;width:260px;bottom:920px;height:0;background:#ffaa00"></div>
<div id="b2" style="position:absolute;left:610px;width:260px;bottom:920px;height:0;background:#96aabe"></div>
<div id="n1" style="position:absolute;left:160px;width:360px;text-align:center;color:#fff;font-size:100px;top:870px;opacity:0">0{p.get("unit","")}</div>
<div id="n2" style="position:absolute;left:560px;width:360px;text-align:center;color:#fff;font-size:72px;top:874px;opacity:0">{p["v2"]}{p.get("unit","")}</div>
<div id="l1" style="position:absolute;left:160px;width:360px;text-align:center;color:#fff;font-size:44px;top:1015px;opacity:0">{p["label1"]}</div>
<div id="l2" style="position:absolute;left:560px;width:360px;text-align:center;color:#fff;font-size:44px;top:1015px;opacity:0">{p["label2"]}</div>
<div id="p" class="pill amber" style="top:150px;font-size:80px">{p["pill"]}</div>'''
        js = f'''const o={{v:0}};
tl.to("#b1",{{height:{h1},duration:2.6,ease:"power3.out"}},0.1).to("#b2",{{height:{h2},duration:2.6,ease:"power3.out"}},0.1);
tl.to(o,{{v:{p["v1"]},duration:2.6,ease:"power3.out",onUpdate(){{document.getElementById("n1").textContent=Math.round(o.v).toLocaleString("en-US")+"{p.get("unit","")}"}}}},0.1);
tl.to("#n1",{{opacity:1,duration:.3}},0.1).to("#n1",{{y:-{h1},duration:2.6,ease:"power3.out"}},0.1);
tl.to("#n2",{{opacity:1,duration:.3}},0.1).to("#n2",{{y:-{h2},duration:2.6,ease:"power3.out"}},0.1);
tl.to("#l1,#l2",{{opacity:1,duration:.4}},0.4);
tl.fromTo("#p",{{opacity:0,y:40,scale:.8}},{{opacity:1,y:0,scale:1,duration:.5,ease:"back.out(2)"}},2.7);'''
        return body, js
    if ty == "counters":
        body = "".join(f'<div id="c{k}" class="pill navy" style="top:{c["y"]}px;font-size:{c.get("size",74)}px">0{c.get("unit","")}  {c["label"]}</div>' for k, c in enumerate(o["items"]))
        js = "".join(f'''const v{k}={{v:0}};
tl.fromTo("#c{k}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.4}},{c["t"]});
tl.to(v{k},{{v:{c["target"]},duration:1.5,ease:"power2.out",onUpdate(){{document.getElementById("c{k}").textContent=Math.round(v{k}.v).toLocaleString("en-US")+"{c.get("unit","")}  {c["label"]}"}}}},{c["t"]});''' for k, c in enumerate(o["items"]))
        return body, js
    if ty == "pills": return pills(o["items"], o.get("t0", 0.4), o.get("step", 1.4))
    if ty == "title":
        body = f'<div id="t1" class="pill navy" style="top:150px;font-size:{o.get("size",84)}px">{o["main"]}</div>'
        js = 'tl.fromTo("#t1",{opacity:0,y:-40},{opacity:1,y:0,duration:.5,ease:"power3.out"},0);'
        if o.get("sub"):
            body += f'<div id="t2" class="pill white" style="top:400px;font-size:{o.get("sub_size",60)}px">{o["sub"]}</div>'
            js += f'tl.fromTo("#t2",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.5,ease:"power3.out"}},{o.get("sub_t",1.5)});'
        return body, js
    if ty == "stamp":
        return f'<div id="s" class="pill red" style="top:{o.get("y",260)}px;font-size:{o.get("size",120)}px;padding:20px 60px">{o["text"]}</div>', \
            'tl.fromTo("#s",{opacity:0,scale:2.2,rotate:-8},{opacity:1,scale:1,rotate:-3,duration:.45,ease:"power4.out"},0.1);'
    if ty == "route":
        stops = o["stops"]; n = len(stops); span = 740; x0 = 30; step = span // (n - 1)
        body = '<div style="position:absolute;left:140px;top:420px;width:800px;height:220px"><div id="rl" style="position:absolute;left:30px;top:48px;width:0;height:8px;background:#ffaa00;border-radius:4px"></div>'
        for k, s in enumerate(stops):
            x = x0 + k * step
            body += f'<div id="n{k}" style="position:absolute;left:{x-12+30}px;top:30px;width:44px;height:44px;border-radius:50%;background:#fff;border:8px solid #ffaa00;opacity:0"></div>'
            body += f'<div id="a{k}" style="position:absolute;left:{x-70+30}px;top:95px;width:200px;text-align:center;color:#fff;font-size:40px;opacity:0;background:rgba(0,0,0,.7);border-radius:16px">{s}</div>'
        body += "</div>"
        if o.get("title"): body += f'<div id="rt" class="pill navy" style="top:300px;font-size:52px">{o["title"]}</div>'
        js = (f'tl.fromTo("#rt",{{opacity:0,y:-30}},{{opacity:1,y:0,duration:.5}},0.3);' if o.get("title") else "")
        js += f'tl.to("#n0,#a0",{{opacity:1,duration:.3}},0.8);tl.to("#rl",{{width:{span},duration:{o.get("draw",2.6)},ease:"power1.inOut"}},1);'
        for k in range(1, n): js += f'tl.to("#n{k},#a{k}",{{opacity:1,duration:.3}},{1+o.get("draw",2.6)*k/(n-1)});'
        return body, js
    if ty == "diagram":
        parts = []
        for k, it in enumerate(o["items"]):
            if it["kind"] == "rect": parts.append(f'<div id="d{k}" style="position:absolute;left:{it["x"]}px;top:{it["y"]}px;width:{it["w"]}px;height:{it["h"]}px;background:{it.get("bg","#96aabe")};border-radius:8px;opacity:0"></div>')
            elif it["kind"] == "label": parts.append(f'<div id="d{k}" style="position:absolute;left:{it["x"]}px;top:{it["y"]}px;color:#fff;font-size:{it.get("size",44)}px;opacity:0;white-space:nowrap">{it["text"]}</div>')
            elif it["kind"] == "arrow": parts.append(f'<div id="d{k}" style="position:absolute;left:{it["x"]}px;top:{it["y"]}px;width:6px;height:0;background:#ffaa00;opacity:0"></div>')
        body = "".join(parts)
        js = "".join(f'tl.to("#d{k}",{{opacity:1,duration:.4}},{it.get("t",0.3)});' + (f'tl.to("#d{k}",{{height:{it["h"]},duration:{it.get("draw",1.2)},ease:"power2.out"}},{it.get("t",0.3)});' if it["kind"] == "arrow" else "") for k, it in enumerate(o["items"]))
        return body, js
    raise SystemExit("unknown overlay type " + ty)
os.makedirs(os.path.join(d, "build"), exist_ok=True)
made = []
for i, sc in enumerate(S):
    o = sc.get("overlay")
    if not o: continue
    body, js = build(o)
    sd = os.path.join(d, "build", f"ov{i}")
    if os.path.exists(sd): shutil.rmtree(sd)
    os.makedirs(sd)
    for f in ("NotoSansDevanagari-Bold.ttf", "NotoSans-Bold.ttf"): shutil.copy(os.path.join(FD, f), os.path.join(sd, f))
    open(os.path.join(sd, "index.html"), "w").write(f'''<!doctype html><html lang="hi"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920"><script src="{GSAP}"></script><style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D[i]:.3f}" data-width="1080" data-height="1920" style="position:relative;width:1080px;height:1920px">
{body}
</div><script>const tl=gsap.timeline({{paused:true}});{js}
window.__timelines={{"main":tl}};tl.seek(0);</script></body></html>''')
    r = subprocess.run(["npx", "--yes", "hyperframes@0.10.23", "render", ".", "-o", "out.webm", "--format", "webm", "-f", "30"], cwd=sd, capture_output=True, text=True)
    if r.returncode != 0: print(r.stdout[-500:], r.stderr[-500:]); raise SystemExit(f"hyperframes failed on scene {i}")
    shutil.move(os.path.join(sd, "out.webm"), os.path.join(d, "build", f"ov{i}.webm"))
    made.append(i)
    print("overlay", i, "ok")
json.dump(made, open(os.path.join(d, "build", "overlays.json"), "w"))
