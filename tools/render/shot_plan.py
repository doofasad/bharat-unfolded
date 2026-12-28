"""The shot rules the owner set on 28 Dec 2026, and the checks that keep a render honest to them.

His words, from the trend scan:
  - Beat 1, 0 to 2 seconds, shows the cause object in motion: a hand, a mould, a pump handle, a
    melting bar. No map, no landmark, no portrait, no title card.
  - The cause object stays on screen through every beat until the reveal. If a line has no object,
    the director invents the shot from the story rather than falling back to stock scenery.
  - The absurd number goes on the object itself, in the beat where the line says it, not in a
    corner card.

The photographs arrive from the photo pass with a filename, a Commons page and a licence, and no
subject tags, so the object is matched against those two strings. That is a weaker signal than a
tagged sheet and it is said here rather than hidden: a photo called "atal_tunnel.jpg" is the tunnel,
a photo called "rohtang_pass_sign.jpg" is a sign near it, and the check can tell the difference only
because the words are in the name.

  python3 tools/render/shot_plan.py --selftest
  python3 tools/render/shot_plan.py episodes/03-atal-tunnel
"""
import json
import os
import re
import sys

# What a first beat may never be: a map, a landmark from far off, a portrait, a title card. These
# are the shapes that made the old openings slides.
FORBIDDEN_FIRST = re.compile(r"\b(map|location|locator|globe|satellite|aerial|panorama|skyline|"
                             r"portrait|headshot|statue|bust|logo|emblem|seal|coat.of.arms|"
                             r"signboard|plaque|inaugurat\w*|ribbon|ceremony|title|poster)\b", re.I)
# A photograph of a person is a portrait when the name says so; the gate on people is elsewhere.
PERSON = re.compile(r"\b(man|woman|men|women|portrait|minister|chief.minister|president|pm|"
                    r"officer|worker|engineer|scientist|doctor|nurse|child|children|people)\b", re.I)
STOP = {"the", "a", "an", "of", "and", "in", "on", "at", "to", "for", "he", "she", "they", "his",
        "her", "their", "it", "its", "was", "were", "is", "had", "has", "with", "from", "by",
        "until", "when", "then", "that", "this", "into", "out", "up", "down", "over", "under"}


def cause_object(hook, seed=None):
    """The thing the first beat has to show, taken from the hook line the writer wrote.

    The hook is "a person and a small physical act with the consequence withheld", so the object is
    the noun the act is done to: the longest content word in the line that is not the person. When
    the seed names one explicitly, that wins, because a seed knows its own subject.
    """
    if seed:
        for key in ("cause_object", "object", "subject_object"):
            if seed.get(key):
                return str(seed[key]).strip()
    words = [w.strip(".,;:!?\"'") for w in re.split(r"\s+", hook or "")]
    # Latin only: an older Hindi script has no object this check can match against an English
    # filename, and pretending otherwise would pick a Devanagari word and fail every beat.
    content = [w for w in words if w and w.lower() not in STOP and len(w) > 2 and w.isascii()]
    if content:
        return max(content, key=len)
    # fall back to the title the episode already carries: its last content word is the subject
    for key in ("title_main", "title"):
        t = str((seed or {}).get(key) or "")
        t = re.sub(r"\s*\|.*$", "", t)
        tw = [w.strip(".,;:!?") for w in t.split()]
        tw = [w for w in tw if w and w.lower() not in STOP and len(w) > 2 and w.isascii()]
        if tw:
            return tw[-1]
    return ""


def _haystack(photo):
    """What a photograph says about itself: its subject tag first, then the file and page names.

    The tag is the one the photo pass wrote when it found the file (or the backfill took from the
    Commons page title). A tagged row is the signal this check wants; the names are the fallback for
    a sheet written before the tag existed.
    """
    return ("%s %s %s" % (photo.get("subject") or "", photo.get("file") or "",
                          photo.get("page") or "")).replace("_", " ").lower()


def matches(photo, obj):
    if not obj:
        return False
    stem = obj.lower()
    return stem in _haystack(photo) or (len(stem) > 4 and stem[:5] in _haystack(photo))


