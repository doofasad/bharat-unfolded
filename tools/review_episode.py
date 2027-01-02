#!/usr/bin/env python3
"""Second-pass reviewer: reads an episode the way an editor would, before anything renders.

Two kinds of check, and a score.

Hard flags (accuracy and copyright: they hold the episode whatever the style score):
  structure         9 or 10 lines, the series closer last, hook 60 characters or less,
                    whole script 480 to 880 characters
  unsupported_number  a figure in a line that is not in the verified facts
  vague_magnitude    सौ/हज़ार/लाख/करोड़/अरब said in words with no figure behind it
  model:drift        the line changes a fact's meaning: a different verb, tense, actor or
                     date (a tunnel inaugurated on a date is not "completed" that year),
                     a number on the wrong thing
  model:unsupported  a claim no fact backs: a superlative, a name, a date, an added benefit,
                     or a premise the seed never gave (a route "closed every winter" with no
                     fact saying so)

Soft flags (wording and style only: these are what the score is made of):
  model:language     a line a Hindi narrator would not say
  model:pronunciation a name, compound word or English word the voice will garble
  mixed_language     an English grammatical phrase inside a Hindi sentence
                     ("north of Manali"); single English nouns (sensor, engineering,
                     vertical lift) are fine
  photo_repeat       the same photo used twice within three scenes

Advisory since 15 Dec 2026, on the owner's word ("could you remove some stricter checks and let them
run"): spec_sheet, no_opening, no_loop, stake_late, many_facts, static. Taste and engagement
judgements are recorded and shown, and they no longer hold an episode. What still holds one is
accuracy (a figure the facts do not carry, a claim that drifted from them) and, later in the
pipeline, imagery and rights.

Score: 100 minus the style deductions below, floored at 0. Pass at 60 or more, and only with
no hard flag: an unsupported claim or a changed meaning holds the episode whatever it scores. Since
15 Dec 2026 the score is a record, not a gate: only a fact with no source, an image licence failure or
a banned image stops a script.
A script that says a tunnel was "completed" on the date it was inaugurated, or that carries a
premise the seed never gave, is held.
  language -5 each (max 15)   pronunciation -5 each (max 10)
  mixed_language -5 each (max 10)   photo_repeat -5 each (max 10)

Writes episodes/<slug>/review.json with the score and every attempt in its history, and
appends one line per review to content/review_log.jsonl so the scores are on the record.

Usage: python3 tools/review_episode.py episodes/03-atal-tunnel
Env:   SARVAM_API_KEY      the model pass (without it the run stops with exit 2)
       REVIEW_OFFLINE=1   code checks only, for local work
Exit:  0 pass (no hard flag), 1 fail, 2 the reviewer itself could not run
"""
import channel_locale as _CL  # noqa: E402  - the channel's language, needed by code_checks
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import draft_episode as de  # the closer and the writer's own limits, kept in one place

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
LOG = os.path.join(ROOT, "content", "review_log.jsonl")
PASS_SCORE = 60
NUM = re.compile(r"\d+(?:[.,]\d+)?")
LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z'\u2019\-]*(?:\s+[A-Za-z][A-Za-z'\u2019\-]*)*")
FUNCTION_WORDS = {
    "of", "the", "and", "in", "from", "to", "at", "near", "with", "by", "on", "for",
    "is", "was", "were", "are", "which", "that", "as", "into", "under", "above", "between",
}
MAGNITUDE = ("सौ", "हज़ार", "हजार", "लाख", "करोड़", "अरब")
# Owner's decision, 15 Dec 2026: he asked for the video to complete and post, and the review gate's
# style and nitpick checks were removed at his request - that is when the style bar stopped gating,
# not a later pipeline choice. The earlier line of 10 Dec 2026, "not strict 100% but 80% is fine", is
# superseded by it. Exactly three things stop a script now - a fact with no source behind
# it, an image licence failure, a banned image. The first is all that these four flag kinds test: a
# number with no fact behind it, a magnitude said in words with no figure, a claim the facts do not
# carry, and a fact whose meaning the line changed. The other two are the media gates in the render
# path (fetch_photos/commons_media refuse an unlicensed or banned image), which did not move.
# Style, structure, dry, spec, off_angle, language, the hook and the arc are scored and shown, and
# cannot stop a script any more.
HARD = ("unsupported_number", "vague_magnitude", "model:drift", "model:unsupported")
# Recorded and shown, never holding. On 15 Dec 2026 the owner read a list of blocked episodes and said
# "could you remove some stricter checks and let them run": these six were what was blocking them, and
# they are judgements about taste and engagement, not about whether the video is true. The imagery and
# rights question is not loosened anywhere, and neither is a fact.
ADVISORY = ("spec_sheet", "structure", "model:no_change", "model:no_loop", "model:no_opening",
            "model:stake_late", "model:many_facts", "model:static", "model:dry", "model:off_angle",
            "model:language", "model:hook")
