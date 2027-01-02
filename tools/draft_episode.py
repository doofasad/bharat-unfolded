#!/usr/bin/env python3
"""Draft one episode from a topic seed in content/topics/NN-slug.json.

The seed carries what has to stay verified: the facts (two sources from two
publishers each), the licensed Wikimedia photos, the music credit and the title.
This script asks Gemini 3.5 Flash-Lite for the nine Hindi narration lines, then refuses any
line that carries a figure the seed did not already verify, and writes
script.json, meta.json and scenes.json into episodes/<slug>/.

Usage: python3 tools/draft_episode.py content/topics/03-atal-tunnel.json
Env:   GEMINI_API_KEY              Gemini key, the first writer
       GROQ_API_KEY                the approved fallback writer, when content/writer_fallback.json approves it
       SARVAM_API_KEY              the second approved fallback, same file
       WRITER_PROVIDER             force one provider (proof runs only)
       FAKE_LINES=/tmp/lines.json  skip the model and use these lines (local tests)
"""
import datetime
import json
import os
import re
import sys
import urllib.error
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLOSER = "कल मिलते हैं Bharat Unfolded की अगली कहानी के साथ। Funda Mentality को फ़ॉलो करें।"
MUSIC = {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"}
KB = [
    {"z0": 1.00, "z1": 1.18, "fx": 0.50, "fy": 0.50, "tx": 0.50, "ty": 0.50},
    {"z0": 1.18, "z1": 1.02, "fx": 0.40, "fy": 0.50, "tx": 0.62, "ty": 0.50},
    {"z0": 1.02, "z1": 1.16, "fx": 0.62, "fy": 0.48, "tx": 0.38, "ty": 0.52},
    {"z0": 1.14, "z1": 1.02, "fx": 0.50, "fy": 0.42, "tx": 0.50, "ty": 0.56},
]
MAGNITUDE = ("सौ", "हज़ार", "हजार", "लाख", "करोड़", "अरब")
# English episodes say magnitudes in words too ("two lakh workers"); the same rule catches them.
MAGNITUDE_EN = ("hundred", "thousand", "lakh", "lakhs", "crore", "crores", "million", "billion")
# 'अरब' is also the first word of अरब सागर, the Arabian Sea, which is where half this series is built.
# A proper name is not a magnitude in words: the phrase is removed before the check. Without this,
# seed 27 (Mumbai Coastal Road) was thrown out three drafts in a row on 12 Dec 2026 for saying
# अरब सागर, and the whole 16:00 slot drafted nothing.
MAGNITUDE_PROPER = ("अरब सागर", "अरब महासागर", "अरब देश", "अरब अमीरात")
# A figure is one token, grouped thousands and decimal tail included: "2,963.66" is one number, not
# 2,963 and 66. Split, it counted twice against the two-measurement ceiling and a writer that typed it
# without the comma was refused as carrying an unverified number.
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
# A year is a date, not a measurement: the number ceiling on 22 Dec 2026 counts what a line measures
# and leaves dates out of it. Referenced by check_lines since then but never defined, which stayed
# invisible while the scripts carried their numbers in words; the first script with digits in it
# (13-sardar-sarovar-dam, 24 Dec 2026) died on the NameError instead of being checked.
YEAR = re.compile(r"\d{4}")
NO_CHANGE = "NO_SOURCED_CHANGE"
import channel_locale as CL
import gate_spec
import title_gate

# The writer's language, from content/LOCALE. The owner made the channel English on 20 Dec 2026:
# "Make it English", then "No hindi at all". The Hindi brief stays here so the path is not lost.
LANG_NAME = "English" if CL.EN else "Hindi"
LANG_SYNTAX = (
    "Plain English, the Indian English people speak: a technical noun may stay a technical noun, "
    "but not one Hindi word anywhere, and no sentence that reads like a translation."
    if CL.EN else
    "Plain Hindi syntax; a familiar technical noun is fine, but never put an English phrase such as "
    "\u201cnorth of Manali\u201d inside a Hindi sentence.")
FILLER_LINE = ("written-prose syntax and phrasing that reads like a translation" if CL.EN
               else "English syntax and Hindi that sounds translated")
SYSTEM = f"""Write a Bharat Unfolded short in {LANG_NAME}. Sound like someone telling a
friend what changed, not someone reading a translated project sheet. {LANG_SYNTAX}
Use one idea per line. Facts outrank style and the brief's angle.

THE BRIEF, IN THIS ORDER (the owner's bar: a short that is worth replaying and worth sending on)
E1. The video loops. The last spoken line hands back to the first, so replay is the natural next
move. Design the loop first: decide the question or the wrong thing the video opens on, and write
every line to arrive back at it. A script that ends anywhere else is a draft.
E2. Line 1 is a person and a small physical act, with the consequence withheld, in under eight
words. "He pushed ice until it melted" is the shape. Never a title card, never a label, never a
question about what the viewer knows, never "X is a bridge in Y", never a place or a monument as the
subject of the sentence, never "Did you know", never "In <year>, a <profession>", never "X was
invented by accident", never "The story of X". If line 1 could sit on a slide, or if the title
already said it, it is wrong.
E2b. The famous outcome is stated plainly by line 3 at the latest, and the rest of the script is
spent on the silly cause. The viewer has to know what is at stake before the cause gets interesting.
E3. Exactly one repeatable fact: short enough that a viewer can say it out loud to someone else.
If it needs two sentences to carry, it is two videos.
E4. A person, a loss or a consequence inside the first eight seconds, which is line 1 and line 2.
Choose the person before the fact, so the fact arrives as something that happened to someone and
never as a measurement. The people doing the work are not background.
E5. A visual change every two seconds. Every line has to give the scene plan at least two distinct
pictures or moves: a place, a face, a thing breaking, a before and an after. A line that cannot be
shown is a line to cut.
E6. There is no closing question and no sign-off. The question lives in the opening two seconds and
nowhere else. The last spoken line ends on the same beat the video opened on, so the final silent
frame can match the first frame exactly and the replay is seamless. Do not summarise and do not
address the viewer at the end.

HARD RULES
1. The numbered facts and their quoted source text are your only evidence. The title and
angle are editorial hints, not evidence. Do not reuse a detail from an example unless a
numbered fact for this episode actually gives it.
2. Never say or imply a cause, motive, reason or purpose unless a fact explicitly gives that
link. Two facts appearing together do not show that one caused the other. If the facts do
not say why, the script does not say why. No invented problem, season, condition, or scene,
including in the hook. No claims about safety, lives saved, time saved, money saved or an
economic benefit unless a fact explicitly states that result. Do not turn an estimate into
actual spending, an inauguration into completion, or a narrower fact into a broader claim.
3. Build around at least one verified change over time: estimate versus later estimate,
planned versus built, or before versus after. If there is no documented change, even in the
source quotes, do not draft. Reply with exactly ["{NO_CHANGE}"] so the workflow can flag the
seed instead. A date on its own is not a change over time.
   A seed that declares an ordered mechanism - the steps of how the thing works - needs no change
   over time: the owner ruled on 31 December 2026 that the channel explains a mechanism as well as a
   dated change. When the numbered facts are the steps of one, write the steps in order and do not
   answer the flag. Line 1 is then the first fact's act as it is written, with nothing added: if F1
   says "He messaged a matrimony profile", line 1 is that sentence and no more. Do not add a
   purpose, a place, a hope or a second clause to line 1 - on 2 January 2027 the writer padded a
   five-word act into twelve, fourteen and fifteen words, and every one of those was refused for
   the length the padding added.
   A fact that states two points in time and what was true at each - surveyed in one year and
   opened in another, planned for one date and finished at another, one figure and then a later
   figure - IS the documented change. Three subjects were refused on 17-20 Dec 2026 while carrying
   exactly that kind of fact (a 1920 survey against a 1998 opening, a 1961 start against a 2017
   completion). Do not answer NO_CHANGE when a fact of that shape is present: draft, and let the
   change be the spine of the script.
4. Before writing any number, identify its named fact (F1, F2, and so on). It must match
that fact's quantity, unit, event, actor and time. The numbers for a contrast may come from
two identified facts. Do not put those labels in the narration. Use digits, at most two
numbers per line, and never state the same unit or measurement twice in a line. A line
whose only job is to deliver a number is forbidden. At most one line may be built around a
measurement, and only when that measurement is the point. The whole script may carry two
figures and no more, so if the facts carry four, choose the two that are the story and tell
the other two without their numbers. A script with three measurements is refused. Don't spell out numeric magnitudes or paraphrase them to avoid these rules.
5. Line 1 is a person doing something small: one declarative sentence of three to seven words, under
{CL.SHAPE["hook_max"]} characters, naming a person and a physical act, with the outcome that act points
at arriving by line 3. Nothing warms the viewer up - no "imagine", no "did you know", no "in India there
is". The act is small, concrete and visible (sits, fasts, walks, digs, lifts, signs, refuses to move);
the line does not explain it and does not state the theme. It is not a greeting, not a question about
what the viewer knows, and not the title said again. The viewer sees a person do one small thing and
stays to find out what it cost. Add nothing to the act: no hope, no wish, no purpose, no place and no
second clause. "He messaged a matrimony profile" is line 1. "He messaged a matrimony profile, hoping
for a match" is nine words, carries a motive no fact gives, and is refused - on 2 January 2027 the
writer added a hope or a purpose to that same five-word act in eight drafts out of nine. Forbidden in line 1: the longest, the biggest, the first, the cheapest, and the words
miracle, challenge and wonder; a date; a place name as the subject of the sentence. The last spoken
line returns to the opening beat and stops there (E6): no closing question, no "follow for more", no
summary.
6. One line asks the story's question outright, and it comes by line 3: a short interrogative
sentence in the same plain register ("Why did the water keep rising?"). It is not line 1, which
stays the person and the small act, and it is not a question aimed at the viewer ("did you know",
"have you ever"). The question stands on its own with no setup in front of it, because the ten
second cut opens on that line: it is the first thing a viewer hears in the short version. It is a
question a person would ask out loud about the thing on screen, not a rhetorical one answered in the
next breath: the line after it must not answer it. A question and its answer sitting side by side
leave the cut nothing to withhold, and withholding is the whole reason a ten second cut works.
Avoid filler, {FILLER_LINE} Say each line aloud in
your head before sending it. Use {CL.SHAPE["lines_ask"][0]} or {CL.SHAPE["lines_ask"][1]} narration lines, each 70 to {CL.SHAPE["line_max"]} characters, and nothing else. Count the characters before you answer: a script under {CL.SHAPE["chars_ask"][0]} characters is refused, and seven of eight drafts in one fire were refused for being too short, at 361 to 525 characters against the floor.
Aim for {CL.SHAPE["chars_ask"][0]} to {CL.SHAPE["chars_ask"][1]} characters in total, which is about {CL.SHAPE["target_seconds"]} seconds of speech.

WORKED EXAMPLES (the channel's own episodes, in English)
Bad: The pass stayed shut under snow every winter, so they built this tunnel.
Fixed: The road across the mountain got shorter.
Why: the supplied facts did not say snow closed the pass, or why it was built. Use the verified
change instead of an invented cause or scene.
Bad: The tunnel is 9.02 km long.
Fixed: The first estimate was low, and the later one was higher.
Why: the redundant dimension adds no story. The two dated estimates are a real change.
Bad: This is India's longest sea bridge.
Fixed: A bridge grows out of a tree.
Why: the first labels the project and the title already said it. The second puts a thing the viewer
can see in front of them, which is the hook rule.
Bad: Drilling started from the South Portal, 25 km north of Manali.
Fixed: Drilling started at the south mouth of the tunnel, north of the last town.
Why: the same sourced action and place, in spoken English, without an unnecessary figure.

Before returning the script, check each hook detail, claim and figure against a named fact;
delete it if you cannot. Check there is a sourced before and after, every line is worth
saying, and the last spoken line lands. 

WORKED EXAMPLE THAT PASSES THE GATES AS THEY STAND (28 Dec 2026). Ten lines, 619 characters, line 1 a
named person doing one small thing. Copy its shape, not its words:
Snow pulled the pump handle off.
Cholera had killed people all around one street, and nobody knew why.
A doctor drew a map of where the dead had lived.
Every death clustered around one water pump, and the brewery beside it lost no men.
Seventy workmen drank beer instead of water, and stayed well.
He took the handle off that pump in the evening, and the outbreak broke.
The well under it stood a few feet from a leaking cesspit.
Nobody had heard of a germ yet, so he counted the dead instead.
Every case sat close to that one handle, and the water explained the rest.
He pulled the handle off, and the deaths around it stopped.
The last line returns to the hook on purpose: the same handle, and what it did.

AN OLDER EXAMPLE, KEPT FOR ITS SHAPE BUT NOT ITS HOOK (the milkmaid episode, 85/100 on 21 Dec 2026).
Its opening line no longer passes the hook rule and is left here only to show the register:
A milkmaid had a cowpox sore on her hand.
Everyone knew milkmaids never caught smallpox. Nobody knew why.
Smallpox was the thing to avoid. It killed three people in ten and scarred most of the rest.
A country doctor decided to find out why. He took matter from that sore.
Then he scratched it into the arm of a child. The gardener's boy, eight years old. On purpose.
Months later he exposed the boy to smallpox. Again and again. The boy never got sick.
A disease from a cow had made a child immune to the worst killer of the age.
He called it vaccination, after the Latin word for cow.
The only human disease we have ever wiped out, and it started on a milkmaid's hands.

Return only a JSON array of 8 strings, no notes,
labels or markdown, and no end card."""

# English-only additions. The rules above are the same rules; these say what they mean in English
# and replace the Hindi worked examples with English ones, because a Hindi example teaches a writer
# to write Hindi.
ENGLISH_BLOCK = """
A PERSON, NO YEARS (owner's calls, 20 Dec 2026 and 28 Dec 2026)
Line 1 may name the person the facts name, and should when the facts give a name: "Bahuguna sat by
the river and fasted" is what he asked for. Everywhere after line 1, tell the story without personal
names, place names or years: "a milkmaid", "a country doctor", "the gardener's boy". The dates and the
names stay in the facts for sourcing. A year in any line fails the build, and so does a personal name
after line 1. If a fact cannot be told without a name, tell it a different way or leave it out.

TELL IT LIKE A STORY (owner's call, 20 Dec 2026)
Write this the way a person tells a story they enjoy, not the way a form gets filled. There is no
template and no fixed shape beyond the one below. Vary the sentence length; a three-word line is allowed and
often better. You may open in the middle of the scene, on a line of dialogue if the record has one,
or on a question, and you may let the viewer work something out for themselves.
Humour is allowed and wanted, and the funny thing here is true: a country doctor scratching a
milkmaid's cowpox into a gardener's kid in 1796 to see what would happen, and it worked. Deadpan
beats jokes. A joke may never add a fact: everything you say must still come from the numbered
facts, and the whole script still has to run about 45 seconds, which is {CL.SHAPE["chars_ask"][0]} to {CL.SHAPE["chars_ask"][1]} characters: a script under that floor is refused, and every draft that came back short was refused for it.
Keep every line between 40 and 120 characters: a caption that does not fit the frame cannot be shown,
and a 140 character line is a paragraph, not a line of a story.
Captions are drawn in one font that has no curly quotes, no curly apostrophe, no em dash, no
non-breaking hyphen and no ellipsis character: write a plain apostrophe, a plain hyphen, and a quoted
word with plain ASCII quotes or no quotes at all. Write every number the way the source writes it,
commas and all.
If a fact's amount is in a unit a viewer in Chennai may not know, gloss its size in one clause the way
a person would say it - USDT is a token meant to hold a dollar each - and never convert it into
another currency yourself. A number nobody can feel is not a stake.
State the stake once and the loss once: one figure may appear in two lines at most, never three.
Do not put a question in the middle of the script that only restates what has already happened. The
turn arrives without a speed bump in front of it.
Every person, event and consequence in the script must be in a numbered fact. You may not add a
friend who warned him, a market that dipped, a later that lingered or a detail that sounds right.
Padding a script to reach the character floor with anything that is not in the facts is a refusal,
not a draft: eight honest lines that fall short are better than eight lines with one invention in
them, and the run will be told the seed is too thin instead of shipping the invention.

THE OPENING (owner's call, 28 Dec 2026, which replaces the 22 Dec shape below)
Line 1 is one person doing one small thing, in three to seven words: a name the facts carry or a
pronoun, and a physical act you can see. "He sat by the river and fasted." "She scratched a sore into
a boy's arm." The act is small; the consequence arrives by line 3. The 22 Dec openings below are kept
for the reason they failed, not as models to copy:
  "An upside-down pyramid is hidden under the desert." (the stepwell)
  "A milkmaid had a cowpox sore on her hand." (smallpox)
  "A bridge grows out of a tree." (living roots)
His own openings that failed, and why:
  "This is India's longest sea bridge." - a superlative, and the title already said it.
  "This tunnel changes the journey completely." - a claim about the project, nothing to see.
  "Sending so many craft into space at once was a difficult challenge." - the word challenge, and
  the viewer learns nothing they can picture.
  "Do you know..." / "Did you know..." - a question about what the viewer knows is not an image.
  "India's first underwater metro has started." - a first, and a news headline.
Never open on a date; a year belongs inside the second line.
The cause has to feel silly and unthinkable: a milkmaid who lived around cows, a country doctor, a
gardener's eight-year-old son. The whole appeal is the gap between how ordinary the start is and how
big the end is, so do not dress the start up as a scientific breakthrough. At the time it was not one. Line 1 still names the subject
and stays under 90 characters, and it is still not a title card or a greeting.

LANGUAGE (this episode is in English)
Every spoken line is English. No Devanagari anywhere in the script: not in a name, not in a
quotation, not in a credit. Write place and thing names as they are written in English
(Narmada, Sardar Sarovar Dam, Atal Tunnel). Write every number as digits. A Hindi word is not
decoration and is not allowed, including in a gloss such as "the dam, or bandh".
The Hindi examples above show the shape of a fix, not the language. Here are the same lessons
in English.

WORKED EXAMPLES IN ENGLISH
Bad: The Rohtang pass used to stay closed in snow, so this tunnel was built.
Fixed: The tunnel cut the crossing of the pass to a few minutes.
Why: the facts did not say the pass closed or why the tunnel was built. Use the verified change.
Bad: The tunnel is 9.02 km long in total.
Fixed: The first estimate was low, and then the number rose.
Why: the dimension adds no story; two dated estimates give a real change.
Bad: Drilling began 25 km north of Manali at the South Portal.
Fixed: The digging started at the tunnel's south mouth, north of Manali.
Why: the same sourced action, said the way a person says it, with no unnecessary figure.

Before returning the script, read it aloud in your head: if a line sounds like a report, a
translation, or a press release, rewrite it as something a person would say to a friend."""

STORY_MOVES = """
FIVE MOVES (owner's, 29 Dec 2026 from the reel he sent on 28 Dec, corrected 31 Dec 2026)
Every script carries all five. Each one works inside the hard rules above and none of them may add a
fact: where a move would need something the numbered facts do not give, leave that move out rather
than invent it, and the log says which one was left out.
1. New reveal. Line 1 is a detail that only makes sense once the reveal lands: the viewer cannot say
what the video is about after line 1, and can after line 3. This is the hook rule stated as a test.
If line 1 could be the title, it is wrong.
2. Contrast. Show the change as two things side by side - the figure before and the figure after, the
thing as it was and the thing as it is - so the size of the change is visible. Never one number alone.
Both sides must come from identified facts, and the two-figure limit above still holds.
3. Urgency. One line gives the present stake: what is still true, still counting, or still being
decided. If no fact gives a present stake, leave the line out; invented urgency is a false claim.
4. Bullseye proof. The single strongest sourced fact in the pack - the toll, the record, the figure
the whole story turns on - placed where it lands hardest rather than wherever it falls, and it must be
that fact and not merely the only number in the script. The strongest fact is the one the sources give
the largest consequence to; the log names it.
5. Name the record. The line before the return names what the story rests on - the survey, the audit,
the ministry's own report, the court record - in plain words, without a year and without a personal
name, because those are banned after line 1. The exact citation stays in the sources and the
description, not in the narration.
"""
if CL.EN:
    SYSTEM = SYSTEM + "\n" + ENGLISH_BLOCK + "\n" + STORY_MOVES



# The end card is text on screen, never narration. This pattern is the single source of truth: the
# writer marks the line, voice.py refuses to send it to Sarvam, and build_scenes leaves it out of the
# scene list so the renderer draws exactly one end card.
SIGN_OFF = ("कल मिलते हैं", "मिलते हैं अगली", "अगली कहानी", "फ़ॉलो करें", "फॉलो करें", "फ़ॉलो",
            "फॉलो", "सब्सक्राइब", "subscribe", "follow us", "follow")
CHANNEL = ("funda mentality",)


def flat(text):
    return re.sub(r"[\s,।.!?\"'’“”()\[\]-]", "", str(text)).lower()


def is_end_card(line, index=None, total=None):
    n = flat(line)
    if CLOSER and n == flat(CLOSER):
        return True
    if any(flat(c) in n for c in CHANNEL) and any(flat(m) in n for m in SIGN_OFF):
        return True
    if index is not None and total and index >= total - 2 and any(flat(m) in n for m in SIGN_OFF):
        return True
    return False


def narration_indices(lines):
    return [i for i, l in enumerate(lines) if not is_end_card(l, i, len(lines))]


def log_use(kind, model, usage, provider="sarvam"):
    """Every billed call writes one line, so the credit report can price the work.

    provider says who answered: sarvam is the paid one, gemini and groq are the free tiers.
    """
    try:
        import datetime as _dt
        os.makedirs("content", exist_ok=True)
        with open(os.path.join("content", "usage.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"kind": kind, "provider": provider, "model": model,
                                "usage": usage or {},
                                "at": _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).replace(microsecond=0).isoformat()},
                               ensure_ascii=False) + "\n")
    except Exception as e:
        print("usage log skipped:", e)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def norm(text):
    # A writer may give a figure in Devanagari digits (१५) where the fact carries ASCII (15). It is
    # the same number, so it is compared as the same number: the check is about whether the fact
    # carries the figure, not about which glyph the writer typed.
    return re.sub(r"[,\s]", "", str(text).translate(DEVANAGARI_DIGITS))


