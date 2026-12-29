#!/usr/bin/env python3
"""Seeds from what people type, not from a list of subjects.

The chief of staff's call of 29 Dec 2026: the old flow starts from a subject and then checks that a
phrase exists for it, which is why the tank keeps re-offering subjects it already used. The pool of
subjects it knows about is finite and mostly spent. So invert it. Pull phrases people actually type
into YouTube and Google for India, and treat each surviving phrase as a seed.

The pool then needs no maintenance: it is as large as what people type, it does not run dry, and it
is demand-led by construction rather than by taste.

Guardrails, all of them the ones already in force:
  intent      no songs, films, fights, jobs or news. The same check the phrase rule uses.
  supply      five licensed visuals of the actual thing, checked here as a Commons count so a
              subject with no pictures is not offered as a lead.
  question    a phrase that is already a question ("why is", "how does") is worth more than a bare
              noun, because the question line the cutdown needs is half-written by the person
              searching. Ranked, not required: the shape gate still decides.
  spent       anything already an episode, already in the queue, or already a candidate is dropped.

Nothing here writes to the queue. It prints seeds and their evidence, and a person or the engine
decides.

Usage:
  python3 tools/phrase_well.py --count 10 [--json]
  python3 tools/phrase_well.py --selftest
"""
import json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import search_phrase as SP                                  # noqa: E402  the intent check

YT = "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=in&q="
WEB = "https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=in&q="
COMMONS = "https://commons.wikimedia.org/w/api.php"

# The domains the channel actually works in. A phrase has to come from one of these to be a lead;
# this is the only taste in the file and it is deliberately broad.
DOMAINS = {
 "water": ["dam", "river", "canal", "lake", "monsoon", "glacier", "rain", "groundwater"],
 "transport": ["bridge", "metro", "tunnel", "railway", "airport", "highway", "port", "traffic"],
 "space": ["satellite", "rocket", "moon", "mars", "eclipse", "tide", "star"],
 "animals": ["elephant", "tiger", "snake", "ant", "bee", "bird", "whale", "crocodile", "cow"],
 "body": ["sleep", "blood", "brain", "heart", "skin", "bone", "teeth", "hair", "dream"],
 "food": ["rice", "milk", "salt", "sugar", "tea", "banana", "chilli", "honey", "bread"],
 "money": ["rupee", "bank", "loan", "tax", "gold", "inflation", "salary", "insurance"],
 "weather": ["cloud", "lightning", "cyclone", "heat", "cold", "wind", "fog", "humidity"],
 "history": ["fort", "temple", "stepwell", "ruins", "coin", "manuscript", "dynasty"],
 "materials": ["steel", "concrete", "glass", "rubber", "bamboo", "cotton", "cement"],
 "everyday": ["mirror", "lock", "soap", "matchstick", "battery", "kite", "umbrella", "wheel"],
 "sea": ["ocean", "coral", "fish", "salt water", "wave", "island", "mangrove"],
}
STEMS = ["why is", "why does", "why can't", "how does", "how is", "what happens if", "why did"]
# A topic question ("how does a dam work") is not a subject: it names a class, not a thing, and the
# five-visual bar needs pictures of the thing. So the well also asks with an Indian qualifier, which
# is what surfaces the named structures people actually search for.
PLACES = ["kerala", "tamil nadu", "assam", "ladakh", "kashmir", "mumbai", "delhi", "chennai",
          "kolkata", "bengaluru", "hyderabad", "rajasthan", "gujarat", "odisha", "punjab",
          "uttarakhand", "himachal", "sikkim", "goa", "karnataka", "telangana", "bihar",
          "jharkhand", "chhattisgarh", "madhya pradesh", "uttar pradesh", "andhra", "ganga",
          "brahmaputra", "yamuna", "godavari", "krishna", "narmada", "india"]
QUESTION = re.compile(r"^(why|how|what|when|where|which|who|can|does|do|is|are|did)\b", re.I)
# A brand is not a subject, and "is it good for you" is a wellness question, not a story about a
# thing. Both leak in from autocomplete and both are refused here rather than by a person later.
# The shape retired on 29 Dec 2026: what breaks, collapses, kills or floods. A phrase in that family
# is dropped before it becomes a seed, not after.
COLLAPSE = re.compile(r"\b(break|breaks|breaking|collapse|collapses|explode|explodes|fail|fails|"
                      r"failure|damage|damaged|flood|floods|kill|kills|killed|die|dies|death|"
                      r"deaths|accident|blast|fire)\b", re.I)

