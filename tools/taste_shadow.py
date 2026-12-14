"""One shadow pass: generate, refuse, repair once, score, and write both verdicts.

The loop the owner asked for, in one place: the generator writes variants from verified facts, the
critic refuses anything that breaks a hard fail, and a refusal is fed back to the generator once.
On 14 Dec 2026 both variants were refused for numbers no fact carried ("30 मीटर", then "500
कारीगर"), so one repair attempt is the difference between a usable loop and a writer that keeps
inventing a measurement.

A second refusal is not retried and not softened: it is reported, with the reason, which is the
same attempts-then-park rule the rest of the pipeline follows.

Run: python3 tools/taste_shadow.py content/topics/<seed>.json [--n 2] [--episode episodes/NN]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duel_script as DS
import taste_critic as C
import taste_generator as G

REPAIR = """The variants below broke these hard fails. Return the whole object again as JSON, with every one of them fixed and nothing else changed.

HARD FAILS TO FIX:
%s

Rules you must hold: a number may only appear if a verified fact states it, written as the fact states it. If the facts give no number for something, write the beat without one.

VERIFIED FACTS:
%s

VARIANTS TO FIX:
%s
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seed")
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--provider", default="groq")
    ap.add_argument("--critic_provider", default="gemini")
    ap.add_argument("--beats", type=int, default=8)
    ap.add_argument("--episode", default="")
    ap.add_argument("--score-existing", action="store_true",
                    help="score the episode's shipped script with the critic, for a like-for-like comparison")
    a = ap.parse_args()

    seed = json.load(open(a.seed, encoding="utf-8"))
    facts = seed.get("facts") or []
    slug = os.path.basename(a.seed)[:-5]

    if a.score_existing:
        # The question the owner will ask: is the bar reachable at all? Score the script that is
        # already shipped, by the same critic, and the answer stops being a matter of opinion.
        d = a.episode or os.path.join("episodes", slug)
        lines = json.load(open(os.path.join(d, "script.json"), encoding="utf-8"))
        durs = json.load(open(os.path.join(d, "durs.json")))
        scenes = json.load(open(os.path.join(d, "scenes.json"), encoding="utf-8"))
        used = [i for i, sc in enumerate(scenes) if not sc.get("end_card")]
        beats, t = [], 0.0
        for n, i in enumerate(used):
            dur = durs[i]
            beats.append({"t_start": round(t, 2), "t_end": round(t + dur, 2),
                          "narration": lines[n] if n < len(lines) else "",
                          "visual": scenes[i].get("visual") or "the photograph on screen",
                          "visual_source": "archival", "on_screen_text": None,
                          # The shipped script was written from the whole fact set, so every
                          # verified fact is citable for it. Naming one would fail it for a fact it
                          # was entitled to use, which is an artefact of the comparison, not a fault.
                          "fact_ids_used": scenes[i].get("fact_ids_used") or
                                           ["f%d" % k for k in range(1, len(facts) + 1)]})
            t += dur
        obj = {"variants": [{"id": 0, "hook_type": "as_shipped", "anchor": seed.get("angle", ""),
                             "tension": "", "tangible_number": {"raw": ""}, "beats": beats,
                             "loop_note": ""}]}
        verdict = C.review(obj, facts, a.critic_provider, seed=seed)
        out = {"seed": slug, "critic_on_shipped_script": verdict,
               "old_reviewer": C.old_reviewer_verdict(d)}
        path = os.path.join("content", "verdicts", slug + "-shipped.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("critic on the shipped script: %s (best %s of 40, bar %s), %d hard fail(s)"
              % (verdict.get("decision"), verdict.get("best_total"), verdict.get("pass_mark"),
                 len(verdict.get("hard_fails") or [])))
        for f in (verdict.get("hard_fails") or [])[:3]:
            print("  refused:", "; ".join(f["reasons"])[:150])
        print("old reviewer:", C.old_reviewer_verdict(d))
        return 0

    obj = G.generate(seed, a.n, a.provider, beats=a.beats)
    faults = G.validate(obj, facts)
    if faults:
        print("generator faults: %s" % "; ".join(faults[:4]))

    fails = []
    for v in obj.get("variants") or []:
        f = C.hard_fails(v, facts)
        if f:
            fails.append("variant %s: %s" % (v.get("id"), "; ".join(f)))
    if fails:
        print("critic refused, repairing once: %s" % "; ".join(fails)[:300])
        text = DS.PROVIDERS[a.provider](
            G.SYSTEM.replace("{{n}}", str(len(obj.get("variants") or []))),
            REPAIR % ("\n".join("- " + f for f in fails), G.facts_block(seed),
                      json.dumps(obj, ensure_ascii=False)))
        try:
            obj = G.json_from_model(text)
        except ValueError as exc:
            print("repair reply unusable: %s" % exc)
        second = []
        for v in obj.get("variants") or []:
            f = C.hard_fails(v, facts)
            if f:
                second.append("variant %s: %s" % (v.get("id"), "; ".join(f)))
        print("after repair: %s" % ("clean" if not second else "; ".join(second)[:300]))

    vpath = os.path.join("content", "variants", slug + ".json")
    os.makedirs(os.path.dirname(vpath), exist_ok=True)
    json.dump(obj, open(vpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s (%d variants)" % (vpath, len(obj.get("variants") or [])))

    verdict = C.review(obj, facts, a.critic_provider, seed=seed)
    old = C.old_reviewer_verdict(a.episode) if a.episode else None
    out = {"seed": slug, "critic": verdict, "old_reviewer": old}
    dpath = os.path.join("content", "verdicts", slug + ".json")
    os.makedirs(os.path.dirname(dpath), exist_ok=True)
    json.dump(out, open(dpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join("content", "verdicts", "log.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"seed": slug, "critic_decision": verdict.get("decision"),
                             "critic_best": verdict.get("best_total"),
                             "hard_fails": len(verdict.get("hard_fails") or []),
                             "old_reviewer": old}, ensure_ascii=False) + "\n")
    print("critic: %s (best %s, pass mark %s), %d hard fail(s)"
          % (verdict.get("decision"), verdict.get("best_total"), verdict.get("pass_mark"),
             len(verdict.get("hard_fails") or [])))
    print("old reviewer: %s" % (old,))
    return 0


if __name__ == "__main__":
    sys.exit(main())