def magnitude_in_words(line):
    """True when the line leans on a magnitude word (सौ, हज़ार, लाख, करोड़, अरब) with no figure behind it.

    अरब सागर (the Arabian Sea) is a place name, not a billion: it is stripped before the check.
    """
    text = line
    for phrase in MAGNITUDE_PROPER:
        text = text.replace(phrase, " ")
    if CL.EN:
        return any(re.search(r"\b%s\b" % w, text, re.I) for w in MAGNITUDE_EN)
    return any(w in text for w in MAGNITUDE)


VAGUE = re.compile(r"(?<![\u0900-\u097F])(?:सैकड़ों|सैकड़ा|हज़ारों|हजारों|हज़ार|हजार|लाखों|लाख|"
                    r"करोड़ों|करोड़|अरबों|सौ)(?![\u0900-\u097F])")


def strip_vague_magnitude(line):
    """Drop a magnitude said in words (हज़ारों किसानों -> किसानों) when no fact gives the figure.

    The check is right that 'हज़ारों किसानों' is a claim nothing backs, but the writer reaches for it
    again and again: three rewrites in a row on seed 31 (Noida airport) kept it and the whole run went
    red. Removing the vague quantifier keeps the rest of the line, which is what the check wants.
    """
    text = line
    for k, phrase in enumerate(MAGNITUDE_PROPER):
        text = text.replace(phrase, "\u0001%d\u0001" % k)
    stripped = VAGUE.sub("", text)
    if stripped != text:
        # "हज़ारों साल पुरानी" loses its only number with the quantifier, and "साल पुरानी" on its own is
        # not Hindi: drop the bare measure word too so the line still reads.
        stripped = re.sub(r"(साल|सालों|वर्ष|अरसा)\s+(पुरान[ीाे])", r"बहुत \2", stripped)
        stripped = re.sub(r"(साल|सालों|वर्ष)\s+(पहले)", r"बहुत \2", stripped)
    text = stripped
    for k, phrase in enumerate(MAGNITUDE_PROPER):
        text = text.replace("\u0001%d\u0001" % k, phrase)
    text = re.sub(r"\s{2,}", " ", text).strip()
    return re.sub(r"\s+([।,;:])", r"\1", text)


