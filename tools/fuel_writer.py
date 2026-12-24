"""The writer writes the title and the angle. Code checks them.

The engine stops at a clean arc: a cause sentence, a consequence sentence, both dated, both
sourced, the consequence carrying a toll or a physical extent. That is structured input. Prose is
the writer's job, because prose is what the writer is for and the owner's whole style decision was
that the model writes.

The rule that keeps it honest is the owner's own: a model proposes, code checks. Every number in
the title or the angle has to trace to a fact in the seed, the angle has to carry the human or
physical cost, and if the writer's draft fails that it is rejected with the reason and tried once
more. It is never patched into shape by a template.

Writer: Gemini's free tier when GEMINI_API_KEY is set. Without a key the engine takes a stub
(used by the tests) and says so in the seed record.
"""
import json
import os
import re
import sys
import urllib.request

GEMINI = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s")
MODEL = "gemini-2.0-flash"
SUFFIX = " | Bharat Unfolded #Shorts"
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


class WriterUnavailable(Exception):
    """No writer: no key, and no stub."""


def brief(arc, subject):
    """What the writer is given: the story's two ends, plainly, and the rules of the house."""
    return (
        "You write the title and the one-sentence angle for a YouTube Short in the series "
        "Bharat Unfolded. The series is about small causes with very large consequences.\n\n"
        "Subject: %s\n\n"
        "The cause: %s\n"
        "The consequence: %s\n\n"
        "Rules:\n"
        "- The angle is ONE sentence, sayable in one breath: the small cause, then the large "
        "consequence. It must carry the number of people hurt or killed, or the physical extent.\n"
        "- The title leads with the consequence, is plain English, at most 62 characters before "
        "the series suffix, and makes a stranger stop scrolling without the thumbnail.\n"
        "- Use no fact, number or name that is not in the two sentences above.\n"
        "- No Hindi, no Devanagari, no clickbait you cannot support.\n\n"
        'Reply with JSON only: {"title": "...", "angle": "..."}'
        % (subject, arc["cause"]["claim"], arc["consequence"]["claim"])
    )


def _call_gemini(text, key, timeout=60):
    body = json.dumps({"contents": [{"parts": [{"text": text}]}]}).encode()
    req = urllib.request.Request(GEMINI % (MODEL, key), data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    return json.loads(raw)


def draft(arc, subject, stub=None, key=None, note=None):
    """(title, angle, writer) - the writer's words, or the stub's, with the writer named."""
    if stub:
        return stub.get("title", ""), stub.get("angle", ""), "stub"
    key = key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise WriterUnavailable("no GEMINI_API_KEY and no stub: the engine does not write prose "
                                "itself")
    out = _call_gemini(brief(arc, subject), key)
    return out.get("title", ""), out.get("angle", ""), "gemini:" + MODEL


def check(title, angle, facts, arc):
    """Every claim in the title and the angle must trace to a fact. Returns the problems."""
    bad = []
    title = (title or "").strip()
    angle = (angle or "").strip()
    if not title or not angle:
        return ["the writer returned no title or no angle"]
    for text, label in ((title, "title"), (angle, "angle")):
        if re.search(r"[\u0900-\u097F]", text):
            bad.append("%s carries Devanagari" % label)
        if not text.isascii():
            bad.append("%s is not ASCII" % label)
    if len(title) + len(SUFFIX) > 90:
        bad.append("the title runs past 90 characters with the series suffix")
    if len(re.findall(r"[.!?]\s", angle)) > 0:
        bad.append("the angle is more than one sentence")
    if len(angle) > 220:
        bad.append("the angle runs past 220 characters")

    # every number has to exist in the seed
    known = set()
    for f in facts:
        known.update(NUMBER.findall(str(f.get("value", ""))))
        known.update(NUMBER.findall(str(f.get("claim", ""))))
    for side in ("cause", "consequence", "before"):
        part = arc.get(side) or {}
        if part.get("year"):
            known.add(str(part["year"]))
        known.update(NUMBER.findall(part.get("claim", "")))
    known = {n.replace(",", "") for n in known}
    for text, label in ((title, "title"), (angle, "angle")):
        for n in NUMBER.findall(text):
            if n.replace(",", "") not in known:
                bad.append("%s says %s, which is in no fact in the seed" % (label, n))

    # the angle must carry the consequence's own magnitude
    cons = arc.get("consequence") or {}
    toll = cons.get("toll") or 0
    magnitude = str(cons.get("magnitude") or "").strip()
    cls = cons.get("class") or ""
    if toll:
        if not any(n.replace(",", "") == str(toll) for n in NUMBER.findall(angle)):
            bad.append("the angle does not carry the toll of %d" % toll)
    elif magnitude and magnitude.replace(",", "") not in angle.replace(",", ""):
        bad.append("the angle does not carry the %s (%s)" % (cls or "magnitude", magnitude))
    elif not magnitude and cls not in ("banned or withdrawn",):
        bad.append("the consequence (%s) carries no magnitude for the angle to state" % (cls or "?"))
    return bad


def main(argv):
    """Test hook: python3 tools/fuel_writer.py content/seeds/fuel/NN.json [--stub stub.json]"""
    seed = json.load(open(argv[1], encoding="utf-8"))
    stub = json.load(open(argv[argv.index("--stub") + 1])) if "--stub" in argv else None
    title, angle, who = draft(seed["arc"], seed["register"]["title"], stub=stub)
    problems = check(title, angle, seed["facts"], seed["arc"])
    print(json.dumps({"writer": who, "title": title, "angle": angle, "problems": problems},
                     indent=1, ensure_ascii=False))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
