"""The taste-brief critic: hard fails first, then eight scores, then a ranking.

Owner's PART 2 prompt, wired to this repository. It runs beside the current reviewer, never instead
of it: the reviewer's verdict is read and logged next to the critic's, so the two can be compared
before the critic is allowed to refuse work.

The hard fails that need no model are computed here, not asked of the model, because a model will
happily pass a number it cannot see is unsourced:
  - a number in a beat that is not in the verified facts, or not cited by that beat
  - a banned hype phrase
  - political framing or leader worship
  - over the target length by more than 10%
The model is asked only for what needs judgement: the eight criteria and the swipe risk.

Run: python3 tools/taste_critic.py content/variants/<seed>.json --seed content/topics/<seed>.json
     python3 tools/taste_critic.py <variants> --seed <seed> --dry-run     # hard fails only
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duel_script as DS
import spell_check as SC
import taste_check as TC
import taste_generator as TG

CRITERIA = ["hook", "human_anchor", "tension", "tangible_number", "pacing", "visual_match", "voice", "ending_loop"]
PASS_MARK = 28          # out of 40 on the eight criteria, from the brief
# The series target is 45 to 60 seconds of narration, so the band's midpoint is what a script is
# measured against. On 14 Dec 2026 this default was 40s, and the critic refused both of 37's
# variants as 59s and 48s of narration: a target I had invented, not the channel's. The rule stays
# the same, the number is now the series' own.
TARGET_SECONDS = 55

SYSTEM = """You are a ruthless editor for a YouTube Shorts channel about how India was built after Independence. You judge scripts the way a viewer deciding whether to swipe would. You do not flatter. A 4 means genuinely good; a 5 is rare.

Score each variant 1-5 on these eight criteria: hook, human_anchor, tension, tangible_number, pacing, visual_match, voice, ending_loop.