# A script that reads as a specification sheet is the failure this series keeps hitting: length, width,
# capacity, speed, cost, one line after another. One number inside a sentence that says what happened,
# who it affected or why it matters is fine. Two measurement-only lines cost 20 points; three, or two in
# a row, is a spec sheet and the episode is held.
SPEC_WEIGHT = (10, 30)
YEAR = re.compile(r"\b(?:1[89]\d\d|20\d\d)\b")
UNIT = re.compile(r"(?:km|kms|m|metre|metres|meter|meters|cm|mm|ft|feet|kg|kgs|tonnes?|tons?|mw|gw|kv|kmph|km/h|crore|lakh|billion|million|किमी|मीटर|किलोमीटर|करोड़|लाख|प्रतिशत|%)", re.I)
# Both languages are always in these lists. Until 22 Dec 2026 they were Devanagari only, so an
# English script was scored by a Hindi dictionary: a line carrying a number and no Hindi "meaning"
# word was read as a bare spec line and lost points for a fault it did not have.
NUMBER_WORDS = ("एक", "दो", "तीन", "चार", "पाँच", "पांच", "छह", "सात", "आठ", "नौ", "दस", "बीस",
                "तीस", "चालीस", "पचास", "साठ", "सत्तर", "अस्सी", "नब्बे", "सौ",
                "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
                "eighty", "ninety", "hundred", "thousand", "million", "billion", "half", "double")
MEANING = ("जिससे", "क्योंकि", "इसलिए", "वजह", "मदद", "सफर", "लोग", "समय", "बचत", "आसान", "मुश्किल",
           "पहले", "अब", "बाद", "कम", "ज़्यादा", "ज्यादा", "रोज़", "रोज", "साल", "सुरक्षा", "खतरा",
           "मेहनत", "बदल", "गुजर", "गुज़र", "पहुंच",
           "because", "so", "that", "instead", "helped", "help", "people", "patient", "patients",
           "man", "men", "woman", "child", "children", "soldier", "soldiers", "worker", "workers",
           "time", "times", "saved", "saves", "easier", "hard", "harder", "before", "after", "now",
           "less", "more", "every", "year", "years", "safety", "risk", "risks", "work", "worked",
           "change", "changed", "reached", "got", "gave", "gave", "still", "never", "until",
           "died", "died", "killed", "lived", "survived", "better", "worse", "enough", "nothing")
# Curiosity markers: a problem, an obstacle, a surprise, a person, a change. A script with none of
# them informs without interesting anyone, which is the other half of what he asked for.
# Both languages, for the same reason as NUMBER_WORDS and MEANING: with a Devanagari-only list every
# English script scored zero on the curiosity check and lost the 15 dry_script points for a fault it
# did not have.
STORY = ("मुश्किल", "खतरा", "समस्या", "रोक", "बाधा", "चुनौती", "हैरान", "सरप्राइज़", "अंदाज़ा",
         "पहले", "बदल", "लोग", "मज़दूर", "मजदूर", "इंजीनियर", "वजह", "मदद", "डर", "जोखिम",
         "सपना", "कोशिश", "इंतज़ार", "इंतजार", "गुस्सा", "राहत", "आसान", "भीड़", "परिवार",
         "hard", "risk", "problem", "stopped", "obstacle", "challenge", "surprised", "guess",
         "before", "changed", "people", "worker", "workers", "engineer", "engineers", "because",
         "helped", "afraid", "fear", "dream", "tried", "try", "waited", "wait", "angry", "relief",
         "easy", "crowd", "family", "families", "died", "killed", "lost", "wrong", "strange",
         "nobody", "no one", "never", "mistake", "failed", "accident", "lucky")


def spec_lines(lines):
    """Lines whose only job is to deliver a measurement."""
    out = []
    for i, line in enumerate(lines):
        if line.strip() == de.CLOSER:
            continue
        stripped = YEAR.sub(" ", line)                 # a bare date is scene setting, not a dimension
        if not NUM.search(stripped) and not any(w in line.split() for w in NUMBER_WORDS):
            continue
        if any(m in line for m in MEANING):
            continue
        rest = [w for w in re.split(r"\s+", re.sub(r"[।,.!?\"'()]", " ", stripped))
                if w and not NUM.search(w) and not UNIT.fullmatch(w) and w not in NUMBER_WORDS]
        if len(rest) <= 8:
            out.append(i)
    return out
