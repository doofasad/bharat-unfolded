#!/usr/bin/env python3
"""A ten-second cutdown of a finished episode, off the same render.

The finding this exists for, read off the channel's own pages on 29 Dec 2026: every upload over
thirty seconds has never passed 24 views, and every upload above a hundred views is ten seconds.
Same pipeline, same days. So an episode now ships twice: the full episode, and a ten to twelve
second cut with a living first frame.

Rules this file enforces:

  living first frame   the cut starts where the picture is actually moving, measured, not chosen by
                       hand. A still of a structure with a caption over it is what the full episode
                       opens on, and it is the thing that does not work at this length.
  the question first   the first spoken line of the cut is the script's own question line, not its
                       setup. A script with no question line cannot produce a cutdown, and this
                       says so rather than inventing a question the story does not ask.
  plain title          the title is the question, lower case, no series suffix and no brand.
  same words           nothing is rewritten. The cut takes the episode's own words and pictures.

Usage:
  python3 tools/render/cutdown.py <episode dir> [--picture <file>] [--dry-run]
  python3 tools/render/cutdown.py --selftest
"""
import json, os, re, subprocess, sys

MIN_S, MAX_S = 10.0, 12.0
QUESTION = re.compile(r"^(why|how|what|who|when|where|which|did|do|does|can|could|would|will|"
                      r"should|is|are|was|were|has|have|had)\b", re.I)


def lines_of(episode):
    for name in ("script.json", "script.txt"):
        path = os.path.join(episode, name)
        if not os.path.exists(path):
            continue
        raw = open(path, encoding="utf-8").read()
        if name.endswith(".json"):
            try:
                return [str(x).strip() for x in json.loads(raw) if str(x).strip()]
            except ValueError:
                pass
        return [l.strip() for l in raw.splitlines() if l.strip()]
    return []


def is_question(line):
    line = (line or "").strip()
    return bool(line) and (line.endswith("?") or bool(QUESTION.match(line)))


def question_index(lines):
    """The first line that asks something, or None."""
    for i, line in enumerate(lines):
        if is_question(line):
            return i
    return None