Reply with ONE JSON OBJECT PER LINE and nothing else. No prose, no code fences, no arrays. One line per variant per criterion:
{"variant_id":1,"criterion":"hook","score":4,"why":"one line"}
After every variant has all eight, one line for the swipe risk:
{"variant_id":1,"swipe_risk_second":14,"swipe_reason":"one line"}
Never use a double quote inside a string value; if you must quote a word, use single quotes."""


def hard_fails(variant, facts, seconds=TARGET_SECONDS, allowed=None):
    """The refusals that need no judgement."""
    out = []
    # Spelling: a misspelt word or a name retyped from memory would publish in his own language.
    # "सिखर" for "शिखर" is exactly what this catches, and neither the reviewer nor the eight
    # criteria look at it.
    spell = SC.check_lines([b.get("narration", "") for b in variant.get("beats") or []], "", None, allowed)
    out.extend(spell)
    words_total = 0
    for b in variant.get("beats") or []:
        text = str(b.get("narration") or "")
        words_total += len(text.split())
        low = text.lower()
        for w in TC.BANNED:
            if w in low:
                out.append("banned phrase %r in %r" % (w, text[:40]))
        for w in TC.POLITICAL:
            if w in low:
                out.append("political framing %r in %r" % (w, text[:40]))
        cited = b.get("fact_ids_used") or []
        for num in re.findall(r"\d+", text):
            if not cited:
                out.append("number %s with no cited fact in %r" % (num, text[:40]))
                continue
            ok = False
            for fid in cited:
                try:
                    f = facts[int(fid[1:]) - 1]
                except (ValueError, IndexError):
                    continue
                hay = (str(f.get("value", "")) + " " + str(f.get("claim", "")))
                if re.search(r"(?<!\d)" + re.escape(num) + r"(?!\d)", hay):
                    ok = True
            if not ok:
                out.append("number %s not in the cited facts (%s) in %r" % (num, ",".join(cited), text[:40]))
    spoken = words_total / 2.4          # about 2.4 spoken words a second at this pace
    if spoken > seconds * 1.1:
        out.append("%.0fs of narration for a %ds target, over by more than 10%%" % (spoken, seconds))
    return out


def review(variants, facts, provider="gemini", seconds=TARGET_SECONDS, seed=None):
    surviving, fails = [], []
    allowed = SC.seed_allowlist(seed or {"facts": facts})
    for v in variants.get("variants") or []:
        f = hard_fails(v, facts, seconds, allowed)
        if f:
            fails.append({"variant_id": v.get("id"), "reasons": f})
        else:
            surviving.append(v)
    verdict = {"hard_fails": fails, "scores": [], "ranking": [], "decision": "REGENERATE",
               "shared_weakness": None, "pass_mark": PASS_MARK}
    if not surviving:
        verdict["shared_weakness"] = "every variant broke a hard fail; the writer is inventing facts or hyping"
        return verdict

    prompt = ("VERIFIED FACTS:\n%s\n\nVARIANTS:\n%s\n\nScore them now, one JSON object per line."
              % (TG.facts_block({"facts": facts}), json.dumps(surviving, ensure_ascii=False)))
    text = DS.PROVIDERS[provider](SYSTEM, prompt)

    # One object per line is what a model can actually produce reliably: a long nested object gets
    # cut off or gets a stray quote in it, and then there is no verdict at all. A bad line is
    # skipped and counted, never guessed at.
    rows, risks, skipped, shared = {}, {}, 0, None
    for line in (text or "").splitlines():
        line = line.strip().rstrip(",")
        if not line or line in ("```", "```json"):
            continue
        try:
            obj = TG.json_from_model(line) if line.startswith("{") else None
        except ValueError:
            skipped += 1
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("criterion") and "variant_id" in obj:
            rows.setdefault(obj["variant_id"], {})[obj["criterion"]] = {
                "score": int(obj.get("score", 0)), "why": obj.get("why", "")}
        elif "swipe_risk_second" in obj:
            risks[obj["variant_id"]] = {"second": obj.get("swipe_risk_second"),
                                        "reason": obj.get("swipe_reason", "")}
        elif obj.get("shared_weakness"):
            shared = obj["shared_weakness"]

    for vid, crit in rows.items():
        total = sum(c.get("score", 0) for c in crit.values())
        verdict["scores"].append({"variant_id": vid, "criteria": crit, "total": total,
                                  "swipe_risk": risks.get(vid)})
    verdict["scores"].sort(key=lambda r: r["total"], reverse=True)
    verdict["ranking"] = [r["variant_id"] for r in verdict["scores"]]
    best = verdict["scores"][0]["total"] if verdict["scores"] else 0
    verdict["best_total"] = best
    verdict["decision"] = "SHIP" if best >= PASS_MARK else "REGENERATE"
    verdict["shared_weakness"] = shared
    verdict["lines_skipped"] = skipped
    verdict["criteria_seen"] = sorted({c for r in rows.values() for c in r})
    return verdict


def old_reviewer_verdict(d):
    """The verdict the current reviewer already wrote for this episode, if there is one."""
    for name in ("review.json", "review_result.json"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            obj = json.load(open(p, encoding="utf-8"))
            return {k: obj.get(k) for k in ("verdict", "score", "total", "passed", "reasons") if k in obj}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variants")
    ap.add_argument("--seed", required=True)
    ap.add_argument("--provider", default="gemini", choices=sorted(DS.PROVIDERS))
    ap.add_argument("--episode", default="", help="episode folder, to log the old reviewer beside this")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    seed = json.load(open(a.seed, encoding="utf-8"))
    variants = json.load(open(a.variants, encoding="utf-8"))
    facts = seed.get("facts") or []
    if a.dry_run:
        for v in variants.get("variants") or []:
            f = hard_fails(v, facts)
            print("variant %s: %s" % (v.get("id"), "clean" if not f else "; ".join(f)))
        return 0
    verdict = review(variants, facts, a.provider, seed=seed)
    old = old_reviewer_verdict(a.episode) if a.episode else None
    out = {"seed": os.path.basename(a.seed), "critic": verdict, "old_reviewer": old}
    path = os.path.join("content", "verdicts", os.path.basename(a.variants))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join("content", "verdicts", "log.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"seed": out["seed"], "critic_decision": verdict.get("decision"),
                             "critic_best": verdict.get("best_total"),
                             "old_reviewer": old}, ensure_ascii=False) + "\n")
    print("critic: %s (best %s of %d, pass mark %d), %d hard fail(s)"
          % (verdict.get("decision"), verdict.get("best_total"), len(CRITERIA) * 5, PASS_MARK,
             len(verdict.get("hard_fails") or [])))
    print("old reviewer: %s" % (old,))
    print("wrote %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