WEIGHT = {
    "spec_line": SPEC_WEIGHT,
    "dry_script": (15, 15),
    "model:spec": (8, 24),
    "model:dry": (8, 24),
    "model:off_angle": (10, 30),
    "model:flat": (8, 24),
    "model:hook": (10, 30),
    "model:loop": (8, 24),
    "model:numbers": (6, 18),
    "model:language": (5, 15),
    "model:pronunciation": (5, 10),
    "pronunciation": (5, 10),
    "mixed_language": (5, 10),
    "photo_repeat": (5, 10),
}
SYSTEM = (
    "You are the fact-checking editor for 'Bharat Unfolded', a Hindi YouTube Short about India's "
    "big engineering projects. You get the verified facts and the narration lines. Judge every line "
    "against the facts only.\n"
    "Verdicts:\n"
    "  ok          the line says what a fact says, or adds nothing that could be wrong.\n"
    "  drift       the line changes a fact's meaning: a different verb or tense (a tunnel inaugurated "
    "on a date is not 'completed' that year), a different actor or place, a cause or effect the fact "
    "does not claim, a number attached to the wrong thing, a date moved to another event.\n"
    "  unsupported the line claims something no fact backs: a superlative (first, longest, biggest, "
    "only), a name, a date, a place, a number written in words, an added benefit.\n"
    "  spec        the line exists only to deliver a measurement, or the script strings measurements "
    "together (length, width, capacity, speed, cost, lane counts) so it reads like a specification "
    "sheet. One number inside a sentence that says what happened, who it affected, or why it matters "
    "is fine. This is a style verdict: it does not need a contradicted fact, it needs the line to be "
    "nothing but a figure.\n"
    "  dry         the script informs but gives nobody a reason to keep watching: no problem, no "
    "obstacle, no surprise, no person affected, no change for people. A script can be accurate and "
    "still be this. Flag it once, on the line that should have carried the stakes.\n"
    "  hook        line 1 is not a hook. His rule, from his own read of the posted episodes on 22 Dec "
    "2026: line 1 shows a physical thing or a contradiction in five to nine words - a bridge that grows "
    "out of a tree, an upside-down pyramid under the desert - and the viewer stays to find out why. It "
    "fails when it labels the project like a news headline (this is the longest sea bridge, this tunnel "
    "changes the journey, this was a difficult challenge, the metro has started), when it asks what the "
    "viewer knows (did you know), when it carries a superlative, a date or a hype word (miracle, wonder, "
    "challenge), or when it says what the title already said. Flag it once, on line 1.\n"
    "  loop        the last line does not return to the opening. The video is built to loop: the final "
    "spoken line points back at the question or the contradiction in line 1, so a replay is the natural "
    "next move. A closing summary, a recap or a wrap-up tone is this verdict. Flag it on the last line.\n"
    "  numbers     more than two numbers that measure something, or a number that only reports a size "
    "where the consequence was the point. A date or a year is not a measurement and does not count. "
    "Flag it on the line that carries the extra figure.\n"
    "  off_angle   the script informs about the subject but never delivers the brief's angle: the one "
    "surprising or human thing and why a stranger should care. A script about a bridge's numbers when the "
    "angle is the villages that were cut off is off_angle. Judge this once for the whole script, on the "
    "line that should have carried the angle.\n"
    "  flat        the script tells the story but its middle lines still list what the thing has - "
    "length, capacity, speed, cost, how many of each - instead of what happened, who was there and "
    "what it cost them. Flag it once, on the first line that recites a property.\n"
    "  language    the line mixes English grammar into a Hindi sentence in a way a Hindi narrator "
    "would not say it. Single English nouns this series uses (sensor, engineering, vertical lift) "
    "are fine.\n"
    "  no_loop     the script ends somewhere else. The last spoken line must hand back to the first, "
    "so the natural next move is a replay; a closing line that recaps, sums up or lands on a new fact "
    "breaks the loop. Flag it once, on the last spoken line.\n"
    "  no_opening  the first line is a label, a title card or a neutral statement of what the thing is, "
    "rather than a question or something already wrong. Flag it once, on line 1.\n"
    "  no_change   the script does not carry a change over time. Every episode must build on one: an "
    "estimate and a later estimate, a plan and what was built, or a before and an after. For this "
    "verdict you must say, in the why field, what the before is and what the after is, in one line. "
    "If the script has no before and after, or its before and its after are the same thing, flag it "
    "once on the line that should have carried the change. This is a hard fail: a story where nothing "
    "changed is a specification sheet with a voice.\n"
    "  no_end_card a sign-off, a follow request or an outro card survives in the script: this channel "
    "ends on the story and lets the frame loop, so a closing line that addresses the viewer fails. "
    "Flag it once, on that line.\n"
    "  stake_late nobody is affected in the first two lines: no person, no loss, no consequence until "
    "later, or never. The person has to arrive before the fact. Flag it once, on line 2.\n"
    "  many_facts  the script carries more than one memorable fact. One short fact a viewer can repeat "
    "out loud is the target; two compete and neither survives. Flag it once, on the second fact.\n"
    "  static      a line the scene plan cannot illustrate with a change every couple of seconds: pure "
    "abstraction, a summary, or a sentence with nothing to show. Flag it once, on the first such line.\n"
    "  pronunciation the line will be read aloud by a Hindi text-to-speech voice: flag a name, an "
    "unusual transliteration, a long compound word, or an English word sitting inside a Hindi "
    "sentence that the voice is likely to garble. Plain Hindi words and the series' usual English "
    "nouns are fine.\n"
    "The owner's style reference is one set of ten scripts he picked out as the best of five AI sets "
    "(the Gemini set). They tell each subject as a problem that people beat: they open on the situation "
    "and name the thing a line or two later, every figure in them is proof of the difficulty or of the "
    "win rather than a property of the thing, the people doing the hard work appear in the middle "
    "lines, and the script ends on what it means for people. Judge every script against that "
    "reference: a script that recites what the thing has, with nobody in it and nothing in the way, is "
    "dry; one that has a story but spends its middle lines on properties is flat.\n"
    "Return, besides the score, ONE sentence naming the single most important thing to fix, in the "
    "imperative, addressed to the writer. One instruction it can act on beats five flags it cannot "
    "rank. If the script passes, the sentence is what would make the next one better.\n"
    "Read every line exactly as it is written, including any English words inside it: a superlative the "
    "line itself qualifies is supported when a fact says the same (सबसे लंबा समुद्री पुल, the longest sea "
    "bridge, is supported by a fact calling it India's longest sea bridge). Never flag a line for a "
    "qualifier it does say.\n"
    "A fact that says a body funded a project supports a line saying the project was funded by that body; "
    "only a claim that the body built or completed the work needs its own support.\n"
    "Check the hook (line 1) first. A hook that sets up a premise no fact gives - a road closed every "
    "winter, a town cut off for months, a problem the project solved - is unsupported, and so is a "
    "habitual 'used to' claim (रहता था, हुआ करता था, हर सर्दी, हर साल, पहले). A fact that a project "
    "shortened a route does not support a claim about what used to happen on that route.\n"
    "The brief's angle is part of the brief, not a claim to check. When the brief gives the episode its "
    "angle (a spacecraft parked where it can watch the sun without blinking), a line that says that angle "
    "in its own words is not an unsupported premise, and a metaphor that restates a fact the facts do "
    "give (a craft that never blinks, because it watches the sun without a day-night pause) is not a new "
    "claim. Flag such a line only when it adds a specific the facts do not give: a number, a date, a "
    "name, a superlative, a cause, an event, or a detail the angle itself does not carry. With no angle in "
    "the brief nothing changes: a premise nobody gave is still unsupported.\n"
    "Apply two checks, in this order. First, check claims for drift or unsupported details. Do not "
    "mark a line factually wrong just for being plain or short. Then check the whole script for style: "
    "spec, dry, off_angle, and flat are style failures even when every line is factually correct. "
    "Check the brief's angle independently of the middle: if the script delivers the angle but the "
    "middle lists properties, choose flat on the first property line, not off_angle. On that line, "
    "choose flat over spec when it is the start of the flat middle. If the middle tells a real story "
    "but it is the wrong story for the brief, choose off_angle, not flat. Do not return ok for an "
    "accurate line that should carry one of these style flags.\n"
    "These are NOT claims and must never be flagged: praise or admiration (शानदार, बेहतरीन, अद्भुत, "
    "गर्व की बात), a plainly implied consequence of a fact (a route that now takes two hours instead of "
    "five makes the journey easier), and a general statement that a thing is in a state or a region "
    "that a fact already places it in. Flag only a factual assertion the facts do not support: a number, "
    "a date, a name, a superlative (first, longest, biggest), a cause, or a premise the facts never give.\n"
    "The closing call-to-action line is series boilerplate and is not sent to you.\n"
    "Write each why as one clause that names the fault: what the line claims that the facts do not "
    "support, or which style failure it is and where it shows. It is read on a phone by the owner "
    "deciding whether the subject is salvageable, so no prefix (Rejected:, Held:, Line 3:), no "
    "instruction or advice to a person, and no second sentence.\n"
    "Reply with JSON and nothing else, no markdown:\n"
    '{"lines":[{"n":1,"verdict":"ok","why":"short reason"}],"summary":"one sentence"}'
)


