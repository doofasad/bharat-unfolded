"""Attach a generated variant's beats to an episode's scene plan.

The taste brief's first rule is that every narration beat has a visual within two seconds that
matches the line. That can only be judged if the plan says what each beat expects to show. The
generator writes those descriptions; this puts them on the scenes, next to the photograph that was
actually chosen, so visual_match.py judges the real plan and a person can see the two side by side.

It changes nothing else: not the photographs, not the timing, not the captions. If the beat count
does not match the story scene count, it refuses rather than guessing which beat belongs where.

Run: python3 tools/scene_from_variant.py episodes/NN content/variants/NN.json [--variant 1]
"""
import argparse
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("variants")
    ap.add_argument("--variant", type=int, default=0, help="variant id; default the first")
    a = ap.parse_args()

    scenes_path = os.path.join(a.episode, "scenes.json")
    scenes = json.load(open(scenes_path, encoding="utf-8"))
    obj = json.load(open(a.variants, encoding="utf-8"))
    variants = obj.get("variants") or []
    if not variants:
        print("no variants in %s" % a.variants)
        return 1
    chosen = variants[0]
    if a.variant:
        chosen = next((v for v in variants if v.get("id") == a.variant), None)
        if not chosen:
            print("no variant with id %s" % a.variant)
            return 1

    story = [i for i, s in enumerate(scenes) if not s.get("end_card")]
    beats = chosen.get("beats") or []
    if len(beats) != len(story):
        print("refusing: %d beats against %d story scenes; the plan would be guessing which is which"
              % (len(beats), len(story)))
        return 1

    for pos, i in enumerate(story):
        b = beats[pos]
        scenes[i]["visual"] = b.get("visual", "")
        scenes[i]["visual_source"] = b.get("visual_source", "")
        scenes[i]["fact_ids_used"] = b.get("fact_ids_used") or []
        scenes[i]["beat_narration"] = b.get("narration", "")
    # scenes.json stays a plain list: the renderer and the planner both read it as one. The
    # variant's own metadata goes beside it, so nothing that already parses scenes.json changes.
    json.dump(scenes, open(scenes_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(scenes_path, "a", encoding="utf-8").write("\n")
    json.dump({"variant": chosen.get("id"), "hook_type": chosen.get("hook_type"),
               "anchor": chosen.get("anchor"), "tension": chosen.get("tension"),
               "loop_note": chosen.get("loop_note")},
              open(os.path.join(a.episode, "variant.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("attached variant %s to %d scenes in %s" % (chosen.get("id"), len(story), scenes_path))
    for i in story:
        print("  %-28s -> %s" % (scenes[i]["photo"][:28], str(scenes[i].get("visual"))[:70]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