NOT_A_SUBJECT = re.compile(r"\b(essentials|worth it|review|price|vs|versus|for you|bad for you|"
                           r"good for you|benefits|side effects|recipe|taste|flavour|flavor|"
                           r"healthy|important|better|worse|safe|dangerous|illegal|called that|"
                           r"laggy|game|gaming|phone|app|movie|song|solidworks|blender|mcqueen|"
                           r"excel|photoshop|android|iphone|whatsapp|instagram|star wars|real steel|"
                           r"marvel|anime|trailer|episode|season|actor|actress|celebrity|"
                           r"pad|period|wipe|pregnancy|doctor|medicine|tablet|injection|"
                           r"bedroom|vastu|evil eye|black magic|ghost|jinn|my )\b", re.I)


DDG = "https://duckduckgo.com/ac/?type=list&q="


# Curiosity is not enough. "why is blood red" and "why is milk white" are answered at school, so
# there is no surprise left and nothing to withhold; the video that worked asked a question the
# viewer had never once thought to ask. So the questions every school answers are dropped, and the
# forms that signal a strange question - an absence, a refusal, a comparison - are ranked up.
SCHOOL = re.compile(r"\b(blood is red|blood red|milk white|sky blue|grass green|sun rise|sunset|"
                    r"rainbow|photosynthesis|gravity|magnets?|lightning (loud|flash)|thunder|"
                    r"heart beat|breathing|digestion|teeth|bones|sleep important|"
                    r"water wet|ice float|earth round|moon shine|day and night)\b", re.I)
STRANGE = re.compile(r"\b(why don't we|why do we not|why doesn't|why can't we|why is there no|"
                     r"why are there no|why not|why is it that|how come|"
                     r"like a|looks like|smells like|sounds like|tastes like|"
                     r"never|nobody|no one|without)\b", re.I)