def load(path, fallback=None):
    if not os.path.exists(path):
        return fallback
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def norm(text):
    return re.sub(r"[,\s]", "", str(text))


def allowed_numbers(facts, titles=()):
    allowed = set()
    for fact in facts:
        for value in (fact.get("value"), fact.get("claim"), de.source_quote(fact)):
            if value is None:
                continue
            for m in NUM.findall(str(value)):
                allowed.add(norm(m))
    for title in titles:
        for m in NUM.findall(title or ""):
            allowed.add(norm(m))
    return allowed


def sources_of(fact):
    out = []
    for s in fact.get("sources") or []:
        if isinstance(s, dict):
            out.append(s.get("publisher") or s.get("url") or "")
        else:
            out.append(str(s))
    return ", ".join(x for x in out if x)


def code_checks(lines, facts, scenes, titles, folder=""):
    flags = []

    def flag(line, kind, why):
        flags.append({"line": line, "kind": kind, "why": why})

    # A generator script is eight lines with no sign-off; the old writer's is nine or ten. The
    # marker decides which shape is required, so neither writer is measured against the other's rule.
    generator = os.path.exists(os.path.join(folder, "variant.json"))
    if generator:
        if len(lines) != de.GENERATOR_LINES:
            flag(0, "structure", "a generator script needs exactly %d lines (no sign-off), got %d"
                 % (de.GENERATOR_LINES, len(lines)))
    elif _CL.EN:
        # Owner's call, 20 Dec 2026: write it like a person telling a story, not a form. No nine-line
        # shape, no fixed rhythm. The length band below still holds the 45 to 60 second cut, and the
        # fact checks are untouched; only the count is free.
        if not 6 <= len(lines) <= 16:
            flag(0, "structure", "an English script runs 6 to 16 lines, got %d" % len(lines))
    elif not 9 <= len(lines) <= 10:
        flag(0, "structure", "needs 9 lines (10 if the closer sits alone), got %d" % len(lines))
    if lines and de.flat(lines[-1]) == de.flat(de.CLOSER):
        flag(len(lines), "no_end_card", "the script still ends on the series sign-off")
    hook_limit = 90 if _CL.EN else 60
    if lines and len(lines[0].strip()) > hook_limit:
        flag(1, "structure", "hook is %d characters, the limit is %d: %s"
             % (len(lines[0].strip()), hook_limit, lines[0].strip()))
    # The owner's six engagement rules, checked here where they can be checked without a model:
    # the opening, the closing question, and the loop that ties them together. The other three
    # (one fact, stake early, a picture every two seconds) need judgement and are in the rubric.
    spoken = de.narration_indices(lines)
    if spoken:
        first, last = lines[spoken[0]].strip(), lines[spoken[-1]].strip()
        wrong = ("बंद", "टूट", "गिर", "डूब", "खत्म", "रुक", "नहीं", "समस्या", "खतरा", "बचा", "खो")
        if _CL.EN:
            pass   # an English episode may open mid-scene, on a line of dialogue, or on a statement
        elif not first.endswith("?") and not any(w in first for w in wrong):
            flag(1, "no_opening", "line 1 is neither a question nor something already wrong: %s" % first)
        if "?" not in last:
            flag(len(lines), "no_loop", "the closing line does not return to the opening beat: %s" % last)
        else:
            def words(t):
                return {w for w in re.split(r"[\s,।.?!\"\u201c\u201d()]+", t.lower()) if len(w) >= 4}
            shared = words(first) & words(last)
            if not shared:
                flag(len(lines), "no_loop",
                     "the closing question does not hand back to the opening, so nothing loops")
    total = sum(len(x) for x in lines)
    # The band comes from channel_locale.SHAPE, which is the owner's 22 Dec shape and the same band
    # validate.py enforces. This copy said 720 to 950, a stale figure validate.py's own comment calls
    # drifted: on 24 Dec 2026 the reviewer hard-failed an eight-line English script at 491 characters
    # that the validator accepts, and the three rewrites after it were spent chasing a band the writer
    # is never given (it is asked for 600 to 720). One band, read from the one place that holds it.
    _chars_lo, _chars_hi = _CL.SHAPE["chars"]
    if not _chars_lo <= total <= _chars_hi:
        flag(0, "structure", "script is %d characters, the gate needs %d to %d"
             % (total, _chars_lo, _chars_hi))
    allowed = allowed_numbers(facts, titles)
    for i, line in enumerate(lines, 1):
        for m in NUM.findall(line):
            if norm(m) not in allowed:
                flag(i, "unsupported_number", "figure %s is not in the facts: %s" % (m, line))
        if de.magnitude_in_words(line) and not NUM.search(line):
            flag(i, "vague_magnitude", "a magnitude in words with no figure behind it: %s" % line)
        for word in line.split():
            bare = word.strip("।,.;:!?\"'()")
            if len(bare) > 18:
                flag(i, "pronunciation", "a %d-character word is hard for the voice: %s" % (len(bare), bare))
                break
        for run in LATIN_RUN.findall(line):
            words = run.split()
            if len(words) >= 2 and any(w.lower() in FUNCTION_WORDS for w in words):
                if not _CL.EN:
                    # In English every line is English, so this detector flags all of them: it cost
                    # the first English draft 10 points on 20 Dec 2026. The model's language
                    # criterion, inverted for English above, is what catches Hindi left in.
                    flag(i, "mixed_language", "English grammar inside the Hindi line (%s): %s" % (run, line))
                break
    spec = spec_lines(lines)
    if len(spec) >= 2:
        for i in spec:
            flag(i + 1, "spec_line", "this line only delivers a measurement: %s" % lines[i])
    runs = [i for i in spec if i + 1 in spec]
    if len(spec) >= 3 or runs:
        flag(0, "spec_sheet", "the script reads as a specification sheet: %d measurement-only line(s)%s"
             % (len(spec), " including a run of them" if runs else ""))
    body = [l for l in lines if l.strip() != de.CLOSER]
    if body and not any(w in l for l in body for w in STORY):
        flag(0, "dry_script", "nothing is at stake anywhere in the script: no problem, obstacle, "
                              "surprise, person or change for people")
    photos = [s.get("photo") for s in scenes if not s.get("end_card")]
    for i in range(len(photos)):
        for back in (1, 2):
            if i - back >= 0 and photos[i] and photos[i] == photos[i - back]:
                flag(i + 1, "photo_repeat", "scene %d uses %s again, %d scenes after scene %d"
                     % (i + 1, photos[i], back, i - back + 1))
                break
    return flags


