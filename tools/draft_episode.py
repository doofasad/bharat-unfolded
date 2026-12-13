#!/usr/bin/env python3
"""Draft one episode from a topic seed in content/topics/NN-slug.json.

The seed carries what has to stay verified: the facts (two sources from two
publishers each), the licensed Wikimedia photos, the music credit and the title.
This script asks Sarvam-105B for the nine Hindi narration lines, then refuses any
line that carries a figure the seed did not already verify, and writes
script.json, meta.json and scenes.json into episodes/<slug>/.

Usage: python3 tools/draft_episode.py content/topics/03-atal-tunnel.json
Env:   SARVAM_API_KEY              Sarvam key (the same one the voice stage uses)
       FAKE_LINES=/tmp/lines.json  skip the model and use these lines (local tests)
"""
import json
import os
import re
import sys
import urllib.error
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
# 'अरब' is also the first word of अरब सागर, the Arabian Sea, which is where half this series is built.
# A proper name is not a magnitude in words: the phrase is removed before the check. Without this,
# seed 27 (Mumbai Coastal Road) was thrown out three drafts in a row on 12 Dec 2026 for saying
# अरब सागर, and the whole 16:00 slot drafted nothing.
MAGNITUDE_PROPER = ("अरब सागर", "अरब महासागर", "अरब देश", "अरब अमीरात")
NUM = re.compile(r"\d+(?:[.,]\d+)?")
SYSTEM = (
    "You write narration for 'Bharat Unfolded', a Hindi YouTube Short about India's big engineering projects. "
    "The voice is a calm documentary narrator: short sentences, simple Hindi, common English engineering words in "
    "Latin script (for example 'vertical lift', 'sensor', 'engineering'). "
    "Reply with a JSON array of 9 strings and nothing else. No markdown, no numbering, no emojis, no hashtags.\n"
    "Line 1 is the hook: one surprising STATEMENT under 60 characters, never a question (never start with "
    "क्या), no numbers unless a fact gives one.\n"
    "The hook states the brief's angle in the angle's own terms: the problem, surprise or human fact the "
    "brief names, not a different problem you invent. If the angle is 'a brand-new airport for a region "
    "that had none', the hook is about that region having no airport, not about crowds at some other "
    "airport, and not about what used to happen there unless a fact says so.\n"
    "Every year, figure and unit is written in digits exactly as the facts give it (2020, 9.02 km, 500 crore). "
    "Never spell a number out in words, and never use a magnitude in words either (सैकड़ों, हज़ारों, "
    "लाखों, करोड़ों): if no fact gives the figure, leave the number out.\n"
    "Lines 2 and 3 set the scene: what it is, where it is, when it opened.\n"
    "The brief gives an angle: the one surprising or human thing about this subject, and why a stranger "
    "should care. The script exists to deliver that angle, not to tour the subject. If the angle is about "
    "the people who were cut off, the script is about them, and the engineering is what happened to them.\n"
    "Lines 4 to 7 are the story, not a specification sheet. Each of those lines says something that "
    "happened, who it affected, what stood in the way, what surprised people, or why it matters. "
    "The subject is a piece of engineering, but the script is about people and consequences.\n"
    "Measurements are not the story. At most ONE line may be built around a measurement, and only "
    "when that number is the point of the whole video. Never list dimensions, capacity, speed, cost "
    "or lane counts one after another, and never give a line whose only job is to deliver a figure. "
    "When a number matters, put it inside a sentence that already means something. Not "
    "'इस पुल की लंबाई 21.8 km है' but 'समुद्र के ऊपर 21.8 km चलकर, अब सफर पहले से बहुत छोटा है'.\n"
    "A line a viewer could read off a spec sheet has failed, even when the figure is correct.\n"
    "The scripts the owner singled out as the best of the five AI sets do five things. Write every script "
    "that way:\n"
    "  - Open on the situation, not on the subject. Show what the place was like, or what people had to "
    "do before this existed, and name the thing a line or two later, once the viewer wants to know.\n"    "  - Give the script an obstacle that fought back: the mountain, the glacier, the wind, the water, the "
    "rust, the distance. Say what it cost to beat it. A script with nothing in the way is a brochure.\n"
    "  - A figure is proof of the difficulty or of the win, never a property of the thing: "
    "'नदी की तलहटी से इसकी ऊँचाई 359 मीटर है, यानी एफिल टॉवर से भी 35 मीटर ज़्यादा' or "
    "'इन जड़ों को जड़ पकड़ने में 15 से 20 साल लगते हैं'. The same figures as a list of dimensions are dead "
    "weight.\n"
    "  - Put people in the middle lines, doing the hard thing: the engineers in the fault zone, the workers "
    "who cut the rock, the villagers who waited. 'एक भी गलत चोट पूरे मंदिर का संतुलन बिगाड़ सकती थी' is the "
    "kind of line that keeps a viewer.\n"
    "  - End on what it means for people, then the closer. Never one more fact.\n"
    "The hook is that contrast in one statement: what it was before against what it is now. The best of the "
    "AI sets opened with a question to set that contrast up; the gate forbids a question, so write the same "
    "contrast as a statement.\n"
    "Line 8 is the twist or why it matters.\n"
    "Line 9 must be exactly: " + CLOSER + "\n"
    "Write words the voice reads correctly: plain Hindi, no long compound words, no unfamiliar "
    "English words inside a Hindi sentence, and technical terms in the form a Hindi narrator would say. "
    "Rules: never invent a number, date, name or claim that is not in the facts. Each line under 120 characters. "
    "Never state a benefit the facts do not give: no time saved ('the journey now takes half the time'), no "
    "lives made easier, no crowd eased, no money saved, unless a fact gives the before and the after. If the "
    "facts give no before and after, say what the thing is and what it took to build, not what it improved. "
    "A line that praises what a project did for people without a fact behind it is rejected. "
    "Aim for 55 to 75 characters per line so the whole script lands between 500 and 700 characters; short lines are rejected. "
    "Do not repeat the same sentence shape."
)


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