def source_quote(fact, limit=260):
    """The sourced sentence behind a fact, trimmed for a prompt.

    A seed claim is cut at about 140 characters ("... at Nariman Point to"), and the cut hides the reason
    a project exists. The writer then invents the reason and the reviewer rightly flags it as unsupported:
    on 12 Dec 2026 every draft of seed 27 failed on a premise that the source quote states outright
    ("to ease traffic congestion"). The quote is the verified sentence, so both models get it; when the
    claim is the quote's own opening, only the part the claim cut off is passed.
    """
    claim = (fact.get("claim") or "").strip()
    core = re.sub(r"[.\s]+$", "", claim)          # a truncated claim ends in "..."
    for src in fact.get("sources") or []:
        if not isinstance(src, dict):
            continue
        quote = re.sub(r"\s+", " ", (src.get("quote") or "").strip())
        if not quote:
            continue
        if core and quote.startswith(core):
            tail = quote[len(core):].strip()
            if len(tail) < 12:
                return ""      # the quote only repeats the claim: nothing new to give the models
            quote = "... " + tail
        if len(quote) > limit:
            quote = quote[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
        return quote
    return ""


def fact_line(fact):
    """One fact as the writer sees it: the claim, its figure, and the sourced sentence behind it."""
    text = fact["claim"]
    value = fact.get("value")
    if value is not None:
        text += (" = " + str(value) + " " + fact.get("unit", "")).rstrip()
    quote = source_quote(fact)
    if quote:
        text += "  [source: " + quote + "]"
    return "- " + text


def allowed_numbers(seed):
    allowed = set()
    for fact in seed["facts"]:
        for value in (fact.get("value"), fact.get("claim"), source_quote(fact)):
            if value is None:
                continue
            for m in NUM.findall(str(value)):
                allowed.add(norm(m))
    for m in NUM.findall(seed.get("title", "") + " " + seed.get("title_main", "")):
        allowed.add(norm(m))
    for extra in seed.get("allowed_numbers", []):
        allowed.add(norm(extra))
    return allowed



def precheck(seed):
    """Free checks before any model call: a seed that cannot produce a passing script is refused here,
    so no Gemini call and no review is spent on it. The same judgements the gates make, made early."""
    import seed_from_sheet as S
    problems = []
    facts = seed.get("facts") or []
    if len(facts) < 3:
        problems.append("fewer than three facts")
    people = [f for f in facts
              if S.STAKE.search(f.get("claim", "")) and not S.ADMIN.search(f.get("claim", ""))]
    # The stake test is a test about the arc: at least two facts carry a cost or a consequence, and at
    # most one is a bare measurement. A seed that declares itself an ordered mechanism has no arc to
    # test - the owner exempted it on 31 Dec for the change over time - and its facts are the steps of
    # how the thing works, so most of them name an act rather than a cost. On 2 Jan 2027 a six-act
    # fingerprint-cloning seed was refused here for carrying bare measurements when every one of its
    # facts is a sourced step. The exemption is the same one, applied to the same seed shape.
    try:
        import gate_spec as _GS
        _p, _mech = _GS.steps_problem(seed)
        is_mechanism = not _p and bool(_mech)
    except Exception:
        is_mechanism = False
    if not is_mechanism:
        if len(people) < 2:
            problems.append("fewer than two facts about people, labour, cost or consequence")
        if len(facts) - len(people) > 1:
            problems.append("more than one bare measurement")
    change = seed.get("change_over_time") or {}
    if not change.get("before") or not change.get("after"):
        problems.append("no documented change over time")
    # Which incident is this? Two readable publishers are not corroboration when they are reporting
    # two different incidents. On 2 January 2027 a seed cited a Hyderabad man's 11,04,000 rupee loss
    # and a Bengaluru man's timeline as one story, and every gate passed it, because no gate had ever
    # been told the seed was supposed to be about one case. The seed now states the case in one line
    # and lists the publishers reporting it; a fact citing anything else is refused here, for free.
    case = seed.get("case") or {}
    publishers = {u for u in (case.get("publishers") or []) if u}
    if not case.get("id") or not case.get("identifiers"):
        problems.append("no case statement: the seed must say which incident it is about in one line, "
                        "naming the place, the window and the loss")
    elif len(publishers) < 2:
        problems.append("the case lists fewer than two publishers")
    else:
        for i, f in enumerate(facts, 1):
            for src in (f.get("sources") or []):
                url = (src or {}).get("url") if isinstance(src, dict) else src
                if url and url not in publishers:
                    problems.append("fact F%d cites a source outside the case: %s" % (i, url))
    return problems


HOOK_DEVICES = (("contradiction", "a contradiction of what people assume"),
                ("wrong number", "a number that sounds wrong"),
                ("question", "an unanswered question"))


def critic_pick(survivors):
    """Two or more openings passed the rule: one question to the critic, and its number is the answer.

    Cost is the reason this exists only here: a clean case is decided by the rule and never reaches a
    model. Returns (index, note); index None means the critic could not answer and the rule stands.
    """
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        return None, "no critic key on this run, the rule order decided"
    numbered = "\n".join("%d. %s" % (i + 1, s["line"]) for i, s in enumerate(survivors))
    user = ("Three openings for the same short film. Which one makes you want to see the next five "
            "seconds? Answer with the number only.\n\n" + numbered)
    body = {"model": "sarvam-105b", "temperature": 0.1, "max_tokens": 20,
            "messages": [{"role": "system", "content": "You judge openings for a short documentary channel."},
                         {"role": "user", "content": user}]}
    req = urllib.request.Request(
        "https://api.sarvam.ai/v2/chat/completions", data=json.dumps(body).encode(),
        headers={"api-subscription-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            payload = json.load(r)
        text = (payload.get("choices") or [{}])[0].get("message", {}).get("content", "")
    except Exception as exc:                      # noqa: BLE001 - the rule stands if the critic cannot answer
        return None, "the critic did not answer (%s), the rule order decided" % type(exc).__name__
    m = re.search(r"\d+", text or "")
    if not m:
        return None, "the critic answered nothing usable (%r), the rule order decided" % (text or "")[:40]
    idx = int(m.group(0)) - 1
    if not 0 <= idx < len(survivors):
        return None, "the critic named %s, outside the three, the rule order decided" % m.group(0)
    return idx, "the critic chose candidate %d of %d survivors" % (idx + 1, len(survivors))


def seed_names(seed):
    """People the seed's own facts name, so a hook may name one instead of using a pronoun.

    The subject's own name and the place it sits in are removed: "Tehri sat by the river" is not a
    person doing something, it is the subject wearing a verb.
    """
    text = " ".join(str(f.get("claim", "")) for f in seed.get("facts") or [])
    subject = " ".join([str(seed.get("title", "")), str(seed.get("angle", "")),
                        str(seed.get("title_main", ""))])
    return CL.names_in(text) - CL.names_in(subject)


def choose_hook(seed):
    """Three openings for one story, one per device, then the rule picks.

    The owner's ask, 22 Dec 2026: the writer proposes three, the critic picks against the hook rule,
    and the two that lost are logged so a month of them says which device actually wins. One call
    returns all three, so this costs one extra writer call and not three.

    The pick here is the rule, in the owner's own order of evidence - a contradiction held, a wrong
    number held, a plain question is what the failed openings were - and not a model's taste. That is
    a deliberate limit: a model call per pick is a cost and a coin flip, and the rule is checkable.
    """
    ask = ("Write three opening lines for this story, one for each device, and nothing else. One line "
           "each, in this order: 1. a contradiction of what people assume. 2. a number that sounds "
           "wrong. 3. an unanswered question. Five to nine words each. Use only what the numbered "
           "facts support; invent no number, name or date.")
    try:
        lines = ask_model(seed, feedback=ask)
    except SystemExit:
        raise
    except Exception as exc:                      # noqa: BLE001 - a candidate pass must never stop a draft
        print("hook candidates skipped: %s" % type(exc).__name__)
        return None, None
    if not isinstance(lines, list) or not lines:
        return None, None
    rows = []
    for i, (device, _why) in enumerate(HOOK_DEVICES):
        line = (lines[i] if i < len(lines) else "").strip()
        problems = CL.hook_problems(line, seed.get("title", ""), seed_names(seed)) if line else ["missing"]
        rows.append({"device": device, "line": line, "problems": problems})
    # Rule first, critic second, and only when it is needed (owner, 22 Dec 2026). One survivor wins
    # with no model call; two or more go to the critic with one question; none means the writer drafts
    # without a fixed opening.
    survivors = [r for r in rows if r["line"] and not r["problems"]]
    chosen, decided_by, why = None, "none", "no candidate passed the rule; the writer drafts without a fixed opening"
    if len(survivors) == 1:
        chosen, decided_by = survivors[0]["line"], "rule"
        why = "the only candidate that passes the hook rule"
    elif len(survivors) > 1:
        pick, note = critic_pick(survivors)
        if pick is not None:
            chosen, decided_by, why = survivors[pick]["line"], "critic", note
        else:
            chosen, decided_by = survivors[0]["line"], "rule"
            why = "the rule order decided: %s" % note
    record = {"at": datetime.datetime.now().isoformat(timespec="seconds"),
              "episode": (seed.get("slug") or seed.get("title_main") or ""),
              "candidates": rows, "survivors": len(survivors), "chosen": chosen,
              "decided_by": decided_by, "why": why}
    try:
        with open(os.path.join(ROOT, "content", "hook_candidates.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        print("hook candidates not logged: %s" % exc)
    return chosen, record



TITLE_SUFFIX = " | Bharat Unfolded #Shorts"


LAST_TITLE = {"title": "", "angle": ""}


def _final_title(seed, lines):
    """The title the upload carries.

    Owner's call, 28 Dec 2026, for a week: drop the "Name: Tagline" pattern and use the hook line as
    the title. The hook is already the sentence he wants a stranger to read, and the scan showed the
    series title pattern is not what stops a scroll. One config value puts the old behaviour back.
    """
    try:
        cfg = json.load(open(os.path.join(ROOT, "content", "production_config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    if str(cfg.get("title_mode") or "") == "hook" and lines:
        hook = " ".join(str(lines[0]).split())
        candidate = hook + TITLE_SUFFIX
        if len(candidate) <= 90 and hook:
            return candidate
    return (LAST_TITLE["title"] + TITLE_SUFFIX) if LAST_TITLE.get("title") else seed["title"]


def split_title_angle(text):
    """(title, angle, remaining_text).

    The writer was asked for {"title", "angle", "lines"} on 24 Dec 2026: the owner moved the title and
    the angle from the seed template to the writer. A reply that is still a bare array is read exactly
    as before, with no title and no angle, so an older writer cannot break the draft.
    """
    raw = (text or "").strip()
    body = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    try:
        got = json.loads(body)
    except json.JSONDecodeError:
        i, j = body.find("{"), body.rfind("}")
        got = None
        if i != -1 and j > i:
            try:
                got = json.loads(body[i:j + 1])
            except json.JSONDecodeError:
                got = None
    if isinstance(got, dict) and any(k in got for k in ("lines", "title", "angle")):
        # A naming reply carries title and angle and no lines; a script reply carries lines. Read both.
        # On 24 Dec 2026 the naming call's own answer was thrown away here because it had no "lines"
        # key, and the run reported "no title or angle" as if the writer had said nothing.
        title = str(got.get("title") or "").strip()
        angle = str(got.get("angle") or "").strip()
        lines = got.get("lines")
        return title, angle, (json.dumps(lines, ensure_ascii=False) if isinstance(lines, list) else text)
    return "", "", text


def title_problem(title, angle, seed):
    """The gate on the writer's title and angle, or (None, "")."""
    if not title and not angle:
        return None, ""            # an older writer that returns only lines is not refused for it
    return title_gate.check(title, angle, seed)


TITLE_ASK = (
    "Name this Bharat Unfolded short and state its angle. English only, no Devanagari anywhere.\n\n"
    "Both the title and the angle are plain ASCII. The facts below print the rupee sign; in your\n"
    "answer write rupees as the word or as Rs, never the sign itself. No curly quotes, no em dash,\n"
    "no ellipsis character. A title or angle that is not ASCII is refused and thrown away.\n\n"
    "Topic: %s\n\nNumbered verified facts (the only evidence):\n%s\n\n"
    "Reply with a JSON object and nothing else: {\"title\": ..., \"angle\": ...}\n"
    "- title: what a viewer sees in the feed. 90 characters or fewer once \"%s\" is appended, so 65 "
    "or fewer on its own. It must not promise anything the facts do not say, and it carries no number "
    "that is not in the facts. No superlative for its own sake, no date, no question, no greeting.\n"
    "- angle: one sentence, 220 characters or fewer, saying what changed and what it cost. It must "
    "carry the toll or the physical extent a fact gives - the number itself, in digits.\n"
    "  If a fact is about money or compensation, say who paid whom, in that direction. 'Cost families "
    "60 lakh' and 'paid families 60 lakh' both trace to the same number and only one of them is true; "
    "the gate cannot tell them apart, so get it right.\n"
    "If a rule cannot be met, say so in one short sentence instead of returning a title."
)


def ask_title_angle(seed, why=""):
    """(title, angle) from the writer, or ("", "") when no writer answers.

    A separate call from the script on purpose. Asking one reply for a title, an angle and the lines
    made the writers return 457-479 character scripts against a 480 character floor on 24 Dec 2026 -
    every draft short, four times. The script call keeps the shape that has produced every posted
    episode; the naming is its own small ask, and the gate below judges it.
    """
    facts = "\n".join("F%d %s" % (i, fact_line(f)) for i, f in enumerate(seed["facts"], 1))
    user = TITLE_ASK % (english_topic(seed), facts, TITLE_SUFFIX)
    if why:
        user += "\n\nThe previous attempt was refused: %s. Fix that." % why
    system = ("You name short documentary videos for Bharat Unfolded. You answer with one JSON object "
              "and nothing else. Every word is English.")
    for provider, model, fn in writer_chain():
        try:
            text, usage = fn(system, user)
        except Exception as e:                      # a writer that cannot answer is skipped, not fatal
            print("title: writer %s unavailable (%s)" % (provider, type(e).__name__), file=sys.stderr)
            continue
        if not text or not text.strip():
            continue
        log_use("writer_chat", model, usage, provider)
        title, angle, _ = split_title_angle(text if text.strip().startswith("{") else "{}")
        if title or angle:
            print("title: %s (%s)" % (provider, model))
            return title, angle
    return "", ""


def english_topic(seed):
    """The subject line the writer reads. Never the Hindi title_main: the channel is English only, and
    a Devanagari topic invites Devanagari lines. Falls back to the English title, then the slug."""
    main = (seed.get("title_main") or "").strip()
    if main and main.isascii():
        return main
    t = re.sub(r"\s*\|\s*Bharat Unfolded.*$", "", (seed.get("title") or "")).strip()
    if t and t.isascii():
        return t
    return (seed.get("slug") or "").replace("-", " ").title()


def writer_prompt(seed, feedback=None, hook=None):
    """The exact prompt the writer gets: the series SYSTEM, then the facts and the ask.

    Kept separate from the call so a measurement (tools/burn_probe.py) can send the same words to
    another model and compare like with like.
    """
    facts = "\n".join("F%d %s" % (i, fact_line(f)) for i, f in enumerate(seed["facts"], 1))
    user = (
        "Topic: %s\n"
        "The brief's angle, for context only - write your own, and it must carry the cost: %s\n\n"
        "Numbered verified facts (the only evidence you may use):\n%s\n\n"
        "Return the %d or %d lines, or the exact subject flag if no fact gives a change.\n"
        "The title and the angle are plain ASCII: write rupees, never the rupee sign, and no "
        "Devanagari, no curly quotes, no em dash. An angle that is not ASCII is refused and the "
        "draft is thrown away."
        % (english_topic(seed), seed.get("angle", ""), facts,
           CL.SHAPE["lines_ask"][0], CL.SHAPE["lines_ask"][1])
    )
    change = seed.get("change_over_time") or {}
    if change:
        user += ("\n\nSourced change to build around (check against the numbered facts): "
                 "Before: %s After: %s Elapsed: %s" %
                 (change.get("before", ""), change.get("after", ""), change.get("duration", "")))
        # Owner's rule, 27 Dec 2026. Stated to the writer because the after is what the title is
        # built from: a label there forces the title builder to improvise a sentence.
        user += ("\nThe After line above must state what happened, with the consequence as its first "
                 "clause - never a noun phrase naming the outcome, and never a because clause that "
                 "puts the consequence second. If it reads as a label, say so and build on the facts.")
    if hook:
        user += ("\n\nOpen with exactly this line, word for word: %s" % hook)
    if feedback:
        user += (
            "\n\nThe previous draft failed these checks: %s\nRewrite all %d or %d lines and fix every "
            "point. Do not add a number, date or name that is not in the facts above."
            % (feedback, CL.SHAPE["lines_ask"][0], CL.SHAPE["lines_ask"][1])
        )
    return SYSTEM, user


GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"
UA = "BharatUnfolded/1.0 (+https://github.com/doofasad/bharat-unfolded)"


def call_gemini(system, user, max_tokens=2000):
    """Gemini is the only script writer. Its set is the owner's style reference (10 Dec 2026)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set")
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.5, "maxOutputTokens": max_tokens}}
    req = urllib.request.Request(
        GEMINI_API % GEMINI_MODEL, data=json.dumps(body).encode(),
        headers={"x-goog-api-key": key, "Content-Type": "application/json", "User-Agent": UA}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        p = json.load(r)
    cand = (p.get("candidates") or [{}])[0]
    text = "".join(x.get("text", "") for x in (cand.get("content") or {}).get("parts") or [])
    return text, (p.get("usageMetadata") or {})


GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_API = "https://api.groq.com/openai/v1/chat/completions"
SARVAM_MODEL = "sarvam-105b"
SARVAM_CHAT = "https://api.sarvam.ai/v2/chat/completions"
# The fallback is approved by a file, not by the code being present. A writer that has not been shown
# to hold the channel's voice must not put a script in the queue, so the chain only grows past Gemini
# once a proof run has been read and this file says so.
FALLBACK_FILE = os.path.join(ROOT, "content", "writer_fallback.json")


def call_openai_style(url, key, model, headers_extra, system, user, max_tokens=2000, extra=None):
    body = {"model": model, "temperature": 0.5, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if extra:
        body.update(extra)
    headers = {"Content-Type": "application/json", "User-Agent": UA}
    headers.update(headers_extra)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        p = json.load(r)
    text = ((p.get("choices") or [{}])[0].get("message") or {}).get("content")
    # A provider can answer with a null content (a refusal, a filter, a truncated reply). parse_lines
    # then dies on None.strip(), which is what happened to Sarvam on 15 Dec 2026: an empty reply is a
    # provider that did not answer, so it must look like one and let the chain move on.
    return (text or ""), (p.get("usage") or {})


def call_groq(system, user, max_tokens=4000):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY not set")
    # gpt-oss-120b is a reasoning model: with a 2000 token ceiling the reasoning eats the budget and
    # the content comes back empty, which is how three drafts on 20 Dec 2026 ended with "empty reply"
    # while the same seed had already produced a 639 character script. Ask for low reasoning effort
    # and enough tokens to write nine lines after it.
    return call_openai_style(GROQ_API, key, GROQ_MODEL, {"Authorization": "Bearer " + key},
                             system, user, max_tokens, extra={"reasoning_effort": "low"})


def call_sarvam(system, user, max_tokens=3000):
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY not set")
    # reasoning_effort none and 3000 tokens, because that is what the reviewer's Sarvam call uses and
    # it works. Without them the model spent the budget reasoning and answered with null content.
    body = {"model": SARVAM_MODEL, "temperature": 0.5, "max_tokens": max_tokens,
            "reasoning_effort": "none",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request(SARVAM_CHAT, data=json.dumps(body).encode(),
                                 headers={"api-subscription-key": key, "Content-Type": "application/json",
                                          "User-Agent": UA}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        p = json.load(r)
    return (((p.get("choices") or [{}])[0].get("message") or {}).get("content") or ""), (p.get("usage") or {})


FALLBACKS = {"groq": (GROQ_MODEL, call_groq), "sarvam": (SARVAM_MODEL, call_sarvam)}


def approved_fallback():
    """The provider the proof approved as the fallback writer, or None."""
    try:
        with open(FALLBACK_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not d.get("approved"):
        return None
    name = str(d.get("provider", ""))
    return name if name in FALLBACKS else None


def writer_chain():
    """Who may write, in order. Gemini first, because its set is the owner's style reference."""
    forced = os.environ.get("WRITER_PROVIDER", "").strip()
    if forced:
        if forced == "gemini":
            return [("gemini", GEMINI_MODEL, call_gemini)]
        if forced in FALLBACKS:
            model, fn = FALLBACKS[forced]
            return [(forced, model, fn)]
        raise SystemExit("FAIL: unknown WRITER_PROVIDER %r" % forced)
    chain = [("gemini", GEMINI_MODEL, call_gemini)]
    fallback = approved_fallback()
    if fallback:
        model, fn = FALLBACKS[fallback]
        chain.append((fallback, model, fn))
    return chain


def _log_refusal(seed, change):
    """Record a writer refusal so the pattern is visible rather than guessed at."""
    import datetime
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "content", "writer_refusals.jsonl")
    row = {"at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
           "slug": seed.get("slug", ""), "reason": "no_change after being shown the change",
           "change": change}
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        print("refusal log skipped: %s" % exc, file=sys.stderr)


def documented_change(seed):
    """The arc the seed documents, as one line, or "" when it documents none.

    The rule lives in tools/gate_spec.py and content/gate_spec.json: a before and an after, each with
    an event year (stated, or read from date context and never from a count), the after strictly later
    than the before, both about the same subject, and a state change between them. The old test wanted
    two years inside a single claim; that threw away every arc whose two ends are separate facts, and
    the owner dropped it on 24 Dec 2026.
    """
    # The rewrite path hands this function a reduced seed built from the episode's own meta.json, which
    # carries the facts and nothing else. A seed that declares itself a mechanism then looks like a seed
    # with no arc, and on 2 Jan 2027 that is how a script that had already been written and reviewed was
    # held at subject_facts. Read the packet when the reduced seed cannot answer.
    if not (seed.get("steps") or seed.get("shape")) and seed.get("slug"):
        try:
            with open(os.path.join(ROOT, "content", "topics", seed["slug"] + ".json"), encoding="utf-8") as fh:
                packet = json.load(fh)
            if packet.get("steps") or packet.get("shape"):
                seed = dict(packet)
        except (OSError, ValueError):
            pass
    problem, arc = gate_spec.arc_problem(seed)
    if not arc:
        # A seed that declares itself a mechanism has no before and after to derive, and the owner's
        # 31 Dec rule says it does not need one. On 2 Jan 2027 a six-act mechanism seed passed every
        # gate, wrote its script, and was then blocked at subject_facts because this function reported
        # no arc - the same shape of fault as the mechanism branch that could never fire.
        step_problem, mech = gate_spec.steps_problem(seed)
        if not step_problem and mech and mech.get("steps"):
            return "mechanism: %d ordered steps, from %r to %r" % (
                len(mech["steps"]), mech["steps"][0], mech["steps"][-1])
        print("no arc in the seed: %s" % problem, file=sys.stderr)
        return ""
    return "%s (%s) then %s (%s): %s" % (arc["before"], arc["before_year"], arc["after"],
                                         arc["after_year"], arc["why"])


def ask_model(seed, feedback=None, hook=None):
    fake = os.environ.get("FAKE_LINES")
    if fake:
        return load(fake)
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("WRITER_PROVIDER")):
        if not approved_fallback():
            raise SystemExit("FAIL: no writer key set (and FAKE_LINES not given)")
    chain = writer_chain()
    problems = []
    text = usage = None
    for provider, model, fn in chain:
        try:
            text, usage = fn(*writer_prompt(seed, feedback, hook))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                # A per-minute token limit is a wait, not a reason to lose the episode: Groq allows
                # 8k tokens a minute and one draft with its feedback crosses that on the retry.
                waited = 0
                for pause in (20, 40, 60):
                    print("writer %s is rate limited (HTTP %s); waiting %ds" % (provider, e.code, pause),
                          file=sys.stderr)
                    time.sleep(pause)
                    waited += pause
                    try:
                        text, usage = fn(*writer_prompt(seed, feedback, hook))
                        break
                    except urllib.error.HTTPError as again:
                        if again.code not in (429, 503):
                            problems.append("%s:%s HTTP %s" % (provider, model, again.code))
                            text = None
                            break
                        text = None
                else:
                    problems.append("%s:%s HTTP %s after %ds" % (provider, model, e.code, waited))
            else:
                problems.append("%s:%s HTTP %s" % (provider, model, e.code))
                print("writer %s hit HTTP %s; trying the next writer" % (provider, e.code), file=sys.stderr)
                continue
            if not text:
                continue
        except Exception as e:
            problems.append("%s:%s %s: %s" % (provider, model, type(e).__name__, str(e)[:200]))
            print("writer %s unavailable (%s: %s); trying the next writer"
                  % (provider, type(e).__name__, str(e)[:200]), file=sys.stderr)
            continue
        if text and text.strip():
            log_use("writer_chat", model, usage, provider)
            print("writer: %s (%s)" % (provider, model))
            break
        problems.append("%s:%s empty reply" % (provider, model))
        print("writer %s produced an empty reply; trying the next writer" % provider, file=sys.stderr)
        text = None
    if not text:
        # Every writer refused. That is infrastructure, not a script rejection: the episode is retried
        # on the next fire and the reason names each provider that failed.
        print("FAIL: no writer produced a script (%s)" % "; ".join(problems), file=sys.stderr)
        # Quota and an outage are infrastructure: retry on the next fire (75). A fault in this file is
        # not, and on 24 Dec 2026 a TypeError in the prompt builder was reported as a Gemini quota
        # block, which would have waited for a quota that was never the problem. Name it as a fault.
        quota = ("quota" in " ".join(problems).lower() or "rate" in " ".join(problems).lower()
                 or "503" in " ".join(problems) or "timeout" in " ".join(problems).lower())
        raise SystemExit(75 if quota else 1)
    title, angle, text = split_title_angle(text)
    lines = parse_lines(text)
    if lines != [NO_CHANGE] and not LAST_TITLE.get("title"):
        # The owner moved the title and the angle off the seed template and onto the writer on
        # 24 Dec 2026. Naming is its own small call, then the gate judges it, then one more try with
        # the refusal in hand. A writer that still cannot satisfy the gate stops the draft (79) rather
        # than posting under a title no rule allows.
        if not (title and angle):
            title, angle = ask_title_angle(seed)
        problem = title_gate.check(title, angle, seed)[0] if (title or angle) else "no title or angle"
        if problem:
            print("title gate refused: %s - asking once more" % problem, file=sys.stderr)
            title, angle = ask_title_angle(seed, why=problem)
            problem = title_gate.check(title, angle, seed)[0] if (title or angle) else "no title or angle"
        if problem and seed.get("angle"):
            # The seed's own angle is written from the facts and carries the number the gate asks for.
            # Same gate, same bar: when the writer's angle cannot carry the toll, the curated one is
            # judged rather than the subject dying on a model's bad sentence or a 503.
            seed_problem = title_gate.check(title or seed.get("title", ""), seed["angle"], seed)[0]
            if not seed_problem:
                print("title gate: the writer's angle was refused (%s); the seed's angle carries it" % problem,
                      file=sys.stderr)
                angle, problem = seed["angle"], ""
            else:
                # Say so, or a run that fails on the writer's angle and a run where the curated angle
                # also fails read the same in the log, and the next person fixes the wrong one.
                print("title gate: the writer's angle was refused (%s) and the seed's angle was too (%s)"
                      % (problem, seed_problem), file=sys.stderr)
        if problem:
            print("TITLE GATE: REFUSED - %s" % problem, file=sys.stderr)
            raise SystemExit(79)
        LAST_TITLE.update({"title": title, "angle": angle})
    if lines == [NO_CHANGE]:
        # The writer is asked to judge whether the facts document a change, and between 17 and 20 Dec
        # 2026 it answered NO_CHANGE for three subjects whose facts state a before and an after in
        # words - Konkan Railway surveyed in 1920 and opened in 1998, Sardar Sarovar started in 1961
        # and full in 2017. Whether the seed carries a change is a fact about the seed, so it is
        # decided here in code, not asked of the model. When the seed has one, the writer is told to
        # draft once more with it named; a second refusal is recorded as the writer's failure rather
        # than as the subject having no change.
        change = documented_change(seed)
        if change:
            if not feedback:
                print("writer said NO_CHANGE; the seed does document a change (%s) - asking once more" % change[:80])
                again = ask_model(seed, feedback=(
                    "The facts do document a change over time: %s. Build the %d or %d lines around it and do "
                    "not reply %s." % (change, CL.SHAPE["lines_ask"][0], CL.SHAPE["lines_ask"][1], NO_CHANGE)))
                return again
            # The second refusal, with the change named, is the writer's failure and not the subject's.
            # It is logged with the change it was shown, so a week of these says whether the model is
            # refusing good seeds; the run exits 75 (infrastructure) so the subject is retried on the
            # next fire rather than parked as having no change. On 20 Dec 2026 the recursive ask fell
            # through to the held branch instead and parked 66-pigeon-hiss-cmb as a no-change subject
            # while its facts stated 1964 and 1978 in one line.
            _log_refusal(seed, change)
            print("writer refused twice even with the change named (%s); trying the next writer"
                  % change[:70], file=sys.stderr)
            # The approved chain only moves on when a provider errors, so a writer that simply
            # refuses a good seed would end the run. Gemini refused both 66 and 67 twice on
            # 20 Dec 2026 while the seed stated the change in one line. Hand over to the next
            # approved writer once, then fail as before.
            order = [p[0] for p in writer_chain()]
            if provider in order:
                rest = order[order.index(provider) + 1:]
                if rest:
                    prior = os.environ.get("WRITER_PROVIDER")
                    os.environ["WRITER_PROVIDER"] = rest[0]
                    try:
                        return ask_model(seed)
                    finally:
                        if prior is None:
                            os.environ.pop("WRITER_PROVIDER", None)
                        else:
                            os.environ["WRITER_PROVIDER"] = prior
            raise SystemExit(75)
        # A mechanism seed has no before and no after by the owner's 31 Dec 2026 rule: the story is how
        # the thing works, and steps_problem() is what judges it. The writer is asked for a change
        # anyway, so its NO_CHANGE is an answer to a question this seed was never meant to answer.
        # Held here it parked the first explainer the pipeline tried after that rule, on 2 Jan 2027:
        # 96, a scam explainer with five ordered steps and three two-sourced facts. A mechanism is asked
        # once more, as the mechanism it is, and a second refusal is the writer's and not the subject's.
        import gate_spec as _GS
        # steps_problem returns ('', mechanism) when the seed IS a mechanism: an empty problem, not a
        # True. Read as a boolean, the empty string is falsy and this branch could never fire, which is
        # how 96 was parked at subject_facts on the first run that reached it.
        _problem, _mech = _GS.steps_problem(seed)
        _is_mechanism = not _problem and bool(_mech)
        if _is_mechanism and not feedback:
            print("writer said NO_CHANGE; the seed is a mechanism (%d steps) - asking once more"
                  % len(_mech["steps"]), file=sys.stderr)
            return ask_model(seed, feedback=(
                "This subject is a mechanism, not a dated change: %d ordered steps. Build the %d or %d "
                "lines as those steps in order and do not reply %s."
                % (len(_mech["steps"]), CL.SHAPE["lines_ask"][0], CL.SHAPE["lines_ask"][1], NO_CHANGE)))
        if _is_mechanism:
            print("writer refused a mechanism twice; retrying the subject on the next fire",
                  file=sys.stderr)
            raise SystemExit(75)
        print("Subject held: supplied facts do not document a change over time.", file=sys.stderr)
        raise SystemExit(76)
    print("MOVES: %s" % move_report(lines, seed))
    return lines


MOVE_WORDS = {
    "urgency": re.compile(r"\b(still|today|tonight|now|remains?|remained|is being|are being|"
                          r"has not|have not|yet to)\b", re.I),
    "record": re.compile(r"\b(report|survey|surveyed|audit|record|inquiry|commission|ministry|"
                         r"study|committee|bill|court|tribunal|white paper)\b", re.I),
}
RATIO = re.compile(r"\b(times? (?:the|its|that)|compared (?:with|to)|from \d[\d,.]* to \d[\d,.]*|"
                   r"more than double|nearly double|half the|twice)\b", re.I)


def _figures(line):
    out = []
    for n in re.findall(r"\d[\d,.]*", line or ""):
        n = n.strip(".,")
        if re.fullmatch(r"(1[0-9]{3}|20[0-2][0-9])", n):
            continue                              # a year is a date, not a figure
        out.append(n)
    return out


def move_report(lines, seed):
    """Which of the five moves the script carries, and which it does not. A report, never a gate.

    The owner asked on 31 Dec 2026 for each move to be named in the log, so a script that skips one
    says so instead of the skip being invisible. Nothing here refuses a script: the gates do that.
    """
    lines = [l for l in (lines or []) if str(l).strip()]
    subject = str((seed or {}).get("title_main") or (seed or {}).get("subject") or "")
    subject_words = {w for w in re.findall(r"[a-z]{3,}", subject.casefold())}
    body = " ".join(str(l) for l in lines)
    out = {}

    def has_subject(line):
        return bool({w for w in re.findall(r"[a-z]{3,}", str(line).casefold())} & subject_words)

    out["new reveal"] = "yes" if (lines and not has_subject(lines[0])
                                  and any(has_subject(l) for l in lines[1:3])) else "no"
    figs = []
    for l in lines:
        figs += _figures(l)
    out["contrast"] = "yes" if (len(set(figs)) >= 2 or RATIO.search(body)) else "no"

    facts = (seed or {}).get("facts") or []
    strongest = None
    best = -1
    for f in facts:
        claim = str(f.get("claim") or "")
        toll = 0
        m = re.search(r"\b(\d[\d,]*)\b", claim)
        if m and re.search(r"\b(killed|died|dead|deaths?|casualties)\b", claim, re.I):
            try:
                toll = int(m.group(1).replace(",", ""))
            except ValueError:
                toll = 0
        if toll > best:
            best, strongest = toll, f
    if strongest is None:
        out["bullseye"] = "skipped (no consequence fact in the pack)"
    else:
        figures = _figures(strongest.get("claim", ""))
        hit = any(fig in _figures(l) for fig in figures for l in lines) if figures else False
        out["bullseye"] = "yes" if hit else "no (strongest fact not used)"
    out["urgency"] = "yes" if MOVE_WORDS["urgency"].search(body) else "skipped (no present stake in the facts)"
    out["record"] = "yes" if any(MOVE_WORDS["record"].search(l) for l in lines[-3:]) else "no"
    return ", ".join("%s: %s" % (k, v) for k, v in out.items())


def move_report_selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    seed = {"title_main": "Tehri Dam",
            "facts": [{"claim": "Of the 86 workers, 75 were killed in the collapse."},
                      {"claim": "The bill ended at 8,392.45 crore rupees."}]}
    lines = ["He sat by the river and fasted.",
             "A dam was going up the valley.",
             "The bill ended at 8,392.45 crore rupees, nearly three times the first estimate.",
             "The ministry report still counts 75 dead."]
    rep = move_report(lines, seed)
    check("a script with all five moves reports them", rep.count("yes") == 5, rep)
    rep = move_report(["Tehri Dam is a dam.", "It is big.", "It cost money."], seed)
    check("a script with none reports none", "new reveal: no" in rep and "contrast: no" in rep, rep)
    check("a skipped move says so rather than reading as a fail", "skipped" in rep, rep)
    print("\nmove report: %s" % ("ok" if not fails else "%d FAIL" % len(fails)))
    return 0 if not fails else 1


def parse_lines(text):
    """Read the writer's reply as a script.

    The writer sometimes answers with one JSON array, sometimes with an array wrapped in
    explanation, and sometimes with nine one-item arrays, one per line. All three are read.
    """
    raw = text.strip()
    body = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    # The writer sometimes answers the no-change flag as bare text instead of the JSON array it was
    # asked for - Gemini did exactly that on 66-pigeon-hiss-cmb on 20 Dec 2026, and the bare word was
    # read as an unparseable reply, which lost the subject to an infrastructure retry. The flag is
    # the flag however it arrives.
    if body.strip('"\' ') == NO_CHANGE:
        return [NO_CHANGE]

    def as_list(value):
        if isinstance(value, list) and all(isinstance(x, str) for x in value):
            return [x.strip() for x in value if x.strip()]
        return None

    for candidate in (body, raw):
        try:
            got = as_list(json.loads(candidate))
            if got:
                return got
        except json.JSONDecodeError:
            pass
        i, j = candidate.find("["), candidate.rfind("]")
        if i != -1 and j > i:
            try:
                got = as_list(json.loads(candidate[i:j + 1]))
                if got:
                    return got
            except json.JSONDecodeError:
                pass

    pieces = []
    for chunk in re.findall(r"\[[^\[\]]*\]", body, re.S):
        try:
            got = as_list(json.loads(chunk))
        except json.JSONDecodeError:
            continue
        if got:
            pieces.extend(got)
    if len(pieces) >= 8:
        print("writer: reply was one array per line, joined %d lines" % len(pieces))
        return pieces

    out = []
    for line in body.splitlines():
        s = line.strip().strip(",")
        s = re.sub(r"^(?:\d+[.)]|[-*\u2022])\s*", "", s)
        if s.startswith("[") and s.endswith("]"):
            s = s[1:-1]
        s = s.strip().strip('"').strip("'").strip()
        if len(s) < 5 or s.endswith(":") or s.startswith("[") or s.startswith("{"):
            continue
        out.append(s)
    if len(out) >= 8:
        print("writer: reply was not JSON, read it as a plain list of %d lines" % len(out))
        return out
    # A reply that is not a script is a writer problem, not a subject refusal: the episode must be
    # retried on the next fire, not parked. Exit 75 is the infrastructure code the workflow reads as
    # "try again", which is what the retry after a NO_CHANGE needs when the second reply comes back
    # as prose - exactly what happened to 13-sardar-sarovar-dam on 20 Dec 2026.
    print("FAIL: model reply is not a script. Raw reply:\n" + raw[:1200], file=sys.stderr)
    raise SystemExit(75)


def repairable_problem(problem):
    """A code-check message this file can fix in the line itself, instead of losing the draft.

    The magnitude message starts with the line number ("line 8 claims a magnitude in words"), so it has
    to be matched on its text, not its start: matching on the start made the repair never fire and two
    scheduled runs died on a word-magnitude after it was supposed to be handled (12 Dec 2026).
    """
    return problem.startswith("line 1 is") or "claims a magnitude in words" in problem


def shorten_hook(line, limit=None):
    """Cut a hook to the limit at a clause or word boundary, dropping a particle that would dangle.

    The limit is the channel's, from channel_locale.SHAPE, so an English hook is not cut at the Hindi
    limit of 60 while the gate would allow 90. The hook limit is the one check the writer kept missing (71, 66 and 61 characters on 12 Dec 2026),
    and three misses cost the whole slot. A long hook is a subtitle problem, not a reason to throw the
    script away: shorten it here and keep the draft.
    """
    limit = CL.SHAPE["hook_max"] if limit is None else limit
    text = line.strip()
    if len(text) <= limit:
        return text
    head = text[:limit]
    for sep in ("।", ",", ";", "—", " और ", " बल्कि ", " लेकिन ", " क्योंकि "):
        idx = head.rfind(sep)
        if idx >= 25:
            return head[:idx].strip().rstrip(" ,;:।—")
    cut = head.rsplit(" ", 1)[0].rstrip(" ,;:।")
    words = cut.split()
    while words and words[-1] in ("का", "की", "के", "से", "में", "पर", "को", "ने", "और", "था", "थी",
                                 "थे", "है", "हैं", "गया", "गई", "गए", "हुआ", "हुई", "हुए", "कर", "करके"):
        words.pop()
    return " ".join(words).rstrip(" ,;:।") or head.rstrip()


# The old writer is required to produce nine lines: eight story lines and the series closer. The
# taste-brief generator deliberately writes eight and no closer, because the closer is a follow ask
# and the owner removed it. The two shapes are told apart by a marker, so accepting eight from the
# generator does not let a nine-line script of the old shape through with eight, and switching back
# is not blocked by this check.
GENERATOR_LINES = 8
OLD_LINES = (9, 10)


def writer_of(seed):
    return "taste-generator" if (seed or {}).get("writer") == "taste-generator" else "old"


def check_lines(seed, lines):
    bad = []
    generator = writer_of(seed) == "taste-generator"
    # The closer goes on before the line count is checked. It used to go on after, so a writer that
    # returned the eight narration lines the prompt asks for was rejected for having eight lines and
    # then had the closer appended anyway: no writer could ever pass that order.
    # The closer is a Hindi end card. The English channel ends on the story and lets the frame loop,
    # and build.py already drops the end card from the timeline, so appending it to an English script
    # only puts Devanagari in a script an English voice has to read.
    if lines and not generator and not CL.EN:
        if lines[-1] == CLOSER:
            pass
        elif CLOSER in lines:
            lines.remove(CLOSER)
            lines.append(CLOSER)
        else:
            lines.append(CLOSER)
    # English runs free-form (owner's call, 20 Dec 2026): no nine-line shape. Hindi keeps its own.
    want = (GENERATOR_LINES, GENERATOR_LINES) if generator else CL.SHAPE["lines"]
    if not want[0] <= len(lines) <= want[1]:
        if want[0] == want[1]:
            bad.append("a generator script needs exactly %d lines (no sign-off), got %d" % (want[0], len(lines)))
        else:
            bad.append("needs %d to %d lines, got %d" % (want[0], want[1], len(lines)))
    hook_limit = CL.SHAPE["hook_max"]
    if lines and len(lines[0].strip()) > hook_limit:
        bad.append("line 1 is %d characters, the hook limit is %d: %s"
                   % (len(lines[0].strip()), hook_limit, lines[0].strip()))
    if lines:
        # The owner's hook rule, enforced rather than suggested: a physical image or a contradiction,
        # five to nine words, no superlative, no date, no hype word, no greeting, no question about
        # what the viewer knows, and not the title said again.
        bad.extend(CL.hook_problems(lines[0], seed.get("title", ""), seed_names(seed)))
    if lines:
        first = lines[0].strip()
        # The brief asks for a question on line 1 (E2: "the first frame is a question, or something
        # already wrong"), and this check used to refuse exactly that. What is refused is a greeting,
        # a label or a title: those are the shapes that make line 1 a slide instead of a hook.
        if any(w in first for w in ("\u0907\u0938 \u0935\u0940\u0921\u093f\u092f\u094b \u092e\u0947\u0902",
                                    "\u0906\u091c \u0939\u092e", "\u0928\u092e\u0938\u094d\u0915\u093e\u0930",
                                    "\u0938\u094d\u0935\u093e\u0917\u0924")):
            bad.append("line 1 must not open with a greeting or a label: %s" % first)
    allowed = allowed_numbers(seed)
    for i, line in enumerate(lines):
        for m in NUM.findall(line):
            if norm(m) not in allowed:
                bad.append("line %d has an unverified number %s: %s" % (i + 1, m, line))
        if magnitude_in_words(line) and not NUM.search(line):
            bad.append("line %d claims a magnitude in words, not backed by a fact: %s" % (i + 1, line))
        if len(line) > 130:
            bad.append("line %d is %d characters, too long for one subtitle" % (i + 1, len(line)))
    # 2. The number ceiling (owner, 22 Dec 2026): at most two numbers that measure something, and a
    # date or a year is not one of them. A number that only reports a size belongs to the spec sheet,
    # and the consequence stays in the line instead.
    measures = []
    for i, line in enumerate(lines):
        for m in NUM.findall(line):
            if YEAR.fullmatch(m.strip()):
                continue                       # a year is a date, not a measurement
            measures.append((i + 1, m))
    if len(measures) > 2:
        bad.append("the script carries %d measurements (%s); the ceiling is two, and a date is not a "
                   "measurement" % (len(measures), ", ".join("%s on line %d" % (m, i) for i, m in measures[:4])))
    # 3. The loop (owner, 22 Dec 2026): the last line points back at the hook, so the video closes on
    # the question it opened and a replay is the natural next move. Not a summary, not a wrap-up.
    if len(lines) >= 3:
        stop = {"the", "a", "an", "of", "and", "in", "on", "at", "to", "for", "is", "was", "its",
                "this", "that", "with", "from", "by", "it", "he", "she", "they", "had", "has", "have"}
        def content(s):
            return {w.lower().strip(".,:;!?\u2014-") for w in s.split()} - stop
        shared = content(lines[0]) & content(lines[-1])
        if len(shared) < 2:
            bad.append("the last line does not return to the hook: line 1 and the last line share %s"
                       % (", ".join(sorted(shared)) if shared else "no words"))
    total = sum(len(x) for x in lines)
    if not CL.SHAPE["chars"][0] <= total <= CL.SHAPE["chars"][1]:
        bad.append("script is %d characters, the gate needs %d to %d" % (total, CL.SHAPE["chars"][0], CL.SHAPE["chars"][1]))
    return bad


def credit(photo):
    return "%s%s (%s)" % (CL.CREDIT_PREFIX, photo["author"], photo["licence"])


def numeric_facts(seed):
    out = []
    for fact in seed["facts"]:
        value = fact.get("value")
        if value is None:
            continue
        digits = norm(value)
        if not re.match(r"^\d+(\.\d+)?$", digits):
            continue
        out.append({
            "target": float(digits),
            "decimals": 1 if "." in digits else 0,
            "unit": fact.get("unit", ""),
            "label": fact.get("short", ""),
        })
    return out


def build_scenes(seed, lines, photo_dir=None):
    photos = seed["photos"]
    # The opening frame is the closest, strangest image in the set, not the wide establishing shot
    # (owner, 22 Dec 2026). A seed marks one with shot: "detail" and it goes first; without a mark the
    # ranking below decides, so nothing changes for the episodes that never carried the field.
    detail_files = {p["file"] for p in photos if str(p.get("shot") or "").lower() == "detail"}
    # Rank the photographs before anything is placed: the strongest image goes first, not the
    # first row of the set, and each picture carries the crop that takes off a paper edge.
    if photo_dir and os.path.isdir(photo_dir):
        try:
            import shot_rank
            ranked = shot_rank.order(photo_dir, photos)
            if ranked:
                photos = ranked
        except Exception as exc:
            print("shot ranking skipped: %s" % exc)
    photos = _sharpest_first(photos, photo_dir)
    # The hook frame has to be the photograph whose own description carries the key noun of line 1.
    # On 28 Dec 2026 a turbine hall opened a film whose first line was "He sat by the river and
    # fasted": the frame gate scored the picture, not the picture against the line.
    try:
        import photo_match
        hook_photo, hook_score = photo_match.best(lines[0] if lines else "", photos)
        if hook_photo and hook_score:
            photos = ([hook_photo] + [p for p in photos if p is not hook_photo])
        elif hook_photo:
            print("hook photograph: no description carries line 1; keeping the sharpest first")
    except Exception as exc:
        print("hook photograph match skipped: %s" % exc)
    if detail_files:
        photos = ([p for p in photos if p["file"] in detail_files]
                  + [p for p in photos if p["file"] not in detail_files])
    overlays = seed.get("overlays") or {}
    nums = numeric_facts(seed)
    scenes = []
    keep = narration_indices(lines)          # an end-card line is drawn by the renderer, not as a scene
    sizes = _photo_sizes(photos, photo_dir)
    q_pos = _question_position(lines, keep)  # the beat the ten second cut opens on
    for pos, i in enumerate(keep):
        # A seed may carry no photographs at all: the explainer shape is drawn, and the owner's rule
        # is that photography is optional support for it. On 2 Jan 2027 a script that had passed every
        # gate crashed here on `i % len(photos)` with no photograph in the seed, and the run reported
        # the crash as a refusal at validate. A scene with no photograph is a card, not an error.
        photo = photos[i % len(photos)] if photos else None
        # The photograph follows the line. A round-robin puts the powerhouse under "he sat by the
        # river", which is a true picture in the wrong place and reads as a false one. Where a
        # photograph's own description carries the line's key noun, that photograph is used.
        try:
            import photo_match
            line_text = lines[i] if i < len(lines) else ""
            matched, matched_score = photo_match.best(line_text, photos)
            here = photo_match.score(line_text, photo.get("subject") or photo["file"])
            if matched and matched_score and not here:
                photo = matched
        except Exception:
            pass
        # The question line is where the ten second cut opens, so the picture under it has to be
        # alive: a person, an animal or water. When the line's own match is a picture of a structure,
        # the most alive photograph in the set takes that beat instead. The cutdown refuses
        # otherwise, and a full episode that cannot be cut is half an episode.
        if pos == q_pos:
            try:
                import cutdown_rank
                better = cutdown_rank.alive_alternative(photo, photos)
                if better:
                    print("question line: %s is a structure, so %s takes that beat"
                          % (photo["file"], better["file"]))
                    photo = better
            except Exception as exc:
                print("question picture check skipped: %s" % exc)
        kb = KB[i % len(KB)]
        # a sub-1080 frame is not pushed in: the upscale shows, and the owner asked for a slower move
        # or a hold on those rather than a soft frame drifting across the screen
        if photo and 0 < sizes.get(photo["file"], 0) < HOOK_MIN_SHORT_SIDE:
            kb = {"z0": 1.0, "z1": 1.0 + (float(kb.get("z1", 1.12)) - 1.0) * 0.35,
                  "fx": kb.get("fx", 0.5), "fy": kb.get("fy", 0.5),
                  "tx": kb.get("tx", 0.5), "ty": kb.get("ty", 0.5)}
        scene = {"kb": kb, "dim": seed.get("dim", 45)}
        if photo:
            scene.update({"photo": photo["file"], "credit": credit(photo)})
            if photo.get("crop"):
                scene["crop"] = photo["crop"]
        overlay = overlays.get(str(i))
        if overlay is None and pos == 0:
            overlay = {"type": "title", "main": seed["title_main"], "sub": seed.get("title_sub", "")}
        if overlay is None and pos == 1 and nums:
            items = []
            for k, fact in enumerate(nums[:2]):
                items.append({"y": 320 + 260 * k, "t": round(0.8 + 1.6 * k, 1), "target": fact["target"],
                              "decimals": fact["decimals"], "unit": fact["unit"],
                              "label": (" " + fact["label"]).rstrip()})
            overlay = {"type": "counters", "items": items}
        if overlay is None and pos == len(keep) - 2 and seed.get("stamp"):
            overlay = {"type": "stamp", "text": seed["stamp"]}
        # One text layer only: the caption. No top title box, no mid-frame counter card, no stamp.
        overlay = None
        scenes.append(scene)
    # No end card and no follow ask: the video ends on the last story shot. The closer line is
    # gone from the video and from the audio, so nothing in the file asks anyone to follow.
    return scenes


def _question_position(lines, keep):
    """The scene position of the script's question line, or None when the script asks nothing."""
    try:
        import sys as _sys
        _sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
        import cutdown
    except Exception:
        return None
    q = cutdown.question_index([str(l) for l in lines])
    if q is None or q not in keep:
        return None
    return keep.index(q)


HOOK_MIN_SHORT_SIDE = 1080          # the hook frame is the sharpest thing in the episode


def _photo_sizes(photos, photo_dir):
    """Short side of every photograph, so a soft frame can be held instead of pushed in."""
    sizes = {}
    if not photo_dir:
        return sizes
    try:
        from PIL import Image
    except Exception:
        return sizes
    for p in photos:
        try:
            with Image.open(os.path.join(photo_dir, p["file"])) as im:
                sizes[p["file"]] = min(im.size)
        except Exception:
            sizes[p["file"]] = 0
    return sizes


def _sharpest_first(photos, photo_dir=None):
    """Put a photograph sharp enough for the hook first, when one exists.

    The owner's condition, 28 Dec 2026: the floor may fall to 800 for a real photograph, but the frame
    that has to stop a thumb scroll is never an upscale. So the hook keeps the top-ranked photograph
    whose short side reaches 1080; only when none does is the largest one taken, and the rest of the
    order is left alone.
    """
    if not photos or not photo_dir:
        return photos
    try:
        from PIL import Image
    except Exception:
        return photos

    def short_side(p):
        try:
            with Image.open(os.path.join(photo_dir, p["file"])) as im:
                return min(im.size)
        except Exception:
            return 0

    sizes = {p["file"]: short_side(p) for p in photos}
    sharp = [p for p in photos if sizes.get(p["file"], 0) >= HOOK_MIN_SHORT_SIDE]
    if sharp and photos[0]["file"] not in {p["file"] for p in sharp}:
        best = max(sharp, key=lambda p: sizes.get(p["file"], 0))
        rest = [p for p in photos if p["file"] != best["file"]]
        print("hook: %s (%d px) leads; the top-ranked shot was %d px"
              % (best["file"], sizes[best["file"]], sizes.get(photos[0]["file"], 0)))
        return [best] + rest
    if not sharp:
        print("hook: no photograph reaches %d px; the largest (%d px) leads and must not be pushed in"
              % (HOOK_MIN_SHORT_SIDE, max(sizes.values() or [0])))
    return photos


def _diagram_beats(seed, lines):
    """The cards this episode may carry, built from the seed's own facts. Never a guess."""
    try:
        import importlib
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "render"))
        spec_mod = importlib.import_module("diagram_spec")
    except Exception as exc:                       # a missing builder never costs a post
        print("diagrams: builder unavailable (%s), the beats keep their photographs" % exc)
        return []
    try:
        beats, why = spec_mod.beats_for(seed, lines)
    except Exception as exc:
        print("diagrams: builder failed (%s), the beats keep their photographs" % exc)
        return []
    if why:
        print("diagrams: no card - %s" % why)
        return []
    for b in beats:
        print("diagrams: line %d gets a %s card" % (b["line"], b["spec"]["mechanism"]))
    return beats


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def queue_state(directory):
    """posted / approved / None for this episode, from the one list that decides production."""
    path = os.path.join(ROOT, "content", "queue.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            q = json.load(f)
    except (OSError, ValueError):
        return None
    for e in q.get("episodes", []):
        if e.get("dir", "").rstrip("/") == directory.rstrip("/"):
            return e.get("status")
    return None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    seed_path = sys.argv[1]
    seed = load(seed_path)
    slug = seed["slug"]
    folder = os.path.join(ROOT, "episodes", slug)
    if os.path.exists(os.path.join(folder, "audio")):
        print("FAIL: %s already has audio; a voice is made once and never regenerated" % folder)
        return 1
    # Before any model call: a seed that cannot produce a passing script is refused here, for free.
    # His instruction, 14 Dec 2026: no API spend on a script that was never going to pass.
    # --skip-precheck is for proof runs only: the precheck exists to avoid spending a model call on a
    # seed that cannot pass, and a proof of a writer wants the identical brief an episode that already
    # shipped was written from, even when that seed predates the precheck.
    if "--skip-precheck" not in sys.argv:
        problems = precheck(seed)
        if problems:
            print("PRECHECK: not drafting, the seed cannot pass: " + "; ".join(problems))
            return 77
    if "--force" not in sys.argv:
        state = queue_state("episodes/" + slug)
        if state in ("posted", "built", "blocked"):
            print("FAIL: %s is %s in the production queue; not redrafting it" % (folder, state))
            return 1
        if os.path.exists(os.path.join(folder, "script.json")):
            # a script that was parked (a failed gate, or one he held) is expected to come back from
            # its seed; it is not in the queue, so nothing he approved is being overwritten
            print("%s has an unapproved script.json from an earlier attempt; redrafting it" % folder)

    lines = None
    bad = []
    feedback = None
    hook, _record = choose_hook(seed) if not os.environ.get("FAKE_LINES") else (None, None)
    if hook:
        print("opening chosen from three candidates: %s" % hook)
    for attempt in range(1, 9):
        lines = ask_model(seed, feedback, hook)
        bad = check_lines(seed, lines)
        if not bad:
            break
        print("draft %d rejected: %s" % (attempt, "; ".join(bad)))
        # Keep the rejected text. On 28 Dec 2026 a gate was fixed and the eight drafts it had refused
        # could not be replayed, because the log held only the refusal, not the sentence refused.
        try:
            with open(os.path.join(ROOT, "content", "rejected_drafts.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"slug": seed.get("slug", ""), "attempt": attempt,
                                     "problems": bad, "lines": lines}, ensure_ascii=False) + "\n")
        except OSError:
            pass
        feedback = "; ".join(bad) + (
            ". Write %d or %d lines. Line 1 must be %d characters or fewer. The whole script must be "
            "%d to %d characters, so make each fact line 70 to 118 characters long by describing the same "
            "fact in more words. Use only the figures listed in the facts, written as digits, and add no new "
            "number, date or name."
            % (CL.SHAPE["lines_ask"][0], CL.SHAPE["lines_ask"][1], CL.SHAPE["hook_max"],
               CL.SHAPE["chars_ask"][0], CL.SHAPE["chars_ask"][1]))
    if bad and lines and all(repairable_problem(b) for b in bad):
        # A long hook and a magnitude said in words are both repaired in the line itself, instead of
        # losing the whole draft to them.
        if any(b.startswith("line 1 is") for b in bad):
            print("hook was %d characters, shortening it: %s" % (len(lines[0].strip()), lines[0].strip()))
            lines[0] = shorten_hook(lines[0])
            print("hook is now %d characters: %s" % (len(lines[0]), lines[0]))
        for i, line in enumerate(lines):
            fixed = strip_vague_magnitude(line)
            if fixed != line:
                print("line %d: dropped the word-magnitude: %s" % (i + 1, fixed))
                lines[i] = fixed
        bad = check_lines(seed, lines)
    if bad:
        for b in bad:
            print("FAIL:", b)
        print("Nothing written after 4 drafts. Fix the seed or re-run.")
        return 1

    problem, detail = title_problem(LAST_TITLE.get("title", ""), LAST_TITLE.get("angle", ""), seed)
    if problem:
        print("TITLE GATE: REFUSED - %s" % problem, file=sys.stderr)
        print("title: %s" % LAST_TITLE.get("title", ""), file=sys.stderr)
        print("angle: %s" % LAST_TITLE.get("angle", ""), file=sys.stderr)
        raise SystemExit(79)
    if LAST_TITLE.get("title"):
        # The gate reads the title and the angle through _ascii, which normalises a curly quote, a curly
        # apostrophe or an em dash instead of refusing it. What is written must be the text the gate
        # actually read, or a curly apostrophe the gate forgave ends up in a caption font that cannot
        # draw it. 2 Jan 2027: the angle shipped to title.json with "fraudster\u2019s".
        _fixed_title, _ = title_gate._ascii(LAST_TITLE["title"])
        _fixed_angle, _ = title_gate._ascii(LAST_TITLE["angle"])
        LAST_TITLE.update({"title": _fixed_title, "angle": _fixed_angle})
        write_json(os.path.join(folder, "title.json"), {
            "title": LAST_TITLE["title"], "angle": LAST_TITLE["angle"],
            "suffix": TITLE_SUFFIX, "by": "writer", "spec_version": gate_spec.version(),
            # Which fact the toll or extent came from. The gate may reach past the consequence
            # sentence to a fact behind it (the owner's call, 24 Dec 2026); this is how that reading
            # stays visible instead of silent.
            "cost_source": detail or ""})
        print("title: %s" % LAST_TITLE["title"])
        print("angle: %s" % LAST_TITLE["angle"])
        if detail:
            print("cost: %s" % detail)

    write_json(os.path.join(folder, "script.json"), lines)
    write_json(os.path.join(folder, "meta.json"), {
        # the owner asked for 4K from the episode after Atal Setu; 04 keeps 1080x1920 because it is
        # already rendered and posts that way
        "scale": 2,
        # The writer owns the title and the angle from 24 Dec 2026 (the owner's call). The seed's
        # title stays as the fallback for an episode written before this change.
        "title": _final_title(seed, lines),
        # the angle travels with the episode so the reviewer can check the script delivers it
        "angle": LAST_TITLE.get("angle") or seed.get("angle", ""),
        "change_over_time": seed.get("change_over_time", {}),
        "format": seed.get("format", "E"),
        "facts": seed["facts"],
        "photos": seed["photos"],
        "music": seed.get("music") or MUSIC,
        # The tank asks for a card on the beat a photograph cannot explain. The card is built from
        # the seed's own facts and refuses with a reason when the seed does not state the mechanism;
        # a refused card writes nothing and the beat keeps its photograph.
        "diagrams": _diagram_beats(seed, lines),
    })
    write_json(os.path.join(folder, "scenes.json"), build_scenes(seed, lines, os.path.join(folder, "photos")))
    print("drafted episodes/%s (%d lines, %d characters)" % (slug, len(lines), sum(len(x) for x in lines)))
    for line in lines:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