def decide(flags):
    """What holds a script: a hard flag and nothing else. The score is a record, not a gate."""
    return [f for f in flags if f["kind"] in HARD]


def score_of(flags):
    """100 minus the deductions, floored at 0, plus a per-kind breakdown for the log."""
    used, parts = {}, []
    for f in flags:
        kind = f["kind"]
        if kind in HARD or kind not in WEIGHT:
            continue
        each, cap = WEIGHT[kind]
        used[kind] = used.get(kind, 0) + each
        parts.append(kind)
    deduction = sum(min(v, WEIGHT[k][1]) for k, v in used.items())
    return max(0, 100 - deduction), {k: min(v, WEIGHT[k][1]) for k, v in used.items()}


def parse_reply(text):
    body = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    i, j = body.find("{"), body.rfind("}")
    if i == -1 or j <= i:
        return None
    try:
        obj = json.loads(body[i:j + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict) or not isinstance(obj.get("lines"), list):
        return None
    return obj


def ask(key, facts, lines, title, angle=""):
    facts_text = []
    for fact in facts:
        value = fact.get("value")
        line = "- " + fact["claim"]
        if value is not None:
            line += " = %s %s" % (value, fact.get("unit", ""))
        src = sources_of(fact)
        quote = de.source_quote(fact)
        if src or quote:
            line += "  [" + src + (": " + quote if quote else "") + "]"
        facts_text.append(line.rstrip())
    # the fixed series closer is boilerplate, not a claim about the topic: never review it
    numbered = "\n".join("%d. %s" % (i, l) for i, l in enumerate(lines, 1)
                         if not (i == len(lines) and l.strip() == de.CLOSER))
    user = ("Episode: %s\n" % title)
    if angle:
        user += "Brief's angle: %s\n" % angle
    user += ("\nVerified facts:\n%s\n\nNarration lines:\n%s\n\nReview every line now."
             % ("\n".join(facts_text), numbered))
    attempts = [
        {"model": "sarvam-105b", "reasoning_effort": "none", "max_tokens": 3000},
        {"model": "gemma4", "reasoning_effort": None, "max_tokens": 3000},
    ]
    problems = []
    for attempt in attempts:
        body = {"model": attempt["model"], "temperature": 0.1, "max_tokens": attempt["max_tokens"],
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
        if attempt["reasoning_effort"]:
            body["reasoning_effort"] = attempt["reasoning_effort"]
        req = urllib.request.Request(
            "https://api.sarvam.ai/v2/chat/completions",
            data=json.dumps(body).encode(),
            headers={"api-subscription-key": key, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                payload = json.load(r)
        except urllib.error.HTTPError as e:
            problems.append("%s: HTTP %s %s" % (attempt["model"], e.code,
                                                e.read().decode("utf-8", "replace")[:300]))
            continue
        except Exception as e:
            problems.append("%s: %s" % (attempt["model"], e))
            continue
        try:
            text = payload["choices"][0]["message"].get("content")
        except (KeyError, IndexError, TypeError):
            problems.append("%s: no choices[0].message: %s" % (attempt["model"], json.dumps(payload)[:300]))
            continue
        de.log_use("reviewer_chat", attempt["model"], payload.get("usage"))
        if text:
            obj = parse_reply(text)
            if obj:
                print("reviewer: %s" % attempt["model"])
                return attempt["model"], obj
            problems.append("%s: reply was not the JSON asked for: %s" % (attempt["model"], text[:300]))
        else:
            problems.append("%s: empty content, finish_reason=%s"
                            % (attempt["model"], payload["choices"][0].get("finish_reason")))
    raise RuntimeError("; ".join(problems))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    folder = sys.argv[1].rstrip("/")
    slug = os.path.basename(folder)
    script = load(os.path.join(folder, "script.json"))
    if script is None:
        print("REVIEWER UNAVAILABLE: no script.json in %s" % folder)
        return 2
    meta = load(os.path.join(folder, "meta.json"), {}) or {}
    scenes = load(os.path.join(folder, "scenes.json"), []) or []
    facts = meta.get("facts") or []
    lines = [str(x).strip() for x in script]

    print("reviewing %s: %d lines, %d characters" % (slug, len(lines), sum(len(x) for x in lines)))
    # folder, because a generator script is eight lines and the old writer's is nine or ten, and the
    # marker that says which writer produced it lives in the episode folder. a6ad039 used a name that
    # was never a parameter, so this crashed on every review since 15:42 on 14 Dec 2026.
    flags = code_checks(lines, facts, scenes, (meta.get("title", ""),), folder)
    print("code checks: %d flag(s)" % len(flags))

    # Owner override, per episode and tied to the exact words: the owner read this script and accepted
    # it as written (Atal Tunnel, 10 Dec 2026: "i dont have any problem with script.. no changes further").
    # The override names the script hash it applies to, so it lapses the moment the words change. It
    # replaces the score threshold only; a code-check hard flag still parks the episode.
    override = load(os.path.join(folder, "review_override.json"), {}) or {}
    sha_now = hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]
    owner_ok = bool(override) and override.get("script_sha") == sha_now
    if owner_ok:
        print("OWNER OVERRIDE (%s): %s" % (override.get("accepted_at", ""), override.get("reason", "")))

    model = {"model": None, "summary": "code checks only"}
    if owner_ok:
        model = {"model": None, "summary": "owner accepted this script as written; model pass skipped"}
    elif os.environ.get("REVIEW_OFFLINE") != "1":
        key = os.environ.get("SARVAM_API_KEY")
        if not key:
            print("REVIEWER UNAVAILABLE: SARVAM_API_KEY is not set")
            return 2
        try:
            used, obj = ask(key, facts, lines, meta.get("title", ""), meta.get("angle", ""))
        except RuntimeError as e:
            print("REVIEWER UNAVAILABLE: %s" % e)
            return 2
        model = {"model": used, "summary": str(obj.get("summary", ""))[:400]}
        for item in obj.get("lines") or []:
            if not isinstance(item, dict):
                continue
            verdict = str(item.get("verdict", "")).strip().lower()
            if verdict in ("", "ok"):
                continue
            n = str(item.get("n", item.get("line", ""))).strip()
            flags.append({"line": int(n) if n.isdigit() else 0,
                          "kind": "model:" + verdict,
                          "why": str(item.get("why", ""))[:300]})
    else:
        print("REVIEW_OFFLINE=1: the model pass was skipped")

    score, deductions = score_of(flags)
    hard = decide(flags)
    advisory = [f for f in flags if f["kind"] in ADVISORY]
    if advisory:
        print("advisory, recorded and not holding: " + ", ".join(sorted({f["kind"] for f in advisory})))
    suppressed = []
    if owner_ok:
        # He read this exact script and accepted it as written (03-atal-tunnel, 10 Dec 2026:
        # "i dont have any problem with script.. no changes further"). The no-specs rule starts from
        # the next episode, so a spec-only hard flag does not hold words he approved. Every accuracy
        # flag still holds it, and any rewrite changes the hash and lapses the override.
        kept = []
        for f in hard:
            if f["kind"] == "spec_sheet":
                suppressed.append(f["kind"])
                f["suppressed"] = True
            else:
                kept.append(f)
        hard = kept
        if suppressed:
            print("OWNER OVERRIDE: spec_sheet does not hold a script he accepted as written")
    # The score is recorded and shown, never gating: the owner moved style and structure out of the
    # gate on 26 Dec 2026, so a script that is factual passes whatever it scores on taste.
    passed = not hard
    verdict = "pass" if passed else "fail"
    sha = hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]
    now = datetime.datetime.now(IST).isoformat(timespec="seconds")

    path = os.path.join(folder, "review.json")
    prev = load(path, {}) or {}
    history = [h for h in (prev.get("history") or []) if isinstance(h, dict)][-5:]
    history.append({"attempt": len(history) + 1, "score": score, "verdict": verdict,
                    "deductions": deductions, "hard": [f["kind"] for f in hard],
                    "model": model, "flags": flags, "script_sha": sha, "at": now})
    write(path, {
        "episode": slug,
        "verdict": verdict,
        "score": score,
        "pass_score": PASS_SCORE,
        "attempt": len(history),
        "reviewed_at": now,
        "script_sha": sha,
        "owner_override": ({"accepted_at": override.get("accepted_at"), "reason": override.get("reason"),
                            "suppressed_hard_flags": suppressed}
                           if owner_ok else None),
        "model": model,
        "deductions": deductions,
        "flags": flags,
        "history": history,
    })
    entry = json.dumps({"at": now, "episode": slug, "attempt": len(history), "score": score,
                        "verdict": verdict, "hard": [f["kind"] for f in hard],
                        "soft": deductions, "model": model.get("model")}, ensure_ascii=False)
    if os.environ.get("REVIEW_NO_LOG") != "1":   # the selftest runs must not touch the real log
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(entry + "\n")

    def label(f):
        if f.get("suppressed"):
            return "suppressed"
        return "HARD" if f["kind"] in HARD else "soft"

    for f in flags:
        print("  %s line %s [%s] %s" % (label(f), f["line"] or "-", f["kind"], f["why"]))
    print("REVIEWER: %s, %d/100 (attempt %d, %d hard, %d soft)%s"
          % (verdict.upper(), score, len(history), len(hard), len(flags) - len(hard),
             " - a hard flag fails the script whatever the score" if hard else ""))
    if deductions:
        print("  deductions: %s" % json.dumps(deductions))
    if model.get("summary"):
        print("  model note: %s" % model["summary"])

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("\n**Reviewer attempt %d: %s, %d/100** (pass at %d)\n"
                    % (len(history), verdict.upper(), score, PASS_SCORE))
            if model.get("model"):
                f.write("model: %s. %s\n" % (model["model"], model.get("summary", "")))
            for fl in flags:
                f.write("- %s line %s, %s: %s\n" % (label(fl), fl["line"] or "-", fl["kind"], fl["why"]))
    return 0 if passed else 1



# English channel, from 20 Dec 2026. The two criteria that are about language say the opposite thing
# in English: the risk is Hindi left in or a sentence that reads as a translation, and the voice is
# an English one. Everything else in the brief is unchanged.
import channel_locale as _CL
if _CL.EN:
    SYSTEM = (SYSTEM
        .replace("a Hindi YouTube Short about India's", "an English YouTube Short about India's")
        .replace("the line mixes English grammar into a Hindi sentence in a way a Hindi narrator "
                 "would not say it. Single English nouns this series uses (sensor, engineering, vertical lift) "
                 "are fine.",
                 "the line carries a Hindi word or reads like a translation of a Hindi sentence, in a way "
                 "a person speaking English would not say it. Place and thing names in English are fine.")
        .replace("the line will be read aloud by a Hindi text-to-speech voice: flag a name, an unusual "
                 "transliteration, a long compound word, or an English word sitting inside a Hindi sentence "
                 "that the voice is likely to garble. Plain Hindi words and the series' usual English nouns "
                 "are fine.",
                 "the line will be read aloud by an English text-to-speech voice: flag a name the voice is "
                 "likely to mangle, an unusual transliteration, a word that has to be guessed at, or a "
                 "number written in a way that will be read wrong. Ordinary English is fine."))
    # The English brief is built by replacing sentences in the Hindi one, so a reworded base string
    # would silently leave the Hindi text in place and the critic would score English by Hindi rules.
    # This makes that failure loud instead of invisible.
    if "Hindi YouTube Short" in SYSTEM or "Hindi text-to-speech" in SYSTEM:
        raise SystemExit("REVIEWER BRIEF NOT ENGLISH: the Hindi SYSTEM text survived the English "
                         "rewrite, so the critic would judge an English script by Hindi rules.")


if __name__ == "__main__":
    sys.exit(main())