def first_beat_problem(photo, obj):
    """Why this photograph cannot open the episode, or "" when it can."""
    if not photo:
        return "no photograph for the first beat"
    hay = _haystack(photo)
    # a person is checked first: "engineer_portrait.jpg" is a portrait because of the person in it,
    # and the reason given to the reader should be that one
    person = PERSON.search(hay)
    if person:
        return "the first beat opens on a person (%r), not on the object" % person.group(0)
    hit = FORBIDDEN_FIRST.search(hay)
    if hit:
        return "the first beat opens on %r, which is a map, a landmark or a title card" % hit.group(0)
    if obj and not matches(photo, obj):
        return "the first beat does not show the cause object (%r)" % obj
    return ""


def order_for_object(photos, obj):
    """The photographs in the order the object rule wants them: the object first, the rest after."""
    if not photos:
        return []
    hit = [p for p in photos if matches(p, obj)]
    rest = [p for p in photos if p not in hit]
    return hit + rest


def plan(ep_dir):
    """What the rules say about this episode, from its own files."""
    meta = json.load(open(os.path.join(ep_dir, "meta.json"), encoding="utf-8"))
    script = json.load(open(os.path.join(ep_dir, "script.json"), encoding="utf-8"))
    lines = [x.get("text", "") if isinstance(x, dict) else str(x) for x in script]
    photos = [p for p in (meta.get("photos") or []) if p.get("file")]
    # a subject tag from the photo sheet, when the episode has one, beats a filename
    try:
        sheet = json.load(open(os.path.join(ep_dir, "photos_licences.json"), encoding="utf-8"))
        tags = {r.get("file"): r.get("subject") for r in sheet if r.get("file") and r.get("subject")}
        for p in photos:
            if tags.get(p.get("file")):
                p["subject"] = tags[p["file"]]
    except (OSError, ValueError):
        pass
    obj = cause_object(lines[0] if lines else "", meta)
    if obj and not any(matches(p, obj) for p in photos):
        # the hook gave nothing the photographs recognise (an older Hindi script, or a hook whose
        # object is not in any filename): take the title's word that the photo set actually shows
        title = re.sub(r"\s*\|.*$", "", str(meta.get("title") or ""))
        cands = [w.strip(".,;:!?") for w in title.split()]
        cands = [w for w in cands if w and w.lower() not in STOP and len(w) > 2 and w.isascii()]
        best = sorted(cands, key=lambda w: -sum(1 for p in photos if matches(p, w)))
        if best and any(matches(p, best[0]) for p in photos):
            obj = best[0]
    return {"object": obj, "photos": len(photos),
            "first_problem": first_beat_problem(photos[0] if photos else None, obj),
            "object_photos": [p["file"] for p in photos if matches(p, obj)]}


def selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    check("the object comes from the hook", cause_object("He pushed a melting bar into the mould") == "melting",
          cause_object("He pushed a melting bar into the mould"))
    check("a seed's own object wins",
          cause_object("He pushed a melting bar", {"cause_object": "pump handle"}) == "pump handle")
    tunnel = {"file": "atal_tunnel.jpg", "page": "File:Atal Tunnel.jpg"}
    map_ = {"file": "atal_tunnel_location_map.png", "page": "File:Map.png"}
    portrait = {"file": "engineer_portrait.jpg", "page": "File:Engineer.jpg"}
    sign = {"file": "rohtang_sign.jpg", "page": "File:Sign.jpg"}
    check("a tunnel photo opens a tunnel episode", first_beat_problem(tunnel, "tunnel") == "")
    check("a map cannot open an episode", "map" in first_beat_problem(map_, "tunnel"))
    check("a portrait cannot open an episode", "person" in first_beat_problem(portrait, "tunnel"))
    check("a photo of something else cannot open it", "cause object" in first_beat_problem(sign, "tunnel"))
    check("the object photo comes first in the order",
          order_for_object([sign, tunnel], "tunnel")[0] is tunnel)
    check("an empty list orders to nothing", order_for_object([], "x") == [])
    print("SHOT PLAN SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(plan(sys.argv[1]), ensure_ascii=False, indent=1))
