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
# chars: measured, not chosen. Two episodes with known durations ran at 15.8 and 16.2 characters per
# second of finished video, so the 45 to 60 second band is about 720 to 950 characters. The old
# 450-750 band passed scripts that voiced to 28 to 34 seconds.
# lines_ask: what the writer is asked for. lines: what the validator accepts, which is a range in
# English because the owner wants the story told freely there, not fitted to a form.
# question_hook: whether line 1 may be a question. The brief wants the opening to be a question or
# something already wrong, and one reviser instruction used to forbid exactly that.
SHAPE = {
    "hi": {"lines_ask": 9, "lines": (9, 10), "chars": (720, 950), "hook_max": 60,
           "line_max": 120, "line_min": 40, "question_hook": True},
    "en": {"lines_ask": 9, "lines": (6, 16), "chars": (720, 950), "hook_max": 90,
           "line_max": 120, "line_min": 40, "question_hook": True},
}[LANG]

CREDIT_PREFIX = "Photo: " if EN else "फ़ोटो: "
