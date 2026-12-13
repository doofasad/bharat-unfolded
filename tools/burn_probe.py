#!/usr/bin/env python3
"""What one draft actually costs, measured rather than guessed.

Calls the Gemini writer and Groq reviewer on an existing facts sheet. Provider token usage and
estimated Sarvam narration cost are separate. No voice, rendering or upload is performed.
The dispatch workflow discards its temporary usage rows rather than committing them.

Usage: python3 tools/burn_probe.py episodes/03-atal-tunnel [--per-day 5]
Env:   GROQ_API_KEY, GEMINI_API_KEY
Exit:  0 measured, 2 a call could not be made (the table says which)
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)

import draft_episode as D
import review_episode as R

USAGE = os.path.join(ROOT, "content", "usage.jsonl")

SARVAM_VOICE_PER_CHAR = 3.0 / 1000.0


def rows():
    if not os.path.exists(USAGE):
        return []
    out = []
    for line in open(USAGE, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def tokens(row):
    u = row.get("usage") or {}
    tin = u.get("prompt_tokens") or u.get("promptTokenCount") or 0
    tout = u.get("completion_tokens") or ((u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0))
    return int(tin), int(tout)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    per_day = 5
    for a in sys.argv[1:]:
        if a.startswith("--per-day="):
            per_day = int(a.split("=", 1)[1])
    if not args:
        print(__doc__)
        return 2
    folder = args[0].rstrip("/")
    meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))
    seed = dict(meta)
    seed.setdefault("facts", meta.get("facts") or [])
    seed.setdefault("title_main", meta.get("title_main") or meta.get("title", ""))
    if not seed["facts"]:
        print("no verified facts in %s/meta.json: nothing to draft from" % folder)
        return 2
    title = meta.get("title") or seed["title_main"]
    before = len(rows())
    steps, failed = [], []

    def step(name, fn):
        try:
            got = fn()
            print("done: %s" % name)
            return got
        except BaseException as e:          # a missing key raises SystemExit, not an Exception
            failed.append("%s: %s" % (name, str(e)[:200]))
            print("FAILED: %s: %s" % (name, str(e)[:200]))
            return None

    # Measure exactly the production text path, without rendering or posting.
    gem_lines = step("Gemini writer", lambda: D.ask_model(seed))
    if gem_lines:
        step("Groq reviewer", lambda: R.ask(os.environ["GROQ_API_KEY"], seed["facts"],
                                           gem_lines, title, seed.get("angle", "")))

    new = rows()[before:]
    print("\n--- calls this run ---")
    measured = {}
    for row in new:
        tin, tout = tokens(row)
        kind, model = row.get("kind"), row.get("model") or row.get("provider")
        if kind == "tts":
            print("%-18s %-14s %6d chars" % (kind, model, row.get("chars") or 0))
            continue
        print("%-18s %-14s %6d in / %6d out" % (kind, model, tin, tout))
        measured[kind + ":tokens"] = (tin, tout)

    # speech: the characters the voice will bill for, from the draft the pipeline would keep
    narr = D.narration_indices(gem_lines) if gem_lines else []
    chars = sum(len(gem_lines[i]) for i in narr)
    speech = chars * SARVAM_VOICE_PER_CHAR

    print("\n--- projected usage at %d drafts per day, one voice per day ---" % per_day)
    for kind in ("writer_chat", "reviewer_chat"):
        if kind + ":tokens" in measured:
            tin, tout = measured[kind + ":tokens"]
            print("%s: %d input and %d output tokens per day at one call per draft" %
                  (kind, tin * per_day, tout * per_day))
    print("Sarvam voice: %d narration characters, Rs %.4f per posted episode" % (chars, speech))
    print("Text is free only on each provider's free tier; this test does not verify billing tier or limits.")
    if failed:
        print("\nnot measured: " + "; ".join(failed))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