def starts(episode, lines):
    """Where each script line begins, from the episode's own line durations."""
    durs_path = os.path.join(episode, "durs.json")
    if not os.path.exists(durs_path):
        return None
    try:
        durs = json.load(open(durs_path, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out, t = [], 0.0
    for d in durs:
        out.append(t)
        t += float(d)
    return out if len(out) >= len(lines) else None


def motion(picture, fps=4, height=120):
    """Mean frame-to-frame change per sample, from a downscaled read of the picture."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="cd_")
    # The top 45 percent of the frame only: captions change every second and credits sit low, and a
    # caption appearing is not the picture being alive. Measuring the whole frame made the score
    # follow the text instead of the image.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", picture, "-vf",
                    "crop=iw:ih*0.45:0:0,fps=%d,scale=-2:%d" % (fps, height),
                    os.path.join(tmp, "%05d.png")], check=True)
    frames = sorted(os.listdir(tmp))
    try:
        from PIL import Image
    except ImportError:
        return None, fps, tmp
    import numpy as np
    prev, scores = None, []
    for name in frames:
        a = np.asarray(Image.open(os.path.join(tmp, name)).convert("L"), dtype=np.float32)
        scores.append(0.0 if prev is None else float(np.abs(a - prev).mean()))
        prev = a
    return scores, fps, tmp


# What makes a photograph alive rather than a picture of a structure: a person, an animal, or water.
# Aerial and diagram words mark the opposite, which is what every full episode opens on now.
ALIVE = re.compile(r"\b(person|people|man|woman|men|women|child|children|crowd|worker|workers|"
                   r"pilgrim|devotee|boat|boats|ferry|fisher|fisherman|swim|bath|bathing|"
                   r"elephant|tiger|bird|birds|fish|monkey|cattle|dog|horse|"
                   r"water|river|lake|sea|wave|waves|fall|falls|rapids|rain|flood|spray|"
                   r"smoke|fire|steam|train|running)\b", re.I)
DEAD = re.compile(r"\b(aerial|drone|map|diagram|plan|layout|signboard|plaque|logo|portrait)\b", re.I)


def scene_score(scene):
    """How alive a scene's photograph is, from what the episode itself says about it."""
    text = " ".join(str((scene or {}).get(k) or "") for k in ("photo", "description", "caption", "note"))
    text = re.sub(r"[_\-.]+", " ", text)     # a filename's underscores are word breaks
    score = 2 * len(set(m.group(0).lower() for m in ALIVE.finditer(text)))
    score -= 2 * len(set(m.group(0).lower() for m in DEAD.finditer(text)))
    return score


def alive_scene(episode, begins, lines, q):
    """The liveliest scene at or after the question line, and where it starts."""
    path = os.path.join(episode, "scenes.json")
    if not os.path.exists(path) or begins is None:
        return None, None
    try:
        scenes = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    scenes = scenes if isinstance(scenes, list) else (scenes.get("scenes") or [])
    floor = begins[q]
    best, best_at = None, None
    for i, sc in enumerate(scenes):
        if i >= len(begins):
            break
        if begins[i] < floor:
            continue
        score = scene_score(sc)
        if best is None or score > best:
            best, best_at = score, begins[i]
    if best is None or best <= 0:
        return None, None
    return best, best_at


def choose(lines, begins, scores, fps):
    """(start, duration, why). The question line first, then the liveliest window after it."""
    q = question_index(lines)
    if q is None:
        return None, None, ("no question line in this script: the first spoken line cannot be the "
                            "question, and a cutdown is not invented from words the story does not say")
    if begins is None:
        return None, None, "no line durations on this episode, so the cut cannot be placed on speech"
    start = begins[q]
    # The question line and the living first frame have to be the same moment. Sliding the cut
    # forward to reach a livelier picture would drop the question, and sliding back would open on the
    # setup, so a question line sitting on a picture of a structure is refused: the fix belongs in
    # which photograph the build puts under that line, not in the cut.
    alive, at = alive_scene(getattr(choose, "episode", None) or "", begins, lines, q)
    if alive is not None and at is not None and abs(at - start) < 0.01:
        return start, MIN_S, "the question line's own scene is alive (score %d)" % alive
    if alive is not None and at is not None:
        return None, None, ("the question line's scene is a picture of a structure; the liveliest "
                            "scene (score %d) starts at %.1fs, and moving the cut there would drop "
                            "the question. The build should put a living photograph under the "
                            "question line." % (alive, at))
    if not scores:
        return start, MIN_S, "no motion read available; cut from the question line"
    # a window of MIN_S seconds starting at the question line, then slid forward while the motion
    # in front of it is higher and the words still allow it
    span = int(MIN_S * fps)
    best, best_at = -1.0, start
    for off in range(0, int(3 * fps)):
        i = int((start + off / float(fps)) * fps)
        window = scores[i:i + span]
        if len(window) < span:
            break
        mean = sum(window) / len(window)
        if mean > best:
            best, best_at = mean, start + off / float(fps)
    return best_at, MIN_S, "motion %.2f at the question line and just after it" % best


def title_for(lines, q):
    """The question, lower case, no suffix, no brand."""
    text = lines[q].strip().rstrip("?").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:1].lower() + text[1:] if text else ""


def plan(episode, picture=None):
    choose.episode = episode
    lines = lines_of(episode)
    if not lines:
        return {"ok": False, "why": "no script in the episode folder"}
    begins = starts(episode, lines)
    scores = None
    if picture:
        scores, fps, _ = motion(picture)
    start, duration, why = choose(lines, begins, scores, 4)
    if start is None:
        return {"ok": False, "why": why, "lines": len(lines)}
    q = question_index(lines)
    title = title_for(lines, q)
    problems = []
    if not (MIN_S <= duration <= MAX_S):
        problems.append("duration %.1f is outside %g to %g seconds" % (duration, MIN_S, MAX_S))
    if title != title.lower():
        problems.append("the title is not lower case")
    if "bharat unfolded" in title or "|" in title:
        problems.append("the title carries the series suffix or the brand")
    return {"ok": not problems, "why": why, "problems": problems, "start": round(start, 2),
            "duration": duration, "question_line": q + 1, "title": title,
            "first_line": lines[q], "lines": len(lines)}


def render(episode, picture, out, start, duration):
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % start, "-t", "%.2f" % duration,
           "-i", picture, "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,"
           "crop=1080:1920,setsar=1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    return out


def selftest():
    lines = ["A dam was going up the valley.", "Why did he sit by the river and refuse to move?",
             "The water rose all the same."]
    assert question_index(lines) == 1, question_index(lines)
    assert is_question("Why did he sit by the river?"), "a question mark is a question"
    assert is_question("why did he sit"), "a bare interrogative opener is a question"
    assert not is_question("A dam was going up the valley."), "a statement is not a question"
    assert question_index(["a statement", "another statement"]) is None, "no question must be None"
    assert title_for(lines, 1) == "why did he sit by the river and refuse to move", title_for(lines, 1)
    begins = [0.0, 2.0, 6.0]
    scores = [0.1] * 8 + [5.0] * 40
    start, dur, why = choose(lines, begins, scores, 4)
    assert MIN_S <= dur <= MAX_S, dur
    assert start >= begins[1], "the cut never starts before the question line"
    missing, _, why2 = choose(["no question here"], [0.0], scores, 4)
    assert missing is None and "question" in why2, why2
    print("cutdown selftest: the cut starts at the question line, never before it, never runs "
          "past %g seconds, and a script with no question cannot make one" % MAX_S)
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if not argv:
        print(__doc__)
        return 2
    episode = argv[0].rstrip("/")
    picture = None
    if "--picture" in argv:
        picture = argv[argv.index("--picture") + 1]
    else:
        for name in ("final.mp4", "cutdown_source.mp4"):
            candidate = os.path.join(episode, name)
            if os.path.exists(candidate):
                picture = candidate
                break
    p = plan(episode, picture)
    print(json.dumps(p, indent=1))
    if not p.get("ok"):
        return 3
    if "--dry-run" in argv:
        return 0
    out = os.path.join(episode, "cutdown.mp4")
    render(episode, picture, out, p["start"], p["duration"])
    meta = dict(p, picture=picture, out=out)
    with open(os.path.join(episode, "cutdown.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print("wrote %s (%.1fs from %.2fs)" % (out, p["duration"], p["start"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
