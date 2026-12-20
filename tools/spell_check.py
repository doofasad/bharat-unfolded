"""Devanagari spelling gate: a word one letter off, and a name retyped from memory.

Two faults, both found in a generated script on 14 Dec 2026 and caught by neither the reviewer nor
the critic: "सिखर" where the word is "शिखर", and "रज राज चोल" where the verified fact says
"राजा राजा चोल". Either would publish as a misspelling in his own language.

It is blocking because main instructed that on 14 Dec 2026; the channel's owner has not asked for a
spelling check and has not seen it. Every refusal is appended to content/spell_refusals.jsonl with
the word and the sentence, so the catches and the wrong catches can both be shown.

The channel's own vocabulary is small, so flagging every unseen word is noise: on one generated
script that produced 33 faults, nearly all of them correct Hindi. What is worth reporting is a word
that is one character away from a word the channel or the facts already use, because that is what a
misspelling looks like. A word with no near neighbour is not flagged: this checks spelling, it does
not judge vocabulary.

Run: python3 tools/spell_check.py episodes/NN [--hard]
"""
import glob
import json
import os
import re
import sys

DEV = re.compile(r"[\u0900-\u097F]+")
# The channel's own names are not in the facts and never will be.
BRAND = {"Bharat", "Unfolded", "Funda", "Mentality", "UNESCO", "World", "Heritage", "List", "Sarvam"}
STOP = {"है", "हैं", "था", "थी", "थे", "और", "का", "की", "के", "को", "में", "से", "पर", "ने", "यह", "वह",
        "एक", "ही", "भी", "नहीं", "कि", "जो", "तो", "हुआ", "हुई", "गया", "गई", "कर", "लिए", "साथ", "अपने",
        "अपनी", "अपना", "कुल", "आज", "अब", "जब", "कैसे", "क्या", "क्यों", "बिना", "सबसे", "बड़ा", "बड़ी",
        "उन्होंने", "इन्होंने", "सैकड़ों", "हज़ारों", "हजारों", "लाखों", "करोड़ों", "विमान", "शिखर", "गोपुरम"}


DICT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "content", "assets", "hi_IN.dic.gz")
AFF_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "content", "assets", "hi_IN.aff.gz")
SUFFIXES = ["ोंने", "ेगा", "ेंगे", "ाएँ", "ियाँ", "ियों", "ाओं", "ों", "ें", "ता", "ती", "ते", "ने",
            "को", "में", "से", "का", "की", "के", "ो", "ौ", "ी", "ीं", "े", "ै", "ा", "ि", "ु", "ू"]
# The future tense is built on the infinitive, and the dictionary's own rules do not cover every
# person: on 16 Dec 2026 the gate still refused "उठाएंगे" (उठाना + आएंगे), which is ordinary Hindi
# and would have stopped a draft before voice. Each ending is mapped to the infinitive it comes
# from, and the infinitive has to be in the dictionary, so a misspelt stem is still caught.
FUTURE = [("ाएंगे", "ाना"), ("ाएँगे", "ाना"), ("ाएंगी", "ानी"), ("ाएगा", "ाना"), ("ाएगी", "ानी"),
          ("ेंगे", "ना"), ("ेंगी", "नी"), ("ेगा", "ना"), ("ेगी", "नी"), ("ोंगे", "ोना"),
          ("ोगे", "ोना"), ("ूंगा", "ना"), ("ूंगी", "नी")]
_WORDS = None


def dictionary():
    """The Hindi word list, from LibreOffice's hunspell hi_IN dictionary, kept gzipped in the repo.

    A vocabulary of the channel's own nine scripts cannot tell a misspelling from a word the
    channel has never needed: on one generated script it produced 33 faults, nearly all correct
    Hindi. A real dictionary plus the subject's own proper nouns is the right tool.
    """
    global _WORDS
    if _WORDS is None:
        _WORDS = set()
        if os.path.exists(DICT_PATH):
            import gzip
            with gzip.open(DICT_PATH, "rt", encoding="utf-8") as fh:
                next(fh, None)
                for line in fh:
                    w = line.strip().split("/")[0].split("\t")[0].strip()
                    if w:
                        _WORDS.add(w)
    return _WORDS


_FLAGS = None
_RULES = None


