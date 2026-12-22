"""Which language the channel speaks, in one place.

The owner's decision on 20 December 2026 was English only: "Make it English", then "No hindi at
all". Every part of the pipeline that has a language in it - the voice, the writer's brief, the
gates, the reviewer, the caption font and size, the credit prefix - reads it from here, so going
back to Hindi is one file, not a hunt through the tools.

content/LOCALE holds one word, "en" or "hi". BU_LANG overrides it for a single run.
"""
import os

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
    return "hi"   # every episode published before 20 Dec 2026 was Hindi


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
SHAPE = {
    "hi": {"lines_ask": (8, 9), "lines": (6, 12), "chars_ask": (600, 720), "chars": (480, 880),
           "seconds": (30, 55), "target_seconds": 45, "hook_max": 60, "line_max": 120,
           "line_min": 40, "question_hook": True},
    "en": {"lines_ask": (8, 9), "lines": (6, 12), "chars_ask": (600, 720), "chars": (480, 880),
           "seconds": (30, 55), "target_seconds": 45, "hook_max": 90, "line_max": 120,
           "line_min": 40, "question_hook": True},
}[LANG]

CREDIT_PREFIX = "Photo: " if EN else "फ़ोटो: "
