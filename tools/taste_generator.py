"""The taste-brief generator: N variants as JSON, from verified facts only.

This is the owner's PART 1 prompt, wired to this repository's facts and to the schema the rest of
the pipeline can parse. It does not replace the current writer: it runs beside it and writes
variants.json, so the critic can score variants and both verdicts can be logged before anything
switches over.

Every beat carries the visual it expects, so visual_match.py can judge the two-second rule, and
fact_ids_used, so fact_check.py can trace every number to a fact.

Run: python3 tools/taste_generator.py content/topics/37-brihadeeswara-temple.json --n 3
     python3 tools/taste_generator.py <seed> --dry-run        # prompt only, no model call
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import duel_script as DS

SYSTEM = """You are the head writer of a YouTube Shorts channel about how India was built after Independence: dams, bridges, railways, ports, canals, power plants, highways, cooperatives, and the people behind them.

Return JSON only, no prose, no code fences.

What "good" means on this channel: stories of human stakes, not specifications. A viewer should finish feeling "I didn't know that, and I'll never look at this the same way." The tone is calm, specific and quietly awed. Pride comes from the facts, never from slogans.

Story rules
1. HOOK: the first line opens on the impossible, the human, or the contradiction. Never the name of the structure plus a superlative. Never "Did you know" or "Have you ever wondered".
2. ONE ANCHOR: one person, one problem, or one decision. Do not tour the whole project.
3. TENSION: at least one real cost, obstacle, failure, delay, dispute or tradeoff.
4. TANGIBLE NUMBER: pick ONE number and make it physical. Never stack more than two numbers in a row.
5. PAYOFF before 80% of the runtime.
6. ENDING: the last line reframes or answers the opening line so the video loops. No sign-off, no follow ask, no moral.
7. One idea per video.

Language rules
- Narration is Hindi, in Devanagari, as the channel speaks it. A technical noun may stay in English where the series already does that (engineering, UNESCO, granite), but the sentence around it is Hindi. On-screen text is Hindi.
- Short sentences, spoken rhythm, at most about 14 words each.
- Concrete nouns and verbs over adjectives.
- BANNED: unbelievable, mind-blowing, incredible, shocking, game-changer, "little did they know", "but that's not all", "you won't believe", "marvel of engineering", "testament to".
- No political party names, no leader worship, no us-versus-them framing. Credit engineers, workers, villagers and officials by name only if the facts name them.

Visual rules
- Every beat needs a visual that literally matches the line: a specific photograph, map, diagram, before/after or person. Name what is on screen, never "generic India" or "the project".
- No shot may hold longer than three seconds without a visible change.
- On-screen text is at most four words, and each caption must be a phrase a person could say in one breath.

NUMBERS ARE COPIED, NEVER INVENTED. A measurement, distance, height, weight or count may only appear if a verified fact states it, written exactly as the fact states it. If the facts give no number for something, write the beat without one: say it was heavy, far, or slow, and let the sourced number carry the story. On 14 Dec 2026 a variant was refused for "30-मीटर" and another for "12-मीटर", neither of which any fact carried.

Every beat must cite at least one fact id from the list, in fact_ids_used. A beat that states no fact still cites the fact it rests on. A beat that cites nothing is rejected.

Output format: a single JSON object with key "variants", an array of {{n}} objects:
{"id":1,"hook_type":"impossible|human|contradiction|before_after|stakes","anchor":"...","tension":"...",
 "tangible_number":{"raw":"...","framed_as":"...","source_fact_id":"..."},
 "beats":[{"t_start":0.0,"t_end":2.5,"narration":"...","visual":"...",
           "visual_source":"archival|map|diagram|before_after|footage|generated",
           "on_screen_text":"... or null","fact_ids_used":["f1"]}],
 "loop_note":"..."}
