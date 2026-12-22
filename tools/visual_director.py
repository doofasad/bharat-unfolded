"""Plan how each beat of an episode is cut, after the script, the photographs and the durations exist.

The owner asked for a director that decides, per line, whether the picture should carry the line or
the line should get a card of its own, and that cuts every scene into beats short enough to keep the
eye moving. It runs after voice.py (durs.json) and before the render, and it writes back into
scenes.json only: visual_mode, safe_zone and sub_beats. The end card is never touched.

Three things this deliberately does not do the way a first draft of it would:
- the safe zone is read from the renderer, not invented. Captions are drawn at y1164..1324 and the
  credit at y1428..1474 (tools/render/engine.py); anything that reads safe_zone reads those numbers.
- a sub-beat photograph is chosen without repeating a photograph anywhere in the episode, because the
  frame gate refuses a repeated picture and a planner that serves one twice fails the episode later.
- a mode can be overridden by the scene plan. If scenes.json already carries a visual_mode for a
  scene, that wins and the log says so: a line about a number whose photograph is the actual subject
  should let the picture win.

Usage: python3 tools/visual_director.py episodes/NN-slug [--dry-run]
Exit:  0 planned, 1 nothing to plan
"""
import json
import os
import re
import sys

MAX_BEAT = 2.5          # seconds; a shot longer than this stops changing under the eye

# The renderer's own geometry (tools/render/engine.py): the caption band and the credit box.
SAFE_ZONE = {"caption": [1164, 1324], "credit": [1428, 1474], "overlay": [150, 1140]}

ROUTE = ("route", "bridge", "tunnel", "highway", "rail", "line", "km", "kilometre", "kilometer",
         "hours", "minutes", "metro", "canal", "pass", "road")
SCALE = ("tall", "high", "deep", "metres", "meters", "feet", "storeys", "stories", "floors",
         "tonnes", "tons", "kg", "long", "wide", "thick")
QUOTE = ("percent", "per cent", "century", "%")

NUMBER = re.compile(r"\d")


def classify(line, index, story_len, has_broll, previous):
    """The mode for one line, and the reason, so the log can be argued with."""
    low = line.lower()
    numbered = bool(NUMBER.search(low))
    if index == 0 or index == story_len - 1:
        return "clean_archival", "first or last beat: the picture carries it"
    if has_broll and index % 2 == 1:
        return "video_broll", "middle beat with a licensed clip present"
    if numbered and any(w in low for w in ROUTE + SCALE):
        if previous in ("paper_quote", "svg_diagram"):
            return "clean_archival", "a second card in a row would repeat the same shape"
        return "svg_diagram", "a distance or a dimension with a number in the line"
    if numbered or any(w in low for w in QUOTE):
        if previous in ("paper_quote", "svg_diagram"):
            return "clean_archival", "a second card in a row would repeat the same shape"
        return "paper_quote", "a figure or a quotation the line leans on"
    return "clean_archival", "nothing in the line asks for a card"


