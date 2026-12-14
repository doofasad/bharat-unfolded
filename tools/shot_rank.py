"""Rank an episode's photographs and take the paper off them.

Two separate judgements about the same fault. On 37 the opening frame was a scanned print with
its white paper borders still on it, so the photograph sat letterboxed inside a vertical frame,
and the planner put that weak image first because it took the row order.

  analyse(path)  -> score 0-100 on structure, sharpness, light and framing, plus the margins
  order(...)     -> photographs best first, each with the crop that removes a paper edge

A border is a near-uniform band on an edge of the picture: white paper, a black scan bar, or the
mat around a framed print. The crop is recorded as fractions of the picture and applied by the
renderer, so the licensed file in the repository is never rewritten. A picture whose border eats
too much of the frame to crop away is rejected instead.
"""
import os

MAX_MARGIN = 0.30          # beyond this the scan is the picture, not the subject: reject the file


def _bands(im):
    """Fractions of the picture that are paper or a scan bar on each edge: (left, top, right, bottom).

    Paper is not flat and it is not grey: a print's margin carries grain (37's measured std 24 on
    bare paper), so a variance test misses it, and a brightness test alone confuses paper with sky.
    What separates them is colour temperature. On 37 the print's margin measured R239 G227 B211,
    warm paper; the same episode's courtyard photograph has an overcast sky at R174 G191 B209, cool.
    So a band is: almost no edges, bright, and warmer than it is cool, or else a dark scan bar.
    """
    import numpy as np
    small = im.convert("RGB").resize((240, 240))
    a = np.asarray(small, dtype=np.float32)
    g = a.mean(axis=2)
    gy, gx = np.gradient(g)
    edge = (np.hypot(gx, gy) > 24).astype(np.float32)

    def blank(pg, pe, pa):
        if pe.mean() >= 0.05:
            return False
        bright = pa[:, 0].mean()
        if bright < 45:                                    # a dark scan bar
            return True
        warmth = pa[:, 0].mean() - pa[:, 2].mean()          # paper is warm, sky is cool
        return bright > 195 and warmth >= 6

    rows = [(g[i], edge[i], a[i]) for i in range(240)]
    cols = [(g[:, i], edge[:, i], a[:, i]) for i in range(240)]

    def first_content(seq, limit=120, run=6):
        """Index where content starts: the first row of a run that is not blank.

        A single odd line at the very edge of a scan (37's print has a brown scan line on row 0)
        must not hide the paper band behind it, so one stray row is not content.
        """
        for i in range(limit):
            if all(not blank(*seq[j]) for j in range(i, min(i + run, len(seq)))):
                return i
        return 0

    t = first_content(rows)
    b = first_content(list(reversed(rows)))
    l = first_content(cols)
    r = first_content(list(reversed(cols)))
    return (l / 240.0, t / 240.0, r / 240.0, b / 240.0)


def analyse(path):
    """Score one photograph. Returns score, the margins, and the crop that removes them."""
    import numpy as np
    from PIL import Image, ImageOps

    out = {"file": os.path.basename(path), "score": 0.0, "margins": [0.0, 0.0, 0.0, 0.0],
           "crop": None, "usable": True, "why": []}
    try:
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    except Exception as exc:                      # an unreadable file is not a photograph
        out.update(score=0.0, usable=False, why=["unreadable: %s" % exc])
        return out

    w, h = im.size
    if min(w, h) < 640:
        out.update(usable=False, why=["%dx%d is too small to fill a vertical frame" % (w, h)])
        return out

    g = np.asarray(im.convert("L").resize((480, 480)), dtype=np.float32)
    gy, gx = np.gradient(g)
    grad = np.hypot(gx, gy)
    sharp = float(np.clip(grad.mean() / 11.0, 0.0, 1.0))          # detail present, not mush
    structure = float(np.clip((grad > 24).mean() / 0.10, 0.0, 1.0))  # how much of the frame is built
    light = float(np.clip((g.std() / 60.0), 0.0, 1.0))            # tonal range, not a flat wash
    mean = float(g.mean())
    exposure = 1.0 if 70 <= mean <= 190 else max(0.0, 1.0 - abs(mean - 130) / 130.0)

    m = _bands(im)
    out["margins"] = [round(x, 3) for x in m]
    worst = max(m)
    if worst > MAX_MARGIN:
        out.update(usable=False, why=["a border covers %.0f%% of an edge" % (worst * 100)])
    elif worst > 0.01:
        l, t, r, b = m
        out["crop"] = [round(l, 4), round(t, 4), round(r, 4), round(b, 4)]
        out["why"].append("paper edge cropped: l%.0f%% t%.0f%% r%.0f%% b%.0f%%" % (l * 100, t * 100, r * 100, b * 100))

    score = 40 * sharp + 25 * structure + 20 * light + 15 * exposure
    # A cropped print is still a print: it loses detail and reads as an archive scan, so it ranks
    # below a clean photograph of the same subject.
    if out["crop"]:
        score *= 0.85
    out["score"] = round(score, 1)
    out["parts"] = {"sharp": round(sharp, 2), "structure": round(structure, 2),
                    "light": round(light, 2), "exposure": round(exposure, 2)}
    return out


def analyse_set(photo_dir, files):
    seen, rows = {}, []
    for f in files:
        if f in seen:
            continue
        p = os.path.join(photo_dir, f)
        seen[f] = analyse(p) if os.path.exists(p) else {"file": f, "score": 0.0, "usable": False,
                                                        "why": ["missing file"], "crop": None,
                                                        "margins": [0, 0, 0, 0]}
        rows.append(seen[f])
    rows.sort(key=lambda r: (r["usable"], r["score"]), reverse=True)
    return rows


def order(photo_dir, photos):
    """Photographs best first, each carrying its crop. Rejected files are dropped."""
    ranked = analyse_set(photo_dir, [p["file"] for p in photos])
    by_file = {p["file"]: p for p in photos}
    out = []
    for r in ranked:
        if not r["usable"]:
            continue
        p = dict(by_file[r["file"]])
        p["crop"] = r["crop"]
        p["rank_score"] = r["score"]
        out.append(p)
    return out


if __name__ == "__main__":
    import json
    import sys
    d = sys.argv[1]
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    rows = analyse_set(os.path.join(d, "photos"), [p["file"] for p in meta.get("photos", [])])
    for r in rows:
        print("%-58s %5.1f %-6s %s" % (r["file"][:58], r["score"],
                                       "ok" if r["usable"] else "REJECT", "; ".join(r.get("why") or [])))