def norm(text):
    return re.sub(r"[,\s]", "", str(text))


def magnitude_in_words(line):
    """True when the line leans on a magnitude word (सौ, हज़ार, लाख, करोड़, अरब) with no figure behind it.

    अरब सागर (the Arabian Sea) is a place name, not a billion: it is stripped before the check.
    """
    text = line
    for phrase in MAGNITUDE_PROPER:
        text = text.replace(phrase, " ")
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


def writer_prompt(seed, feedback=None):
    """The exact prompt the writer gets: the series SYSTEM, then the facts and the ask.

    Kept separate from the call so a measurement (tools/burn_probe.py) can send the same words to
    another model and compare like with like.
    """
    facts = "\n".join(fact_line(f) for f in seed["facts"])
    user = (
        "Topic: %s\nAngle: %s\n\nVerified facts (the only numbers you may use):\n%s\n\n"
        "Write the 9 lines now as a JSON array of strings."
        % (seed.get("title_main", ""), seed.get("angle", ""), facts)
    )
    if feedback:
        user += (
            "\n\nThe previous draft failed these checks: %s\nRewrite all nine lines and fix every point. "
            "Do not add a number, date or name that is not in the facts above." % feedback
        )
    return SYSTEM, user


GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
UA = "BharatUnfolded/1.0 (+https://github.com/doofasad/bharat-unfolded)"