Make the variants meaningfully different in hook type and anchor, not reworded."""


def facts_block(seed):
    rows = []
    for i, f in enumerate(seed.get("facts") or [], 1):
        pubs = ", ".join(sorted({(s.get("publisher") or s.get("url") or "") for s in (f.get("sources") or [])}))
        rows.append("f%d: %s%s  [sources: %s]"
                    % (i, f.get("claim", ""),
                       (" = " + str(f.get("value")) + " " + (f.get("unit") or "")).rstrip() if f.get("value") else "",
                       pubs or "none"))
    return "\n".join(rows)


def user_prompt(seed, n, seconds=55, beats=8):
    return ("TOPIC: %s\nANGLE: %s\n\nVERIFIED FACTS (use ONLY these; do not add any figure, date or name not listed here):\n%s\n\n"
            "TARGET LENGTH: %d seconds (about %d words of narration).\n"
            "BEATS: exactly %d, one per spoken line, the last one closing the loop. No sign-off line.\n"
            "NUMBER OF VARIANTS: %d\n\n"
            "Write the variants now as the JSON object described."
            % (seed.get("title_main") or seed.get("title", ""), seed.get("angle", ""),
               facts_block(seed), seconds, int(seconds * 2.4), beats, n))


EXPECT_BEATS = 8         # one beat per spoken line: the ninth line of the old shape was a sign-off

BEAT_KEYS = ("t_start", "t_end", "narration", "visual", "visual_source", "on_screen_text", "fact_ids_used")


def validate(obj, facts):
    """Every rule that can be checked without a model. Returns a list of faults."""
    faults = []
    if not isinstance(obj, dict) or not isinstance(obj.get("variants"), list):
        return ["no variants array"]
    ids = {"f%d" % i for i in range(1, len(facts) + 1)}
    for v in obj["variants"]:
        vid = v.get("id", "?")
        for key in ("hook_type", "anchor", "tension", "tangible_number", "beats", "loop_note"):
            if not v.get(key):
                faults.append("variant %s: missing %s" % (vid, key))
        beats = v.get("beats") or []
        if len(beats) < 5:
            faults.append("variant %s: %d beats, too few for a 30-40s story" % (vid, len(beats)))
        if len(beats) != EXPECT_BEATS:
            faults.append("variant %s: %d beats, the plan needs %d (one per spoken line)"
                          % (vid, len(beats), EXPECT_BEATS))
        for b in beats:
            for key in BEAT_KEYS:
                if key not in b:
                    faults.append("variant %s: beat missing %s" % (vid, key))
            if not str(b.get("visual") or "").strip():
                faults.append("variant %s: empty visual on the beat %r" % (vid, str(b.get("narration"))[:40]))
            for fid in b.get("fact_ids_used") or []:
                if fid not in ids:
                    faults.append("variant %s: beat cites %s, which is not a verified fact" % (vid, fid))
            if not b.get("fact_ids_used"):
                faults.append("variant %s: beat cites no fact (%r)" % (vid, str(b.get("narration"))[:40]))
        dur = (beats[-1].get("t_end", 0) - beats[0].get("t_start", 0)) if beats else 0
        if dur and not (20 <= dur <= 70):
            faults.append("variant %s: %.0fs long" % (vid, dur))
    return faults


def json_from_model(text):
    """Read JSON out of a model reply, or say plainly that it was not JSON.

    Gemini truncated a variant list mid-object at 2,000 tokens on 14 Dec 2026, and the critic died
    with a decoder traceback instead of a verdict. Cutting to the outermost braces fixes a reply
    wrapped in prose; a truncated reply still has to be reported, never guessed at.
    """
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-z]*\n?", "", t)
        t = re.sub(r"```$", "", t).strip()
    i, j = t.find("{"), t.rfind("}")
    if i == -1 or j == -1 or j <= i:
        raise ValueError("model reply is not JSON: %r" % t[:160])
    body = t[i:j + 1]
    body = body.replace("\u201c", "'").replace("\u201d", "'").replace("\u2018", "'").replace("\u2019", "'")
    try:
        return json.loads(body)
    except ValueError:
        repaired = _close_inner_quotes(body)
        try:
            return json.loads(repaired)
        except ValueError as exc:
            raise ValueError("model reply is not valid JSON (%s); it was probably cut off: %r"
                             % (exc, body[-120:]))


def _close_inner_quotes(body):
    """Turn a quote mark that sits inside a string value into a single quote.

    A model writing "the word "shocking" is banned" produces an object no parser will read. A quote
    inside a string is an inner one when the next non-space character is not a delimiter, so those
    become single quotes and the outer quotes are left alone.
    """
    out, in_str, i = [], False, 0
    while i < len(body):
        ch = body[i]
        if ch == '"':
            if not in_str:
                in_str = True
                out.append(ch)
            else:
                j = i + 1
                while j < len(body) and body[j] in " \t\n\r":
                    j += 1
                nxt = body[j] if j < len(body) else ""
                if nxt in ",:}]" or nxt == "":
                    in_str = False
                    out.append(ch)
                else:
                    out.append("'")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def generate(seed, n, provider="groq", beats=8):
    call = DS.PROVIDERS[provider]
    text = call(SYSTEM.replace("{{n}}", str(n)), user_prompt(seed, n, beats=beats))
    return json_from_model(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seed")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--provider", default="groq", choices=sorted(DS.PROVIDERS))
    ap.add_argument("--out", default="")
    ap.add_argument("--beats", type=int, default=8, help="one beat per spoken line")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    seed = json.load(open(a.seed, encoding="utf-8"))
    if a.dry_run:
        print(SYSTEM.replace("{{n}}", str(a.n)))
        print("---")
        print(user_prompt(seed, a.n, beats=a.beats))
        return 0
    obj = generate(seed, a.n, a.provider, beats=a.beats)
    faults = validate(obj, seed.get("facts") or [])
    out = a.out or os.path.join("content", "variants", os.path.basename(a.seed))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(obj, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s (%d variants)" % (out, len(obj.get("variants") or [])))
    for f in faults:
        print("FAULT " + f)
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
