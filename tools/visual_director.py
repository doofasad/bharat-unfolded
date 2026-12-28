#!/usr/bin/env python3
"""Visual Director: automated Shot List Maker for Bharat Unfolded.

Assigns per-beat dramatic job, visual_mode, asymmetric <=2.5s sub_beats,
Dinoctor-inspired camera moves, lighting moods, sound cues, and Chrome/GSAP
overlays (paper_quote / svg_timeline) in scenes.json.

Usage: python3 tools/visual_director.py episodes/NN [--dry-run]
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
import diagram  # noqa: E402  the diagram-card validator and renderer

MAX_HOLD = 2.5
NUM_RE = re.compile(r"\b\d[\d,.\-]*\b")
YEAR_RE = re.compile(r"\b(?:1[5-9]\d\d|20\d\d)\b")
SCALE_WORDS = ("tall", "high", "deep", "metres", "meters", "feet", "storeys", "floors", "tonnes", "tower", "above")
TENSE_WORDS = ("killed", "died", "war", "danger", "disease", "epidemic", "storm", "flood", "crisis", "never")
TURN_WORDS = ("but", "instead", "until", "on purpose", "immune", "wiped", "free", "changed", "actually")
TECH_WORDS = ("satellite", "rocket", "sensor", "radar", "metro", "tunnel", "vaccine", "space", "orbit")
DESERT_WORDS = ("desert", "rajasthan", "stepwell", "fort", "sand", "baori", "vav", "temple")


def _load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _light_for(meta, line):
    text = (meta.get("title", "") + " " + line).lower()
    if any(w in text for w in DESERT_WORDS):
        return "desert"
    if any(w in text for w in TECH_WORDS):
        return "cold_screen"
    if any(w in text for w in TENSE_WORDS):
        return "warm_lamp"
    return "neutral"


def _job_for(i, n_story, line, mode):
    low = line.lower()
    if i == 0:
        return "hook"
    if i == n_story - 1:
        return "loop_end"
    if mode in ("paper_quote", "svg_timeline"):
        return "proof"
    if any(w in low for w in TURN_WORDS) or i == n_story - 2:
        return "turn"
    if any(w in low for w in TENSE_WORDS):
        return "tension"
    return "setup"


def _split_durations(dur, job):
    """Asymmetric 70/30 split on turn beats so the reveal snaps; even <=2.5s splits otherwise."""
    if job == "turn" and dur > 2.2:
        first = round(min(MAX_HOLD, dur * 0.68), 3)
        rest = round(max(0.4, dur - first), 3)
        if rest <= MAX_HOLD:
            return [first, rest]
    n_cuts = max(1, math.ceil(dur / MAX_HOLD))
    base = round(dur / n_cuts, 3)
    durs = [base] * n_cuts
    durs[-1] = round(max(0.2, dur - base * (n_cuts - 1)), 3)
    return durs


def _camera_and_sound(i, k, n_cuts, line, job):
    low = line.lower()
    if job == "hook":
        return ("crash_zoom", "low_hit") if k == 0 else ("whip_pan_left", "whoosh")
    if job == "loop_end":
        return ("drift_out", "none") if k == n_cuts - 1 else ("push_in", "whoosh")
    if job == "turn":
        if k == n_cuts - 1:
            return ("snap_and_settle", "low_hit")
        return ("slow_creep", "music_drop")
    if job == "tension":
        return ("slow_creep" if k == 0 else "pendulum", "music_drop" if k == 0 else "none")
    if job == "proof":
        return ("push_in", "whoosh" if k == 0 else "none")
    if any(w in low for w in SCALE_WORDS):
        return ("tilt_up" if k % 2 == 0 else "tilt_down", "whoosh" if k == 0 else "none")
    if "again" in low or "three" in low:
        return ("step_zoom", "whoosh" if k == 0 else "none")
    return ("whip_pan_right" if (i + k) % 2 == 0 else "whip_pan_left", "whoosh" if k == 0 else "none")


WORD_NUMS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "hundred", "thousand", "million")


WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "twenty": 20, "thirty": 30, "fifty": 50}
_NUM = "(" + "|".join(list(WORD_NUM) + [r"\d+"]) + ")"
IN_RE = re.compile(r"\b" + _NUM + r"\s+(?:people\s+|of\s+)?(?:in|out\s+of)\s+" + _NUM + r"\b", re.I)
# A quantity the line carries can be counted on screen; that is the one insert this file can derive
# on its own. Anything else (a word's origin, a mechanism) needs the seed to say what it means, so
# it arrives as an explicit hint in meta.json "inserts" and is never guessed here.


def _derived_insert(line):
    m = IN_RE.search(line)
    if not m:
        return None
    a, b = m.group(1).lower(), m.group(2).lower()
    v = WORD_NUM.get(a, None) if not a.isdigit() else int(a)
    t = WORD_NUM.get(b, None) if not b.isdigit() else int(b)
    if not v or not t or v >= t or t > 24:
        return None
    return {"type": "unit_chart", "value": v, "total": t,
            "label": "IN %s" % b.upper() if not b.isdigit() else "IN %d" % t,
            "promote": {"text": a.upper(), "from": 1.0, "to": 2.2}}


def _mode_for(idx, total_lines, line):
    if idx == 0 or idx == total_lines - 1:
        return "clean_archival"
    low = line.lower()
    if len(YEAR_RE.findall(line)) >= 2:
        return "svg_timeline"
    if NUM_RE.search(line) or "percent" in low or "century" in low or any(re.search(r"\b%s\b" % w, low) for w in WORD_NUMS):
        return "paper_quote"
    if idx % 2 == 1:
        return "paper_cutout"
    return "clean_archival"


def _annotation_for(ep_dir, sc, line):
    """The beat's annotation block: a chip from the line's own figure, and a mark on the picture.

    His rule (27 Dec 2026): a label comes from the scene's own facts and is never invented to fill
    space, and a beat with nothing worth labelling gets a chip and no callout. So the chip is the
    figure or year the line itself states; the ring and the leader-line callout are drawn only
    when the photograph has a subject the edge search can find, and the callout carries a second
    fact only when the line states one. A beat with no figure and no anchor gets no block at all.
    """
    if sc.get("kind") == "motion":
        # a ring or a leader line on a drawn card points at nothing: the card's own labels say what
        # it is. Annotations belong on photographs.
        return None
    try:
        import annotate as A
        from PIL import Image
    except Exception:
        return None
    chip = A.label_for(line)
    photo = None
    for sb in sc.get("sub_beats") or []:
        if sb.get("photo"):
            photo = sb["photo"]
            break
    anchor = None
    if photo:
        try:
            path = os.path.join(ep_dir, "photos", photo)
            if os.path.exists(path):
                anchor = A.salient_point(Image.open(path).convert("RGB"))
        except Exception:
            anchor = None
    if not chip:
        # a mark with nothing to say is decoration, and decoration on a documentary frame is the
        # defect the annotation exists to cure: no label, no ring
        return None
    ann = {"chip": chip}
    # His rule, 28 Dec 2026: the absurd number goes on the object itself, in the beat where the line
    # says it, not in a corner card. A chip that is a figure and has an anchor to sit on goes there.
    if anchor and any(c.isdigit() for c in chip) and not A.YEAR.fullmatch(chip or ""):
        ann["chip_at_object"] = True
    if anchor:
        ann["ring"] = {"at": [round(anchor[0], 3), round(anchor[1], 3)], "r": [0.15, 0.10]}
        nums = [n.strip() for n in A.NUMBER.findall(line or "") if any(c.isdigit() for c in n)]
        second = next((n for n in nums if n != chip), "")
        if second:
            ann["callout"] = {"text": second, "at": [round(anchor[0], 3), round(anchor[1], 3)]}
    return ann or None


def plan_episode(ep_dir):
    script = _load(os.path.join(ep_dir, "script.json"), [])
    meta = _load(os.path.join(ep_dir, "meta.json"), {})
    durs = _load(os.path.join(ep_dir, "durs.json"), [])
    scenes = _load(os.path.join(ep_dir, "scenes.json"), [])
    # Only photographs that are actually in the episode folder: meta.json carries the seed's list,
    # which can name a file the fetch refused or never downloaded, and a sub-beat pointing at a file
    # that is not there stops the render on the first frame.
    on_disk = set(os.listdir(os.path.join(ep_dir, "photos"))) if os.path.isdir(os.path.join(ep_dir, "photos")) else set()
    photos = [p.get("file") for p in meta.get("photos", []) if p.get("file") and p["file"] in on_disk]
    if not photos:
        photos = [sc.get("photo") for sc in scenes if sc.get("photo") in on_disk]

    # The shot rules of 28 Dec 2026: beat 1 is the cause object, and the object stays in front of
    # the viewer until the reveal. The order is decided once, from the episode's own files.
    try:
        import shot_plan as SP_
        plan = SP_.plan(ep_dir)
        photos = [p for p in SP_.order_for_object([{"file": f, "page": ""} for f in photos],
                                                  plan.get("object") or "")]
        photos = [p["file"] for p in photos]
        print("  shot plan: object %r, %d photograph(s), first beat %s"
              % (plan.get("object"), len(photos),
                 "ok" if not plan.get("first_problem") else plan["first_problem"]))
    except Exception as _e:
        plan = {}
        print("  shot plan skipped: %s" % type(_e).__name__)

    pcfg = _load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "production_config.json"), {}) or {}
    max_hold = float(pcfg.get("max_hold_seconds", MAX_HOLD))
    allow_cutout = bool(pcfg.get("enable_paper_cutout", True))
    allow_overlays = bool(pcfg.get("enable_overlays", True))
    allow_broll = bool(pcfg.get("enable_broll", True))

    broll_dir = os.path.join(ep_dir, "broll")
    broll_files = sorted(f for f in os.listdir(broll_dir) if f.lower().endswith((".mp4", ".webm", ".mov", ".ogv"))) if (allow_broll and os.path.isdir(broll_dir)) else []
    broll_idx = 0

    story_scenes = [sc for sc in scenes if not sc.get("end_card")]
    n_story = min(len(script), len(story_scenes))
    last_mode = None
    last_photo = None
    out = []
    allow_motion = (os.environ.get("BU_MOTION_INSERTS") == "1") if "BU_MOTION_INSERTS" in os.environ \
        else bool(pcfg.get("enable_motion_inserts", False))
    hints = {}
    for h in (meta.get("inserts") or []):
        try:
            hints[int(h["line"])] = dict(h["spec"])
        except (KeyError, TypeError, ValueError):
            continue
    diagram_hints = {}
    for h in (meta.get("diagrams") or []):
        try:
            spec = dict(h["spec"])
            errs = diagram.validate(spec)
            if errs:
                print("  diagram line %s rejected: %s" % (h.get("line"), "; ".join(errs)))
                continue
            diagram_hints[int(h["line"])] = spec
        except (KeyError, TypeError, ValueError):
            continue
    inserts_used = []
    last_insert = -9

    for i in range(n_story):
        sc = dict(story_scenes[i])
        dur = float(durs[i]) if i < len(durs) else 3.0
        mode = _mode_for(i, n_story, script[i])
        if mode == "paper_cutout" and not allow_cutout:
            mode = "clean_archival"
        if mode in ("paper_quote", "svg_timeline") and not allow_overlays:
            mode = "clean_archival"
        if mode == last_mode and mode in ("paper_quote", "svg_timeline"):
            mode = "clean_archival"

        # Animated inserts (docs/STYLE.md). Off unless the switch is on; at most two per episode,
        # never on the hook or the loop-ending line, never two in a row.
        # A diagram card (docs/STYLE.md): a script line that explains a mechanism gets a drawn card
        # instead of a still with a pan. The card must pass diagram.validate() first, or the beat
        # keeps its photograph -- a diagram that cannot be made correct is worse than a photo.
        # The hybrid (owner, 28 Dec 2026): one real credited image of the actual place on the beat
        # that names it, a drawn card on the beats that explain the mechanism. The card limit is two
        # per episode for a photograph-led cut; a hybrid episode may carry more, because the cards
        # are not decoration there, they are the explanation the subject has no photographs for.
        hybrid = bool(pcfg.get("enable_hybrid_diagrams")) and bool(photos)
        card_cap = len(diagram_hints) if hybrid else 2
        if allow_motion and i != 0 and (i != n_story - 1 or hybrid) and (i - last_insert) > 1 \
                and len(inserts_used) < card_cap and i in diagram_hints:
            insert_spec = {"type": "diagram", "spec": diagram_hints[i]}
            mode = "motion_insert"
            inserts_used.append(i)
            last_insert = i
        elif allow_motion and i != 0 and i != n_story - 1 and (i - last_insert) > 1 and len(inserts_used) < card_cap:
            spec = hints.get(i) or _derived_insert(script[i])
            if spec:
                mode = "motion_insert"
                insert_spec = spec
                inserts_used.append(i)
                last_insert = i
            else:
                insert_spec = None
        else:
            insert_spec = None

        job = _job_for(i, n_story, script[i], mode)
        use_broll = (broll_files and broll_idx < len(broll_files) and job == "setup"
                     and 2 <= i <= n_story - 3 and last_mode != "video_broll")
        if use_broll:
            mode = "video_broll"
        beat_durs = _split_durations(dur, job) if max_hold == MAX_HOLD else [round(dur / max(1, math.ceil(dur / max_hold)), 3)] * max(1, math.ceil(dur / max_hold))
        n_cuts = len(beat_durs)
        sub_beats = []
        for k, cut_dur in enumerate(beat_durs):
            ph = sc.get("photo") or (photos[(i + k) % len(photos)] if photos else None)
            if k > 0 and len(photos) > 1 and ph == last_photo:
                ph = next((p for p in photos if p != last_photo), ph)
            if i == n_story - 1 and k == n_cuts - 1 and story_scenes:
                ph = story_scenes[0].get("photo") or ph
            cam, cue = _camera_and_sound(i, k, n_cuts, script[i], job)
            sb = {
                "photo": ph,
                "dur": cut_dur,
                "motion": cam,
                "light": _light_for(meta, script[i]),
                "sound_cue": cue,
                "punch": (i > 0 or k > 0),
            }
            if use_broll and k == 0:
                sb["broll"] = broll_files[broll_idx]
            sub_beats.append(sb)
            last_photo = ph
        if use_broll:
            broll_idx += 1

        if insert_spec:
            sc["kind"] = "motion"
            sc["spec"] = insert_spec
            # one promotion per episode, on the first insert only (rule 3)
            pr = insert_spec.pop("promote", None)
            if pr and len(inserts_used) == 1:
                sc["promote"] = pr
                # the insert's own count steps aside for the same window, so one thing is the hero
                insert_spec["quiet"] = [0, 1e9]   # the promoted word is the insert's only type
        sc["job"] = job
        sc["visual_mode"] = mode
        if plan.get("object"):
            sc["cause_object"] = plan["object"]
        sc["light"] = _light_for(meta, script[i])
        sc["sub_beats"] = sub_beats
        if mode == "paper_quote" and not sc.get("overlay"):
            nums = NUM_RE.findall(script[i])
            if len(nums) >= 2:
                sc["overlay"] = {
                    "type": "stat_compare",
                    "title": "By the Numbers",
                    "left": {"value": nums[0], "label": "Before"},
                    "right": {"value": nums[1], "label": "After"},
                }
            else:
                m = NUM_RE.search(script[i])
                sc["overlay"] = {
                    "type": "paper_quote",
                    "eyebrow": "Verified Record",
                    "quote": script[i],
                    "highlight": m.group(0) if m else "",
                    "source": meta.get("title", "Archive").split("|")[0].strip(),
                }
        elif mode == "svg_timeline" and not sc.get("overlay"):
            yrs = YEAR_RE.findall(script[i])
            if len(yrs) >= 2:
                sc["overlay"] = {
                    "type": "svg_timeline",
                    "title": "Timeline",
                    "stops": [{"year": y, "label": ""} for y in yrs[:3]],
                }
        # The scene dict is a copy of whatever was there before, so an annotation from an earlier
        # plan survives unless it is cleared: a beat that has become a card kept its old ring.
        sc.pop("annotation", None)
        ann = _annotation_for(ep_dir, sc, script[i])
        if ann:
            sc["annotation"] = ann
        last_mode = mode
        out.append(sc)

    for sc in scenes:
        if sc.get("end_card"):
            out.append(sc)
    return out



def shot_list(ep_dir, planned, meta):
    """One line per shot, plain text, headed by what the episode is and how long it runs.

    The owner saw a shot list maker and wants the plan in that shape: seconds, camera move and light
    per shot, readable in a message so he can argue with a shot number rather than with the output.
    """
    script = _load(os.path.join(ep_dir, "script.json"), [])
    story = [sc for sc in planned if not sc.get("end_card")]
    total = sum(sum(b.get("duration") or b.get("dur") or 0 for b in sc.get("sub_beats") or []) for sc in story)
    shots = sum(len(sc.get("sub_beats") or []) for sc in story)
    out = ["%s - %.1f seconds, %d scenes, %d shots"
           % (meta.get("title") or os.path.basename(ep_dir), total, len(story), shots), ""]
    for n, sc in enumerate(story, 1):
        line = script[n - 1] if n - 1 < len(script) and isinstance(script[n - 1], str) else ""
        out.append("Scene %d  %s  (light: %s)" % (n, sc.get("visual_mode", ""), sc.get("light", "")))
        out.append("  line: %s" % line)
        for k, b in enumerate(sc.get("sub_beats") or []):
            out.append("  shot %d.%d  %4.1f s  %-14s  %s" % (n, k + 1, b.get("duration") or b.get("dur") or 0, b["motion"],
                       "punch cut 0.2 s" if b.get("punch") else "no punch"))
            out.append("             photo: %s" % b.get("photo", ""))
        out.append("")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    ep_dir = sys.argv[1].rstrip("/")
    dry = "--dry-run" in sys.argv
    planned = plan_episode(ep_dir)
    for i, sc in enumerate(planned):
        if sc.get("end_card"):
            continue
        cams = ["%s(%s:%.1fs)" % (b["motion"], b["sound_cue"], b["dur"]) for b in sc["sub_beats"]]
        print("S%02d job=%-8s %-14s %s" % (i, sc["job"], sc["visual_mode"], cams))
    if not dry:
        with open(os.path.join(ep_dir, "scenes.json"), "w", encoding="utf-8") as f:
            json.dump(planned, f, ensure_ascii=False, indent=1)
            f.write("\n")
        meta = _load(os.path.join(ep_dir, "meta.json"), {})
        plan = shot_list(ep_dir, planned, meta)
        with open(os.path.join(ep_dir, "shot_list.txt"), "w", encoding="utf-8") as f:
            f.write(plan)
        print(plan)
    return 0


if __name__ == "__main__":
    sys.exit(main())