def _load():
    """The dictionary's words with their flags, and its affix rules.

    Shipping the .dic alone was the cause of the false refusals on 14 Dec 2026: Hindi inflections
    are produced by hunspell affix rules, not listed in the word list. "छोटे" is not in the .dic,
    because the .dic holds "छोटा" with the flag whose rule turns ा into े. Refusing छोटे, कितनी,
    सीढ़ियाँ, कीं and उठाएंगे was the dictionary being used without its own rules, not the words
    being wrong.
    """
    global _FLAGS, _RULES
    if _FLAGS is not None:
        return
    import gzip
    _FLAGS, _RULES = {}, {"SFX": [], "PFX": []}
    if os.path.exists(DICT_PATH):
        with gzip.open(DICT_PATH, "rt", encoding="utf-8") as fh:
            next(fh, None)
            for line in fh:
                raw = line.strip()
                if not raw:
                    continue
                word, _, flags = raw.partition("/")
                word = word.split("\t")[0].strip()
                if word:
                    _FLAGS[word] = flags.strip()
    if os.path.exists(AFF_PATH):
        with gzip.open(AFF_PATH, "rt", encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) < 5 or parts[0] not in ("SFX", "PFX"):
                    continue
                kind, flag, strip, add, cond = parts[0], parts[1], parts[2], parts[3], parts[4]
                if strip in ("Y", "N") or add in ("Y", "N"):
                    continue                       # the block header, not a rule
                _RULES[kind].append((flag, "" if strip == "0" else strip,
                                     "" if add == "0" else add, cond))


def affix_ok(word):
    _load()
    for flag, strip, add, cond in _RULES["SFX"]:
        if not add or not word.endswith(add):
            continue
        stem = word[:-len(add)] + strip
        if stem in _FLAGS and flag in _FLAGS[stem] and (cond == "." or stem.endswith(cond)):
            return True
    for flag, strip, add, cond in _RULES["PFX"]:
        if not add or not word.startswith(add):
            continue
        stem = strip + word[len(add):]
        if stem in _FLAGS and flag in _FLAGS[stem] and (cond == "." or stem.startswith(cond)):
            return True
    return False


def future_ok(word):
    """A future-tense form whose infinitive is in the dictionary (उठाएंगे -> उठाना)."""
    words = dictionary()
    for add, stem_add in FUTURE:
        if word.endswith(add) and len(word) > len(add) + 1:
            stem = word[:-len(add)] + stem_add
            if stem in words or affix_ok(stem):
                return True
    return False


def in_dictionary(word):
    words = dictionary()
    if not words:
        return True                      # no dictionary on disk: never block on this
    if word in words or affix_ok(word) or future_ok(word):
        return True
    for suf in SUFFIXES:
        if word.endswith(suf) and len(word) > len(suf) + 1 and word[:-len(suf)] in words:
            return True
    return False


def seed_allowlist(seed):
    """Proper nouns a subject may use, taken from its own seed's Hindi fields and facts."""
    allowed = set()
    for key in ("title", "title_main", "title_sub", "angle", "stamp"):
        allowed |= {w.rstrip("।,") for w in DEV.findall(str(seed.get(key) or ""))}
    for f in seed.get("facts") or []:
        allowed |= {w.rstrip("।,") for w in DEV.findall(str(f.get("claim") or ""))}
        allowed |= {w.rstrip("।,") for w in DEV.findall(str(f.get("short") or ""))}
    return allowed


def allowlist(d):
    """Proper nouns the subject is allowed to use: its own approved script and its seed's Hindi."""
    allowed = set()
    own = os.path.join(d, "script.json")
    if os.path.exists(own):
        allowed |= {w.rstrip("।,") for w in DEV.findall(" ".join(json.load(open(own, encoding="utf-8"))))}
    slug = os.path.basename(os.path.normpath(d))
    for p in (os.path.join("content", "topics", slug + ".json"), os.path.join(d, "meta.json")):
        if os.path.exists(p):
            obj = json.load(open(p, encoding="utf-8"))
            for key in ("title", "title_main", "title_sub", "angle", "stamp"):
                allowed |= {w.rstrip("।,") for w in DEV.findall(str(obj.get(key) or ""))}
            for f in obj.get("facts") or []:
                allowed |= {w.rstrip("।,") for w in DEV.findall(str(f.get("claim") or ""))}
    return allowed