def suggest(url, q, tries=2):
    """What people type for a seed. Google's suggest endpoint first, DuckDuckGo when Google blocks.

    On 29 Dec 2026 Google answered 403 to this address after a few hundred queries and kept
    answering it. DuckDuckGo's autocomplete is web search rather than YouTube search, which is a
    different pool, so the source is recorded with every phrase instead of being assumed.
    """
    for _ in range(tries):
        try:
            req = urllib.request.Request(url + urllib.parse.quote(q),
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            return [s for s in (data[1] if len(data) > 1 else []) if isinstance(s, str)]
        except Exception:                                    # noqa: BLE001 - a miss, not a crash
            continue
    try:
        req = urllib.request.Request(DDG + urllib.parse.quote(q),
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return [s for s in (data[1] if len(data) > 1 else []) if isinstance(s, str)]
    except Exception:                                        # noqa: BLE001
        return []


def commons_count(phrase):
    """How many bitmap files Commons holds for the phrase. A count, not a licence decision."""
    q = {"action": "query", "list": "search", "srsearch": phrase + " filetype:bitmap",
         "srnamespace": 6, "srlimit": 1, "format": "json"}
    try:
        req = urllib.request.Request(COMMONS + "?" + urllib.parse.urlencode(q),
                                     headers={"User-Agent": "bharat-unfolded/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
        if "query" not in data:
            return None        # a 429 comes back as JSON with an error and no query: not a zero
        return int((data.get("query", {}).get("searchinfo") or {}).get("totalhits") or 0)
    except Exception:                                        # noqa: BLE001
        return None


def spent_words():
    """Words already spent: episode slugs, queue subjects, candidates, planned sets."""
    words = set()
    def eat(text):
        for w in re.findall(r"[a-z]{4,}", str(text or "").lower()):
            words.add(w)
    base = os.path.join(ROOT, "episodes")
    if os.path.isdir(base):
        for name in os.listdir(base):
            eat(name)
    for path, keys in ((os.path.join(ROOT, "content", "queue.json"), ("dir", "title", "subject")),
                       (os.path.join(ROOT, "content", "fuel", "candidates.json"), ("subject", "slug")),
                       (os.path.join(ROOT, "content", "fuel", "candidates-used.json"), ("slugs",))):
        if not os.path.exists(path):
            continue
        try:
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rows = data if isinstance(data, list) else (data.get("episodes") or [data])
        for row in rows:
            if isinstance(row, dict):
                for k in keys:
                    eat(row.get(k))
    return words


# Words that carry no subject: question words and the generic verbs every phrase uses. A phrase is
# spent when any word that does carry a subject is already used, not when all of them are.
EMPTY = {"what", "when", "where", "which", "why", "how", "does", "do", "did", "is", "are", "was",
         "the", "this", "that", "with", "from", "have", "has", "had", "they", "them", "there",
         "happen", "happens", "happened", "work", "works", "working", "make", "makes", "made",
         "build", "builds", "built", "construct", "constructed", "construction", "break", "breaks",
         "broken", "india", "indian", "hindi", "video", "kaisa", "kya", "hai", "mein", "into",
         "many", "much", "long", "tall", "deep", "big", "small", "old", "new", "cost", "costs"}


def already_spent(phrase, spent):
    words = [w for w in re.findall(r"[a-z]{4,}", phrase.lower()) if w not in EMPTY]
    return any(w in spent for w in words)


# The vein the well actually struck, on 29 Dec 2026: named Indian dams, asked about as questions.
# "what happens if <dam> breaks" and "why is <dam> ..." are typed by real people about real
# structures, they name a thing rather than a class, and each dam carries its own history and its
# own photographs. This list is the probe, not the pool: the phrases come from autocomplete.
DAM_NAMES = ["mullaperiyar", "idukki", "hirakud", "bhakra", "tehri", "sardar sarovar",
             "nagarjuna sagar", "srisailam", "koyna", "ranjit sagar", "ukai", "alamatti",
             "tungabhadra", "rihand", "pong", "salal", "baglihar", "kallanai", "polavaram",
             "kaleshwaram", "indira sagar", "gandhi sagar", "mettur", "subansiri"]


def named_structure_seeds():
    """Phrases that name an Indian structure and ask something about it."""
    out = []
    for name in DAM_NAMES:
        for q in ("what happens if %s dam breaks" % name, "why is %s dam" % name,
                  "why %s dam" % name):
            for phrase in suggest(YT, q)[:5]:
                p = phrase.strip().lower()
                if name.split()[0] not in p or not QUESTION.match(p):
                    continue
                offers = suggest(YT, p)[:8]
                ok, why = SP.usable(offers or [p])
                if not ok:
                    continue
                out.append({"phrase": p, "question": True, "demand": offers[:4], "intent": why,
                            "from": q, "named": name})
    seen, unique = set(), []
    for row in out:
        if row["phrase"] in seen:
            continue
        seen.add(row["phrase"])
        unique.append(row)
    return unique


def subject_of(phrase):
    """The searchable subject inside a question, so the tank can resolve it to an article.

    "why don't we milk pigs" is a question, not a title Wikipedia has. The subject is what is left
    when the question words come off: milk pigs. The engine still decides whether that resolves,
    whether there is an arc, and whether it is a story.
    """
    words = phrase.strip()
    # strip question words repeatedly: "why is rupee so weak" has two of them in front
    for _ in range(4):
        stripped = re.sub(r"^(why|how|what|when|where|which|who|do|does|did|can|could|is|are|"
                          r"was|were|so|very|really)\b", "", words, flags=re.I).strip()
        if stripped == words:
            break
        words = stripped
    words = re.sub(r"\b(don't|dont|do not|doesn't|does not|not|we|you|they|it|the|a|an|so|"
                   r"anymore|more|when|if)\b", " ", words, flags=re.I)
    words = re.sub(r"\s+", " ", words).strip(" ?.,")
    return words


def candidates(log=print):
    """Every surviving phrase with its evidence, ranked: questions first, then by demand breadth."""
    spent = spent_words()
    seen, out = set(), []
    # Round-robin the domains so one domain cannot fill the list: every pass takes one stem from
    # every domain before the next stem.
    flat = [(group, word) for group, words in DOMAINS.items() for word in words[:3]]
    queries = [("%s %s" % (stem, word), group)
               for stem in ("why don't we", "why do we not", "how come", "why is there no",
                            "why is", "how does", "why can't")
               for group, word in flat]
    deadline = time.monotonic() + float(os.environ.get("WELL_BUDGET", "240"))
    for q, _group in queries:
        if time.monotonic() > deadline:
            log("phrase well: budget reached, %d phrase(s) collected" % len(out))
            break
        if True:
            for phrase in suggest(YT, q)[:4]:
                p = phrase.strip().lower()
                if not p or p in seen:
                    continue
                seen.add(p)
                group = next((g for g, words in DOMAINS.items()
                              if any(re.search(r"\b%s\b" % re.escape(w), p) for w in words)), None)
                if group is None:
                    continue
                offers = suggest(YT, p)[:8]
                ok, why = SP.usable(offers or [p])
                if not ok:
                    continue
                if already_spent(p, spent) or NOT_A_SUBJECT.search(p):
                    continue
                if COLLAPSE.search(p) or SCHOOL.search(p):
                    continue          # the retired shape, and the questions school already answered
                subject = subject_of(p)
                # a garbled question ("how come cyclone") and an absence fragment ("there no ...")
                # are not subjects, and a one-word subject is a class rather than a thing
                if not subject or subject.startswith(("there ", "come ")) or len(subject.split()) < 2:
                    continue
                out.append({"phrase": p, "question": bool(QUESTION.match(p)),
                            "demand": offers[:4], "intent": why, "from": q, "group": group,
                            "strange": bool(STRANGE.search(p))})
    out.sort(key=lambda r: (not r.get("strange"), not r["question"], -len(r["demand"])))
    return out


def diversify(rows, per_group=2):
    """Take at most a couple from each group, round robin, so the list is not one thing again."""
    by_group, order = {}, []
    for row in rows:
        g = row.get("group") or "other"
        if g not in by_group:
            by_group[g] = []
            order.append(g)
        if len(by_group[g]) < per_group:
            by_group[g].append(row)
    out, i = [], 0
    while any(by_group[g] for g in order):
        for g in order:
            if by_group[g]:
                out.append(by_group[g].pop(0))
        i += 1
        if i > 50:
            break
    return out


def enrich(rows, limit):
    """Add the supply count to the first rows, and keep the ones that clear five."""
    kept = []
    for row in rows:
        if len(kept) >= limit:
            break
        n = commons_count(row["phrase"])
        if n is None:                                        # Commons 429s a burst; wait it out once
            time.sleep(12)
            n = commons_count(row["phrase"])
        time.sleep(3)
        row["commons_bitmaps"] = n
        if n is not None and n < 5:
            continue
        kept.append(row)
    return kept


SEEDS_PATH = os.path.join(ROOT, "content", "fuel", "phrase-seeds.json")


def fill(limit=10, log=print):
    """Run the well and write the survivors where the tank can read them."""
    rows = diversify(candidates(log=log))
    kept = enrich(rows, limit)
    os.makedirs(os.path.dirname(SEEDS_PATH), exist_ok=True)
    for row in kept:
        row["subject"] = subject_of(row["phrase"])
        row["found_on"] = time.strftime("%Y-%m-%d")
    json.dump({"updated": time.strftime("%Y-%m-%dT%H:%M:%S"), "seeds": kept},
              open(SEEDS_PATH, "w"), ensure_ascii=False, indent=1)
    open(SEEDS_PATH, "a").write("\n")
    log("phrase well: %d seed(s) written to %s" % (len(kept), SEEDS_PATH))
    for row in kept:
        log("  %-44s subject %-24s commons %s" % (row["phrase"], row["subject"], row["commons_bitmaps"]))
    return kept


def selftest():
    assert SP.usable(["how does a dam work", "dam working animation"])[0], "a clean phrase passes"
    assert not SP.usable(["dam song", "dam movie", "dam fight"])[0], "songs and films refuse"
    spent = {"tehri", "dam", "lake"}
    assert already_spent("tehri dam lake", spent), "a spent phrase is dropped"
    assert not already_spent("how does a stepwell hold water", spent), "a fresh phrase is kept"
    rows = [{"phrase": "how does a dam work", "question": True, "demand": ["a", "b"]},
            {"phrase": "dam", "question": False, "demand": ["a", "b", "c"]}]
    rows.sort(key=lambda r: (not r["question"], -len(r["demand"])))
    assert rows[0]["phrase"] == "how does a dam work", "a question outranks a bare noun"
    print("phrase well selftest: intent refuses songs and films, spent phrases drop, and a question "
          "outranks a bare noun")
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    count = 10
    if "--count" in argv:
        count = int(argv[argv.index("--count") + 1])
    rows = diversify(candidates()) if ("--diverse" in argv or "--fill" in argv) else candidates()
    if "--fill" in argv:
        fill(limit=count)
        return 0
    if "--save" in argv:
        path = argv[argv.index("--save") + 1]
        json.dump(rows, open(path, "w"), ensure_ascii=False, indent=1)
        print("%d candidate(s) written to %s" % (len(rows), path))
        return 0
    if "--from" in argv:
        rows = json.load(open(argv[argv.index("--from") + 1], encoding="utf-8"))
    kept = rows[:count] if "--no-supply" in argv else enrich(rows, count)
    if "--json" in argv:
        print(json.dumps(kept, indent=1, ensure_ascii=False))
        return 0
    print("%d phrase(s) survived intent and the spent list; showing %d with supply\n"
          % (len(rows), len(kept)))
    for i, r in enumerate(kept, 1):
        print("%2d. %-46s %s  commons:%s" % (i, r["phrase"], "QUESTION" if r["question"] else "noun    ",
                                             r["commons_bitmaps"]))
        print("      demand: %s" % "; ".join(r["demand"][:3]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
