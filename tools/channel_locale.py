"""Which language the channel speaks, in one place.

The owner's decision on 20 December 2026 was English only: "Make it English", then "No hindi at
all". Every part of the pipeline that has a language in it - the voice, the writer's brief, the
gates, the reviewer, the caption font and size, the credit prefix - reads it from here, so going
back to Hindi is one file, not a hunt through the tools.

content/LOCALE holds one word, "en" or "hi". BU_LANG overrides it for a single run.
"""
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PATH = os.path.join(ROOT, "content", "LOCALE")


def _read():
    env = os.environ.get("BU_LANG", "").strip().lower()
    if env in ("en", "hi"):
        return env
    try:
        with open(_PATH, encoding="utf-8") as f:
            v = f.read().strip().lower()
        if v in ("en", "hi"):
            return v
    except OSError:
        pass
    # English is the channel's language permanently from 22 Dec 2026, which reverses the 8 Dec
    # "Hindi final" call. A missing LOCALE used to fall back to Hindi, so a fresh checkout without
    # the file would have run the whole pipeline in Hindi and said nothing about it.
    return "en"


LANG = _read()
EN = LANG == "en"

# The channel voice. Hindi is the Sarvam bulbul:v3 voice the channel has used since 15 Dec 2026.
# English is bulbul:v4-flash, speaker shubh_enhi_ads at pace 1.0: the owner heard two samples on
# 20 Dec 2026 and picked this one, calling it great. Its slight Hinglish colour is a feature he
# wants, not a defect to neutralise. Changing the speaker or the pace needs a new sample in his ear
# first.
VOICE = {
    "hi": {"model": "bulbul:v3", "speaker": "shubh", "language": "hi-IN", "tempo": 0.92},
    "en": {"model": "bulbul:v4-flash", "speaker": "shubh_enhi_ads", "language": "en-IN", "tempo": 1.0},
}[LANG]

# The caption face and starting size. Devanagari Bold cannot draw English; Noto Sans Bold cannot
# draw Hindi. 96 is the English starting size because 112 shrinks to 96 anyway on a two-line card,
# and English needs more characters for the same meaning.
CAPTION = {
    "hi": {"px": 112, "fonts": ["assets/fonts/NotoSansDevanagari-Bold.ttf"]},
    "en": {"px": 96, "fonts": ["assets/fonts/NotoSans-Bold.ttf"]},
}[LANG]

# The shape of a script, in one place. The writer's brief, the reviser and the validator all read
# this, so a line count or a character band cannot drift apart again. Before this, the brief asked
# for eight narration lines, the writer prompt asked for nine, one block said there was no fixed
# number, the reviser asked for 720 to 950 and then 450 to 750 on its retry, and the validator
# enforced 9 or 10 in Hindi and 6 to 16 in English. All of it is one table now.
#
# The owner set the shape on 22 Dec 2026: 45 seconds as the target, the writer asked for 8 or 9 lines
# and 600 to 720 characters, and the validator loose enough that a tight seven-line story or a ten-line
# one is not rejected.
#
# chars and seconds are the same measurement twice: two episodes with known durations ran at 15.8 and
# 16.2 characters per second of finished video, so 16 characters a second is the bridge between them.
# chars_ask is what the writer aims at; chars and seconds are what the validator accepts.
#
# The character band is now derived from the seconds band rather than written down beside it, and it
# carries margin at both ends. 480 to 880 was 30 to 55 seconds exactly at 16 characters a second,
# which put a script that passed this gate on the voice gate's own floor: on 25 Dec 2026 episode 13
# passed at 492 characters and then voiced to 29.9 s, a tenth of a second under the 30 s floor, after
# the voice, the render and the overlays had all been paid for. A floor a passing script can fall
# through is not a floor. The band uses the fastest measured rate at the lower end and the slowest at
# the upper, with 8 and 6 per cent of margin, so anything this gate accepts clears the voice gate
# whatever pace the voice turns out to have. tools/shape_selftest.py proves it, including that the old
# band would have failed it.
CPS = (15.8, 16.4)          # characters per second of finished narration, measured on two episodes
SECONDS = (30, 55)          # the owner's band, 22 Dec 2026: 45 s target, 30 to 55 accepted


def chars_band(seconds=SECONDS, cps=CPS, floor_margin=1.08, ceil_margin=0.94):
    """The character band that keeps a script inside the seconds band, with margin at both ends."""
    lo = math.ceil(seconds[0] * cps[1] * floor_margin / 10.0) * 10
    hi = math.floor(seconds[1] * cps[0] * ceil_margin / 10.0) * 10
    return int(lo), int(hi)


CHARS = chars_band()