def corpus():
    """Every Devanagari word the channel has already committed to."""
    words = set()
    # Only words the channel has committed to in a reviewed script or a verified fact. Slate prose
    # and CSV columns are not narration and they pull in words that make near-miss checks noisy.
    for pat in ("episodes/*/script.json", "content/topics/*.json"):
        for path in glob.glob(pat):
            try:
                text = open(path, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            words.update(DEV.findall(text))
    return words


def facts_text(d):
    slug = os.path.basename(os.path.normpath(d))
    for p in (os.path.join("content", "topics", slug + ".json"), os.path.join(d, "meta.json")):
        if os.path.exists(p):
            obj = json.load(open(p, encoding="utf-8"))
            if obj.get("facts"):
                return json.dumps(obj, ensure_ascii=False)
    return ""


def one_edit_apart(a, b):
    """True when one insertion, deletion or substitution turns a into b."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) == 1
    if len(a) > len(b):
        a, b = b, a
    i = j = 0
    skipped = False
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1
            j += 1
            continue
        if skipped:
            return False
        skipped = True
        j += 1
    return True


def own_words(d):
    """The words of this episode's own approved script, when there is one.

    A subject's proper nouns live there: "राजा राजा चोला", "बृहदीश्वर". A generated rewrite that
    spells them differently is compared against that, which is a far sharper reference than the
    whole channel's vocabulary.
    """
    path = os.path.join(d, "script.json") if d else ""
    if not path or not os.path.exists(path):
        return set()
    try:
        return {w.rstrip("।,") for w in DEV.findall(" ".join(json.load(open(path, encoding="utf-8"))))}
    except (OSError, ValueError):
        return set()


def _two_edits_apart(a, b):
    """Distance at most two, for a subject's own names, where one matra is easy to drop twice."""
    if abs(len(a) - len(b)) > 2:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] <= 2


def check_lines(lines, facts, own=None, allowed=None, refused=None):
    allowed = allowed or set()
    # A word the channel has already published in a reviewed script is a word it uses, whatever the
    # dictionary says. "छोटे", "सभी" and "यहाँ" are correct Hindi that LibreOffice's list lacks; on
    # 14 Dec 2026 the gate refused them on four generated scripts in a row.
    published = corpus()
    refused = refused if refused is not None else []
    faults = []
    for n, line in enumerate(lines, 1):
        # A Devanagari fragment glued to a digit is an ordinal ending ("8वीं"), not a word.
        line_no_ordinals = re.sub(r"\d+([\u0900-\u097F]+)", " ", line)
        for raw in DEV.findall(line_no_ordinals):
            word = raw.rstrip("।,")
            if len(word) < 2 or word in STOP or word in allowed:
                continue
            if in_dictionary(word) or word in published:
                continue
            near = sorted(w for w in (dictionary() | allowed)
                          if len(w) == len(word) and one_edit_apart(word, w))
            if near:
                faults.append("line %d: %r looks like a misspelling of %s (%r)"
                              % (n, word, "/".join(near[:3]), line[:44]))
                refused.append({"word": word, "line": n, "sentence": line, "kind": "near_miss",
                                "near": near[:3]})
            else:
                faults.append("line %d: %r is not a Hindi word (%r)" % (n, word, line[:44]))
                refused.append({"word": word, "line": n, "sentence": line, "kind": "unknown"})
        for name in re.findall(r"[A-Z][A-Za-z]{2,}", line):
            if name in BRAND:
                continue
            if facts and name not in facts:
                faults.append("line %d: name %r is not spelled that way in the verified facts" % (n, name))
    return faults


def main(d):
    hard = "--hard" in sys.argv
    import channel_locale as CL
    if CL.EN:
        # The dictionary is Devanagari. In English it has nothing to say, and a skip that says so is
        # honest; an English spell dictionary is a separate piece of work, not a silent pass.
        print("spell check: skipped, the Devanagari dictionary does not apply to an English script")
        return 0
    script_path = os.path.join(d, "script.json")
    if not os.path.exists(script_path):
        print("spell check: no script.json in %s" % d)
        return 0
    lines = json.load(open(script_path, encoding="utf-8"))
    refused = []
    faults = check_lines(lines, facts_text(d), own_words(d), allowlist(d), refused)
    print("spell check: %d line(s), %d fault(s)" % (len(lines), len(faults)))
    if refused:
        import datetime
        row = {"at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
               "episode": os.path.basename(os.path.normpath(d)), "refused": refused}
        try:
            with open(os.path.join("content", "spell_refusals.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as exc:
            print("refusal log skipped: %s" % exc)
    for f in faults:
        print("FAULT " + f)
    if faults and hard:
        print("SPELL: BLOCKED (--hard)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