def call_gemini(system, user, max_tokens=2000):
    """Gemini drafts the base script. Its set is the owner's style reference (10 Dec 2026)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY not set")
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.5, "maxOutputTokens": max_tokens}}
    req = urllib.request.Request(
        GEMINI_API % (GEMINI_MODEL, key), data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        p = json.load(r)
    cand = (p.get("candidates") or [{}])[0]
    text = "".join(x.get("text", "") for x in (cand.get("content") or {}).get("parts") or [])
    return text, (p.get("usageMetadata") or {})


def ask_model(seed, feedback=None):
    fake = os.environ.get("FAKE_LINES")
    if fake:
        return load(fake)
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise SystemExit("FAIL: SARVAM_API_KEY not set (and FAKE_LINES not given)")
    _, user = writer_prompt(seed, feedback)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    # sarvam-105b is a reasoning model: its thinking trace counts against max_tokens and can
    # eat the whole budget, leaving content=null with finish_reason=length. Try the seed's
    # model with thinking switched off first, then a non-reasoning model, and report every
    # attempt so a failure says which knob was wrong.
    # Gemini writes the base script: the owner read the five AI sets and picked its scripts as the
    # style reference (10 Dec 2026). Sarvam stays behind it as the fallback, then Gemma. Whichever
    # answers, the same gates run afterwards.
    problems = []
    if os.environ.get("GEMINI_API_KEY"):
        try:
            text, usage = call_gemini(*writer_prompt(seed, feedback))
            log_use("writer_chat", GEMINI_MODEL, usage, "gemini")
            if text and text.strip():
                print("writer: %s" % GEMINI_MODEL)
                return parse_lines(text)
            problems.append("%s: empty reply" % GEMINI_MODEL)
        except Exception as e:
            problems.append("%s: %s" % (GEMINI_MODEL, str(e)[:200]))
    attempts = [
        {"model": seed.get("model", "sarvam-105b"), "reasoning_effort": "none", "max_tokens": 4000},
        {"model": "gemma4", "reasoning_effort": None, "max_tokens": 4000},
    ]
    for attempt in attempts:
        body = {"messages": messages, "temperature": 0.5, "max_tokens": attempt["max_tokens"],
                "model": attempt["model"]}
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
            detail = e.read().decode("utf-8", "replace")[:400]
            problems.append("%s (%s): HTTP %s %s" % (attempt["model"], attempt["reasoning_effort"], e.code, detail))
            continue
        try:
            msg = payload["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            problems.append("%s: no choices[0].message: %s" % (attempt["model"], json.dumps(payload)[:400]))
            continue
        log_use("writer_chat", attempt["model"], payload.get("usage"))
        text = msg.get("content")
        if text:
            print("writer: %s (reasoning_effort=%s)" % (attempt["model"], attempt["reasoning_effort"]))
            return parse_lines(text)
        problems.append("%s (%s): empty content, finish_reason=%s, reasoning tokens=%s" % (
            attempt["model"], attempt["reasoning_effort"],
            payload["choices"][0].get("finish_reason"),
            (payload.get("usage") or {}).get("completion_tokens_details", {}).get("reasoning_tokens")))
    raise SystemExit("FAIL: no writer produced a script. " + " | ".join(problems))


def parse_lines(text):
    """Read the writer's reply as a script.

    The writer sometimes answers with one JSON array, sometimes with an array wrapped in
    explanation, and sometimes with nine one-item arrays, one per line. All three are read.
    """
    raw = text.strip()
    body = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()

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
    raise SystemExit("FAIL: model reply is not a script. Raw reply:\n" + raw[:1200])


def repairable_problem(problem):
    """A code-check message this file can fix in the line itself, instead of losing the draft.

    The magnitude message starts with the line number ("line 8 claims a magnitude in words"), so it has
    to be matched on its text, not its start: matching on the start made the repair never fire and two
    scheduled runs died on a word-magnitude after it was supposed to be handled (12 Dec 2026).
    """
    return problem.startswith("line 1 is") or "claims a magnitude in words" in problem


def shorten_hook(line, limit=60):
    """Cut a hook to the limit at a clause or word boundary, dropping a particle that would dangle.

    The hook limit is the one check the writer kept missing (71, 66 and 61 characters on 12 Dec 2026),
    and three misses cost the whole slot. A long hook is a subtitle problem, not a reason to throw the
    script away: shorten it here and keep the draft.
    """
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


def check_lines(seed, lines):
    bad = []
    if not 9 <= len(lines) <= 10:
        bad.append("needs 9 lines (10 if the closer sits on its own line), got %d" % len(lines))
    if lines and lines[-1] != CLOSER:
        if CLOSER in lines:
            lines.remove(CLOSER)
        lines.append(CLOSER)
    if lines and len(lines[0].strip()) > 60:
        bad.append("line 1 is %d characters, the hook limit is 60: %s" % (len(lines[0].strip()), lines[0].strip()))
    if lines:
        first = lines[0].strip()
        if first.startswith("\u0915\u094d\u092f\u093e") or any(w in first for w in (
                "\u0907\u0938 \u0935\u0940\u0921\u093f\u092f\u094b \u092e\u0947\u0902",
                "\u0906\u091c \u0939\u092e", "\u0928\u092e\u0938\u094d\u0915\u093e\u0930")):
            bad.append("line 1 must not open with a question or a greeting: %s" % first)
    allowed = allowed_numbers(seed)
    for i, line in enumerate(lines):
        for m in NUM.findall(line):
            if norm(m) not in allowed:
                bad.append("line %d has an unverified number %s: %s" % (i + 1, m, line))
        if magnitude_in_words(line) and not NUM.search(line):
            bad.append("line %d claims a magnitude in words, not backed by a fact: %s" % (i + 1, line))
        if len(line) > 130:
            bad.append("line %d is %d characters, too long for one subtitle" % (i + 1, len(line)))
    total = sum(len(x) for x in lines)
    if not 450 <= total <= 750:
        bad.append("script is %d characters, the gate needs 450 to 750" % total)
    return bad


def credit(photo):
    return "फ़ोटो: %s (%s)" % (photo["author"], photo["licence"])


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


def build_scenes(seed, lines):
    photos = seed["photos"]
    overlays = seed.get("overlays") or {}
    nums = numeric_facts(seed)
    scenes = []
    keep = narration_indices(lines)          # an end-card line is drawn by the renderer, not as a scene
    for pos, i in enumerate(keep):
        photo = photos[i % len(photos)]
        scene = {"photo": photo["file"], "kb": KB[i % len(KB)], "dim": seed.get("dim", 45), "credit": credit(photo)}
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
        if overlay:
            scene["overlay"] = overlay
        scenes.append(scene)
    scenes.append({"photo": photos[0]["file"],
                   "kb": {"z0": 1.0, "z1": 1.08, "fx": 0.5, "fy": 0.45, "tx": 0.5, "ty": 0.45},
                   "end_card": True})
    return scenes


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
    if "--force" not in sys.argv:
        state = queue_state("episodes/" + slug)
        if state in ("posted", "approved"):
            print("FAIL: %s is %s in the production queue; not redrafting it" % (folder, state))
            return 1
        if os.path.exists(os.path.join(folder, "script.json")):
            # a script that was parked (a failed gate, or one he held) is expected to come back from
            # its seed; it is not in the queue, so nothing he approved is being overwritten
            print("%s has an unapproved script.json from an earlier attempt; redrafting it" % folder)

    lines = None
    bad = []
    feedback = None
    for attempt in range(1, 5):
        lines = ask_model(seed, feedback)
        bad = check_lines(seed, lines)
        if not bad:
            break
        print("draft %d rejected: %s" % (attempt, "; ".join(bad)))
        feedback = "; ".join(bad) + (
            ". Write exactly nine lines. Line 1 must be 60 characters or fewer. The whole script must be "
            "500 to 700 characters, so make the other lines 45 to 80 characters long by describing the same "
            "fact in more words. Use only the figures listed in the facts, written as digits, and add no new "
            "number, date or name."
        )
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

    write_json(os.path.join(folder, "script.json"), lines)
    write_json(os.path.join(folder, "meta.json"), {
        # the owner asked for 4K from the episode after Atal Setu; 04 keeps 1080x1920 because it is
        # already rendered and posts that way
        "scale": 2,
        "title": seed["title"],
        # the brief's angle travels with the episode so the reviewer can check the script delivers it
        "angle": seed.get("angle", ""),
        "format": seed.get("format", "E"),
        "facts": seed["facts"],
        "photos": seed["photos"],
        "music": seed.get("music") or MUSIC,
    })
    write_json(os.path.join(folder, "scenes.json"), build_scenes(seed, lines))
    seed["used"] = True
    write_json(seed_path, seed)

    # Nothing is queued here. A script he has not approved is not in production: the draft run sends
    # it to him and it waits in content/review.json until he says post it. Writing a queue row here
    # was how scripts used to join the queue silently.

    print("drafted episodes/%s (%d lines, %d characters)" % (slug, len(lines), sum(len(x) for x in lines)))
    for line in lines:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