SHAPE = {
    "hi": {"lines_ask": (8, 9), "lines": (6, 12), "chars_ask": (600, 720), "chars": CHARS,
           "seconds": SECONDS, "target_seconds": 45, "hook_max": 60, "line_max": 120,
           "line_min": 40, "question_hook": True},
    "en": {"lines_ask": (8, 9), "lines": (6, 12), "chars_ask": (600, 720), "chars": CHARS,
           "seconds": SECONDS, "target_seconds": 45, "hook_max": 90, "line_max": 120,
           "line_min": 40, "question_hook": True},
}[LANG]

# The hook rule, from the owner's read of all 13 posted episodes on 22 Dec 2026. The openings that
# held put a physical thing or a contradiction in front of the viewer in five to nine words: a bridge
# that grows out of a tree, a temple that was not built, an upside-down pyramid under the desert. The
# openings that failed labelled the project like a news headline - the longest, the first, a difficult
# challenge, the metro has started - and the title had already said it, so there was nothing left to
# find out. The did-you-know question opener is out.
# Five to nine words is an English measure. Hindi says the same thing in more words (his own good
# stepwell hook is ten), so Hindi keeps a wider count rather than being failed for its grammar.
# Owner's shape, 26 Dec 2026, taken from the build reel he approved: a paradox stated as fact in
# sentence one, no setup, ten to sixteen words, and "you see" as the turn where it fits. Ten words is
# the floor because a five-word hook was a caption, not a claim that contradicts itself.
HOOK_WORDS = (10, 16) if EN else (5, 12)
HOOK_TURN = "you see"
HOOK_FORBID = re.compile(
    r"\b(longest|biggest|largest|tallest|highest|deepest|smallest|cheapest|fastest|first|"
    r"miracle|wonder|challenge|challenging|difficult|impossible|incredible|amazing)\b"
    r"|\b(did you know|do you know|have you ever|are you aware)\b"
    r"|\b(1[89]\d\d|20\d\d)\b"
    r"|\b(sabse|sabase|pehla|pehli|chunauti|chamathkar|adbhut)\b"
    r"|सबसे|पहला|पहली|चुनौती|चमत्कार|क्या आप जानते|अजूबा",
    re.I)
HOOK_GREETING = re.compile(r"^\s*(hi|hello|hey|welcome|namaste|नमस्ते|नमस्कार)\b", re.I)
# The label shape his failed openings shared: a claim about the project rather than a thing to see.
HOOK_LABEL = re.compile(
    r"\bchanges? the (journey|trip|route|way)|will change|has started|have started|had started|"
    r"is a (project|plan|scheme|challenge)|connectivity|game.?changer\b", re.I)


# The owner's 26 Dec shape: no setup before the claim. A hook that warms the viewer up is a caption.
HOOK_SETUP = re.compile(
    r"^\s*(?:imagine|picture|think about|what if|have you ever|ever wondered|here'?s|"
    r"let me tell you|once upon|in india there|this is (?:the )?story)", re.I)


def hook_problems(line, title=""):
    """Why line 1 is not a hook, in the owner's terms. Empty when it is one."""
    bad = []
    text = (line or "").strip()
    if not text:
        return ["line 1 is empty"]
    words = [w for w in re.split(r"\s+", text) if w]
    if not HOOK_WORDS[0] <= len(words) <= HOOK_WORDS[1]:
        bad.append("line 1 is %d words; the hook is %d to %d" % (len(words), HOOK_WORDS[0], HOOK_WORDS[1]))
    setup = HOOK_SETUP.match(text)
    if setup:
        bad.append("line 1 opens on setup (%r); the paradox comes first" % setup.group(0).strip())
    hit = HOOK_FORBID.search(text)
    if hit:
        bad.append("line 1 carries %r, which labels the subject instead of showing it" % hit.group(0))
    if HOOK_GREETING.search(text):
        bad.append("line 1 opens with a greeting")
    label = HOOK_LABEL.search(text)
    if label:
        bad.append("line 1 labels the project (%r) instead of showing a thing" % label.group(0))
    if text.rstrip().endswith("?"):
        bad.append("line 1 is a question; put the image or the contradiction in front of the viewer")
    if title:
        head = title.split("|")[0]
        stop = {"the", "a", "an", "of", "and", "in", "on", "at", "to", "for", "is", "was", "its",
                "this", "that", "with", "from", "by", "how", "why"}
        tw = {w.lower().strip(".,:;!?") for w in head.split() if len(w) > 2} - stop
        lw = {w.lower().strip(".,:;!?") for w in text.split()}
        if tw and len(tw & lw) >= max(2, int(0.6 * len(tw))):
            bad.append("line 1 repeats the title (%s); the title already said it" % ", ".join(sorted(tw & lw)))
    return bad


CREDIT_PREFIX = "Photo: " if EN else "फ़ोटो: "
