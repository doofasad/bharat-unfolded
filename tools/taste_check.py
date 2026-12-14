"""Taste checks that need no model: banned language, and the shape of the story.

From the taste brief, the parts that can be judged from the script alone:

  HARD FAILS  a banned hype phrase; political framing or leader worship; a number no verified fact
              carries (fact_check.py owns the numbers, this owns the words); over length by 10%
  STORY SHAPE a named person or one concrete problem; a real cost or tension; one tangible number,
              not a row of them; an ending that reframes the first line

Every check ships as a WARNING: it prints what it would refuse and exits 0. Pass --hard to block.
The judgement it cannot make, and does not pretend to: whether the story is any good.
Run: python3 tools/taste_check.py episodes/NN [--hard]
"""
import json
import os
import re
import sys

BANNED = [
    "unbelievable", "mind-blowing", "mind blowing", "incredible", "shocking", "game-changer",
    "game changer", "little did they know", "but that's not all", "you won't believe",
    "marvel of engineering", "testament to", "jaw-dropping", "epic", "insane", "crazy",
    "अविश्वसनीय", "अद्भुत", "चौंकाने", "शानदार", "गजब", "कमाल", "धमाका",
]
# Flag-waving and leader worship. A history channel credits engineers, workers and villagers by
# name; it does not credit a party, and it does not turn a structure into a tribute.
POLITICAL = [
    "भाजपा", "कांग्रेस", "bjp", "congress party", "aap", "shiv sena", "dmk", "aiadmk",
    "मोदी", "modi", "नेहरू", "nehru", "गांधी जी", "indira", "इंदिरा", "अमित शाह",
    "जय हिंद", "भारत माता की जय", "वंदे मातरम", "bharat mata ki jai", "vande mataram",
    "सरकार ने कर दिखाया", "प्रधानमंत्री जी",
]
TENSION = [
    "खर्च", "महंग", "मुश्किल", "दिक्कत", "विरोध", "गिर", "हादस", "देरी", "समय से पहले",
    "बाढ़", "कमी", "जोखिम", "नुकसान", "मजदूर", "मेहनत", "रात", "ठंड", "गर्मी",
    "cost", "overrun", "delay", "collapse", "dispute", "protest", "risk", "flood", "shortage",
    "labour", "labor", "died", "death", "struggle", "lost",
]
PROBLEM = ["समस्या", "चुनौती", "problem", "challenge", "no road", "नहीं था", "नहीं थी", "कैसे"]


# A word that binds to the one before it. If a three-word rhythm would start a caption chunk with
# one of these, the line is written so that the screen breaks mid-phrase, which is what the owner
# objected to on 14 Dec 2026. The renderer repairs it by pulling the word back; the writer should
# not need the repair, so this is reported as a warning on the script.
BIND_LEFT = {"का", "की", "के", "को", "में", "से", "पर", "ने", "तक", "और", "या", "कि", "जो", "ही", "भी"}


def phrase_breaks(lines):
    out = []
    for n, line in enumerate(lines, 1):
        words = [w for w in line.split() if w]
        for i in range(3, len(words), 3):
            if words[i] in BIND_LEFT:
                out.append((n, " ".join(words[i - 2:i + 2])))
    return out


def _load(d):
    def j(name):
        p = os.path.join(d, name)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    return j("script.json"), j("meta.json"), j("seed.json")


def _seed(d):
    slug = os.path.basename(os.path.normpath(d))
    p = os.path.join("content", "topics", slug + ".json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return None


def main(d):
    hard = "--hard" in sys.argv
    lines, meta, _ = _load(d)
    seed = _seed(d) or {}
    if not lines:
        print("taste check: no script.json in %s" % d)
        return 0
    text = "\n".join(lines)
    low = text.lower()
    warns = []

    for w in BANNED:
        if w in low:
            warns.append("banned phrase: %r" % w)
    for w in POLITICAL:
        if w in low:
            warns.append("political framing: %r" % w)

    chars = len(re.sub(r"\s", "", text))
    if chars > 750:
        warns.append("script is %d characters, over the 450-750 band by %.0f%%" % (chars, (chars / 750 - 1) * 100))

    # Story shape. A named person is read from the seed's facts as well as the text: this channel
    # names engineers, workers and kings, and a seed that carries a person fact is the evidence.
    person_facts = [f for f in (seed.get("facts") or [])
                    if re.search(r"\b(king|queen|engineer|worker|labourer|mason|architect|built by|designed by|राजा|शिल्पी|मजदूर|इंजीनियर)\b",
                                 (f.get("claim") or ""), re.I)]
    has_person = bool(person_facts) or bool(re.search(r"[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}", text))
    has_problem = any(p in low for p in PROBLEM)
    if not (has_person or has_problem):
        warns.append("no named person and no stated problem: nothing to hang the story on")

    if not any(t in low for t in TENSION):
        warns.append("no cost, obstacle or tension word: this reads as a brochure")

    # The brief bans stacking numbers *in a row*, not using several across the video: three or
    # more numbers inside one sentence is stacking, five across nine lines is a history script.
    nums = re.findall(r"\d+", text)
    if not nums:
        warns.append("no tangible number in the script")
    for sentence in re.split(r"[।.!?\n]+", text):
        k = len(re.findall(r"\d+", sentence))
        if k >= 3:
            warns.append("%d numbers in one sentence: number-stacking (%r)" % (k, sentence.strip()[:60]))

    # The loop: the last story line should answer the first. A closer line ("kal milte hain...")
    # is not part of the story and is not what the viewer loops on.
    story = [l for l in lines if not re.search(r"कल मिलते हैं|फ़ॉलो करें|follow", l, re.I)]
    first, last = story[0], story[-1]
    fw = {w for w in re.findall(r"\w{4,}", first.lower())}
    lw = {w for w in re.findall(r"\w{4,}", last.lower())}
    if not (fw & lw):
        warns.append("last line shares no word with the first: the video does not loop")

    for n, around in phrase_breaks(lines):
        warns.append("line %d breaks mid-phrase at %r: three-word chunks do not land" % (n, around))

    print("taste check: %d warning(s)" % len(warns))
    for w in warns:
        print("WARN " + w)
    if warns and hard:
        print("TASTE: BLOCKED (--hard)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
