"""Gate before voice generation. Usage: python tools/validate.py episodes/NN-name
Fails (exit 1) when: script is outside 450-750 characters, a fact has fewer than the needed sources,
a photo lacks author/licence/source, or music credit is missing."""
import json, sys, os
d = sys.argv[1]
script = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
bad = []
n = sum(len(x) for x in script)
print("script lines:", len(script), "characters:", n)
if not 450 <= n <= 750: bad.append(f"script length {n} outside 450-750")
for f in meta["facts"]:
    need = 2
    if len(set(f["sources"])) < need: bad.append(f"fact needs {need} sources, has {len(set(f['sources']))}: {f['claim']}")
for p in meta["photos"]:
    for k in ("author", "licence", "source"):
        if not p.get(k): bad.append(f"photo {p.get('file')} missing {k}")
if not meta.get("music", {}).get("author"): bad.append("music credit missing")
for b in bad: print("FAIL:", b)
print("OK" if not bad else "BLOCKED")
sys.exit(1 if bad else 0)