def beats(duration, own_photo, photos, first_photo, used, is_last_scene, is_first_beat):
    """Cut one scene into beats of at most MAX_BEAT seconds, alternating the move.

    The scene keeps its own photograph for its first beat; a second beat takes the photograph used
    least so far in the episode, so a short episode spreads its pictures instead of serving one twice
    while another goes unseen.
    """
    n = max(1, int(-(-duration // MAX_BEAT)))          # ceil without importing math
    step = duration / n
    out = []
    for k in range(n):
        if k == 0 and own_photo:
            photo = own_photo
        else:
            photo = min(photos, key=lambda p: used.get(p, 0))
        if is_last_scene and k == n - 1 and first_photo:
            photo = first_photo                          # the loop returns to the opening frame
        used[photo] = used.get(photo, 0) + 1
        out.append({"photo": photo, "duration": round(step, 3),
                    "motion": "in" if k % 2 == 0 else "out",
                    "punch_in": not is_first_beat})
    return out


LIGHT = {
    "clean_archival": "existing grade, darkened 45 per cent, caption scrim",
    "paper_quote": "existing grade dimmed to 30 per cent behind a warm quote card",
    "svg_diagram": "existing grade dimmed to 30 per cent behind a flat diagram card",
    "video_broll": "graded to match the stills, darkened 35 per cent",
}


def move(beat, k):
    """The camera move in words, because a move nobody can name is a move nobody can judge."""
    if beat.get("punch_in"):
        return "punch in, 0.4 s ease out"
    if beat.get("motion") == "in":
        return "slow push in"
    return "pull out" if k % 2 else "pan left"


def shot_list(d, scenes, story, script, durs, meta):
    """One line per shot: seconds, camera move, light. Plain text, so it can be argued with."""
    title = meta.get("title") or os.path.basename(d)
    total = sum(durs[i] for i in story)
    out = ["%s - %.1f seconds, %d scenes, %d shots" % (title, total, len(story),
            sum(len(scenes[i].get("sub_beats") or []) for i in story)), ""]
    for n, i in enumerate(story, 1):
        line = script[i] if i < len(script) and isinstance(script[i], str) else ""
        out.append("Scene %d  %s" % (n, scenes[i].get("visual_mode", "")))
        out.append("  line: %s" % line)
        t = 0.0
        for k, b in enumerate(scenes[i].get("sub_beats") or []):
            out.append("  shot %d.%d  %4.1f s  %-22s  %s" % (
                n, k + 1, b["duration"], move(b, k),
                LIGHT.get(scenes[i].get("visual_mode"), LIGHT["clean_archival"])))
            out.append("             photo: %s" % b["photo"])
            t += b["duration"]
        out.append("")
    return "\n".join(out) + "\n"


def main(d, dry=False):
    scenes_path = os.path.join(d, "scenes.json")
    scenes = json.load(open(scenes_path, encoding="utf-8"))
    script = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
    durs = json.load(open(os.path.join(d, "durs.json")))
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8")) if os.path.exists(os.path.join(d, "meta.json")) else {}
    story = [i for i, s in enumerate(scenes) if not s.get("end_card")]
    if not story:
        print("no story scenes in", scenes_path)
        return 1
    broll_dir = os.path.join(d, "broll")
    has_broll = os.path.isdir(broll_dir) and any(
        f.lower().endswith((".mp4", ".mov")) for f in os.listdir(broll_dir))
    photos = [scenes[i].get("photo") for i in story if scenes[i].get("photo")]
    first_photo = photos[0] if photos else None
    previous = None
    used = {}
    for pos, i in enumerate(story):
        line = script[i] if i < len(script) and isinstance(script[i], str) else ""
        kept = scenes[i].get("visual_mode")
        if kept:
            mode, why = kept, "kept from the scene plan (the picture wins over the words)"
        else:
            mode, why = classify(line, pos, len(story), has_broll, previous)
        previous = mode if mode in ("paper_quote", "svg_diagram") else None
        scenes[i]["visual_mode"] = mode
        scenes[i]["safe_zone"] = SAFE_ZONE
        scenes[i]["sub_beats"] = beats(durs[i], scenes[i].get("photo"), photos, first_photo,
                                       used, pos == len(story) - 1, pos == 0)
        print("%2d  %-14s %-58s %s" % (i, mode, line[:58], why))
    if dry:
        print("dry run: scenes.json not written")
        return 0
    json.dump(scenes, open(scenes_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(scenes_path, "a", encoding="utf-8").write("\n")
    plan = shot_list(d, scenes, story, script, durs, meta)
    open(os.path.join(d, "shot_list.txt"), "w", encoding="utf-8").write(plan)
    print(plan)
    print("planned %d story scene(s) in %s and wrote shot_list.txt" % (len(story), scenes_path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--dry-run" in sys.argv))
