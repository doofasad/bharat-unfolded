#!/usr/bin/env python3
"""The search phrase an episode starts from.

The owner's chief-of-staff call of 29 Dec 2026: every episode starts from a phrase people already
type into YouTube, the title carries that phrase word for word including the name of the place or
the thing, and the story underneath stays nameless and yearless as it always was. The name lives
in the title and the search metadata, never in the voiceover.

Two checks, because demand alone is not enough:

  demand   YouTube's own autocomplete offers the phrase for the seed. That is the closest thing to
           evidence of what people type that costs nothing: it is shaped by real query volume,
           unlike every "top searches" list, which is entertainment.

  intent   the top suggestions are about the thing itself. "howrah bridge" returns howrah bridge
           bhojpuri song, howrah bridge song, howrah bridge movie before anything about the bridge:
           the phrase is searched for the wrong reason, and a Short about rivets competes with
           songs and loses. Songs, films, fights, news and jobs in the top suggestions refuse the
           phrase and send the subject back to the shelf.

Usage:
  python3 tools/search_phrase.py suggest "vande bharat"     # what YouTube offers
  python3 tools/search_phrase.py check "vande bharat train" # exit 0 usable, 3 refused
  python3 tools/search_phrase.py --selftest
"""
import json, re, sys, urllib.parse, urllib.request

SUGGEST = ("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=in&q=")
# What a phrase that is searched for the wrong reason looks like in the top suggestions.
WRONG_REASON = re.compile(
    r"\b(song|songs|gaana|gana|movie|film|picture|bhojpuri|video song|status|whatsapp status|"
    r"fight|fights|funny|comedy|meme|memes|prank|news|live|job|jobs|vacancy|result|"
    r"download|ringtone|dj|remix)\b", re.I)
MAX_WRONG = 1          # one stray is noise; two means the phrase belongs to something else


def suggestions(seed, tries=2):
    """What YouTube offers for a seed, in its own order."""
    url = SUGGEST + urllib.parse.quote(seed)
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bharat-unfolded/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            return [s for s in (data[1] if len(data) > 1 else []) if isinstance(s, str)]
        except Exception:                                    # noqa: BLE001 - a miss, not a crash
            continue
    return []


def wrong_reason(offers, top=6):
    """The suggestions that show the phrase is searched for something else."""
    return [s for s in offers[:top] if WRONG_REASON.search(s)]


def usable(offers, top=6):
    """(ok, why). No offers means no demand evidence, which is a refusal, not a pass."""
    if not offers:
        return False, "YouTube offers no suggestion for this seed, so there is no demand evidence"
    bad = wrong_reason(offers, top)
    if len(bad) > MAX_WRONG:
        return False, "the phrase is searched for something else: %s" % "; ".join(bad[:3])
    return True, "ok: %s" % "; ".join(offers[:3])


def title_carries(title, phrase):
    """The title must carry the phrase word for word, ignoring case and spacing."""
    def norm(t):
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower())).strip()
    return bool(phrase) and norm(phrase) in norm(title)


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if not argv:
        print(__doc__)
        return 2
    cmd, arg = argv[0], (argv[1] if len(argv) > 1 else "")
    if cmd == "suggest":
        for s in suggestions(arg):
            print(s)
        return 0
    if cmd == "check":
        offers = suggestions(arg)
        ok, why = usable(offers)
        print(("%s: " % arg) + why)
        return 0 if ok else 3
    print("unknown command %r" % cmd)
    return 2


def selftest():
    # Recorded from live autocomplete on 29 Dec 2026, so the fixtures are what YouTube actually
    # offered rather than what would make the check look good.
    vande = ["vande bharat train", "vande bharat express", "vande bharat", "vande bharat sleeper",
             "vande bharat sleeper coach", "vande bharat kashmir", "vande bharat train kashmir"]
    howrah = ["howrah bridge", "howrah bridge kolkata", "howrah bridge bhojpuri song",
              "howrah bridge song", "howrah bridge video", "howrah bridge movie"]
    metro = ["delhi metro", "delhi metro station", "delhi metro fight", "delhi metro app",
             "delhi metro job vacancy 2026", "delhi metro train"]
    assert usable(vande)[0], "a train phrase with no wrong-reason suggestions must pass"
    assert not usable(howrah)[0], "a phrase whose top suggestions are songs must be refused"
    assert not usable(metro)[0], "a phrase whose top suggestions are fights and jobs must be refused"
    assert not usable([])[0], "no suggestions is no demand evidence, and must not pass"
    assert title_carries("Vande Bharat Train: why it cannot run at full speed", "vande bharat train")
    assert title_carries("Vande Bharat Train - it cannot run at full speed", "vande bharat train")
    assert not title_carries("The train that cannot run at full speed", "vande bharat train")
    print("search phrase selftest: demand needs suggestions, intent refuses songs, films, fights "
          "and jobs, and the title must carry the phrase word for word")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
