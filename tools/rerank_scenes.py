"""Re-rank and re-crop the scenes of an episode that is already planned.

The planner ranks a photograph set when it writes scenes.json. An episode planned before the
ranking existed keeps the order it was given, which is how 37 opened on a scanned print. This
rewrites scenes.json in place: the same photographs, best first, each with its paper edge cropped.
Timing, captions and audio are untouched because only the photo field of each scene changes.

Run: python3 tools/rerank_scenes.py episodes/37-brihadeeswara-temple
"""
import json
import os
import sys
import channel_locale as CL

import shot_rank


def main(d):
    scenes_path = os.path.join(d, "scenes.json")
    photo_dir = os.path.join(d, "photos")
    scenes = json.load(open(scenes_path, encoding="utf-8"))
    meta_path = os.path.join(d, "meta.json")
    meta = json.load(open(meta_path, encoding="utf-8")) if os.path.exists(meta_path) else {}
    by_file = {p["file"]: p for p in (meta.get("photos") or [])}
    used = [s["photo"] for s in scenes if s.get("photo") and not s.get("end_card")]
    if not used:
        print("no photograph scenes in", scenes_path)
        return 1

    ranked = shot_rank.analyse_set(photo_dir, used)
    # Commons' own reviewed photographs first, all else equal: a Quality or Featured image survives a
    # vertical crop far more often than an ordinary one. A preference worth eight points, not a
    # requirement, because a subject may have no reviewed photograph at all.
    try:
        lic = json.load(open(os.path.join(d, "photos_licences.json"), encoding="utf-8"))
        quality = {r["file"] for r in lic if r.get("quality")}
    except (OSError, ValueError):
        quality = set()
    if quality:
        for r in ranked:
            if r["file"] in quality:
                r["score"] = r.get("score", 0) + 8
        ranked.sort(key=lambda r: r.get("score", 0), reverse=True)
    for r in ranked:
        print("%-58s %5.1f %-6s %s" % (r["file"][:58], r["score"],
                                       "ok" if r["usable"] else "REJECT", "; ".join(r.get("why") or [])))
    usable = [r for r in ranked if r["usable"]]
    if not usable:
        print("nothing usable; scenes.json left alone")
        return 1
    crop = {r["file"]: r["crop"] for r in usable}
    order = [r["file"] for r in usable]

    pos = 0
    for s in scenes:
        if not s.get("photo") or s.get("end_card"):
            continue
        s["photo"] = order[pos % len(order)]
        pos += 1
        # The credit travels with the picture. Swapping the photo and leaving the old credit line
        # names the wrong photographer, which the quality gate refuses and rightly so.
        src = by_file.get(s["photo"])
        if src:
            s["credit"] = "%s%s (%s)" % (CL.CREDIT_PREFIX, src.get("author", ""), src.get("licence", ""))
        c = crop.get(s["photo"])
        if c:
            s["crop"] = c
        else:
            s.pop("crop", None)
    json.dump(scenes, open(scenes_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(scenes_path, "a", encoding="utf-8").write("\n")
    print("rewrote", scenes_path, "first photo:", scenes[0]["photo"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
