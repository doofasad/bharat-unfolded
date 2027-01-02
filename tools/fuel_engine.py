#!/usr/bin/env python3
"""The fuel tank: seeds that already pass the pipeline's own gates, built from cited articles.

The queue kept filling with subjects that then failed the pipeline's own rules, and a recheck of
all 43 blocked rows freed none of them. The cause was the order of work: a subject was proposed
first and its support hunted afterwards. This engine runs the other way round.

  1. start from an article that already carries its citations
  2. pull claims out of it with the references they sit next to, and keep a claim only when two
     different publishers carry its figure on the live page
  3. build the media set in the owner's priority order: licensed video, real photographs, a
     labelled illustration only where nothing real exists
  4. run the candidate through the production compiler's own checks (tools/seed_from_sheet.py
     check_episode, photo_supply.assess, licence_policy) and the pre-draft gate
     (tools/seed_preflight.py) BEFORE writing anything
  5. write only what passed, as proposed; discard the rest with the reason it failed

It never posts, never edits another row, and never touches the production workflows. Its own
workflow, its own state, its own failure domain.

Usage:
  python3 tools/fuel_engine.py                     # top the buffer up, write seeds
  python3 tools/fuel_engine.py --dry-run           # build and gate, write nothing
  python3 tools/fuel_engine.py --candidate Velcro  # one named article
  python3 tools/fuel_engine.py --target outbox     # write portable files instead of the queue
"""
import datetime
import json
import signal
import time
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fuel_apply as FA              # noqa: E402
import fuel_facts as FF              # noqa: E402
import fuel_hooks as FH              # noqa: E402
import fuel_media as FM              # noqa: E402
import fuel_sources as FS            # noqa: E402
import fuel_spec as FSPEC            # noqa: E402  the pinned gate spec, read-only
import seed_from_sheet as SFS        # noqa: E402  the production compile gate

ROOT = os.path.dirname(HERE)
FUEL = os.path.join(ROOT, "content", "fuel")
CONFIG = os.path.join(FUEL, "config.json")
STATE = os.path.join(FUEL, "state.json")
DISCARDS = os.path.join(FUEL, "discards.jsonl")
CANDIDATES = os.path.join(FUEL, "candidates.json")
CANDIDATES_USED = os.path.join(FUEL, "candidates-used.json")
REQUIRED = ("slug", "subject", "cause", "consequence", "cause_year", "consequence_year",
            "primary_source", "commons_note")
RECORDS = os.path.join(FUEL, "seeds")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

STOP = set("""a an the of in on at to for from by with and or but as is was were are be been being
its it this that these those his her their they he she we you i not no into over under after before
which who whom whose what when where how than then so such also more most other some any all""".split())

PILLARS = (
    (r"medic|drug|vaccin|disease|surg|antibiot|anesthe|pharma|hospital|patient|radium|radiation|"
     r"poison|toxic|health|occupational", "medicine"),
    (r"food|drink|cuisine|beverage|confection|cookie|chip|breakfast", "food"),
    (r"transport|rail|aviation|aircraft|bridge|road|ship|maritime|vehicle|tunnel", "transport"),
    (r"energy|power station|electric|nuclear|oil|coal|petrol", "energy"),
    (r"water|dam|irrigation|flood|cholera|sanitation", "water"),
    (r"law|legal|court|regulation|patent|act of", "law"),
    (r"financ|bank|money|econom|currency|market", "finance"),
)


class TimedOut(Exception):
    """One candidate took longer than its slice; it is dropped, not the run."""


class Unresolved(Exception):
    """The subject did not resolve to a page. Unprocessed, not spent: it comes back next run."""


class Discard(Exception):
    """A candidate that cannot clear the bar, with the one reason it could not."""


def today():
    return datetime.datetime.now(IST).strftime("%Y-%m-%d")


def now():
    return datetime.datetime.now(IST).isoformat(timespec="seconds")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def ascii_only(text):
    text = (text or "").replace("\u2013", "-").replace("\u2014", "-").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u00a0", " ")
    return re.sub(r"[^\x20-\x7e]", "", text)


def tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 2}


def dup_index(root):
    """Everything a new subject must not repeat: the register, the sheet, the queue, the topics."""
    seen = []

    def add(label, *texts):
        t = set()
        for x in texts:
            t |= tokens(x)
        if t:
            seen.append((label, t))

    for path, cols in ((os.path.join(root, "docs", "seed-register.csv"), ("slug", "title", "aliases")),
                       (os.path.join(root, "content", "seeds", "episodes.csv"), ("slug", "title", "title_main")),
                       (os.path.join(root, "content", "queue.json"), ("dir", "title"))):
        if path.endswith(".csv"):
            import csv
            try:
                with open(path, encoding="utf-8-sig", newline="") as f:
                    for row in csv.DictReader(f):
                        add(row.get("slug") or row.get("dir"), *[row.get(c, "") for c in cols])
            except OSError:
                continue
        else:
            q = load(path, {"episodes": []})
            for e in q.get("episodes") or []:
                add(e.get("dir", ""), e.get("title", ""))
    topics = os.path.join(root, "content", "topics")
    if os.path.isdir(topics):
        for name in os.listdir(topics):
            if name.endswith(".json"):
                add(name, load(os.path.join(topics, name), {}).get("title", ""))
    return seen


def duplicate_of(title, seen):
    """The row this subject repeats, or None. Near-duplicates count: same story, another name."""
    t = tokens(title)
    if not t:
        return None
    for label, other in seen:
        if not other:
            continue
        overlap = len(t & other) / float(min(len(t), len(other)))
        if overlap >= 0.6:
            return label
    return None


def next_slug(root):
    """The next NN- number in the identity register, so a new subject never reuses a number."""
    top = 0
    for shelf in ("content/seeds/fuel", "content/fuel/seeds"):
        d = os.path.join(root, shelf)
        for name in (os.listdir(d) if os.path.isdir(d) else []):
            m = re.match(r"^(\d{2})-", name)
            if m:
                top = max(top, int(m.group(1)))
    for path in (os.path.join(root, "docs", "seed-register.csv"),
                 os.path.join(root, "content", "seeds", "episodes.csv")):
        try:
            with open(path, encoding="utf-8-sig") as f:
                for m in re.finditer(r"^(\d{2})-", f.read(), re.M):
                    top = max(top, int(m.group(1)))
        except OSError:
            continue
    return top + 1


def pillar_of(art):
    hay = " ".join(art.get("categories") or []) + " " + art["title"]
    for pattern, name in PILLARS:
        if re.search(pattern, hay, re.I):
            return name
    return "science"


def pick_facts(facts, must=()):
    """Three to six facts: at least two about people, and at most one bare measurement.

    The compile gate refuses a seed with more than one fact that is a bare measurement or an
    administrative note, so the ceiling is enforced here too, and a fact the change depends on
    counts against it rather than being added on top.
    """
    facts = [f for f in facts if f.get("corroborated", True)]
    stake = [f for f in facts if f["stake"]]
    if len(stake) < 2:
        raise Discard("only %d fact(s) name people or a consequence; the compile gate needs two"
                      % len(stake))
    def tidy(f):
        return ". " not in f["claim"].strip().rstrip(".") and len(f["claim"]) <= 190
    stake = sorted(stake, key=lambda f: (not tidy(f), -int(bool(f["year"]))))
    dated = [f for f in stake if f["year"]]
    bare = [f for f in facts if not f["stake"]]
    chosen, seen, bare_used = [], set(), 0
    for f in [x for x in facts if x["claim"] in must] + dated + stake + bare:
        if f["claim"] in seen:
            continue
        if not f["stake"]:
            if bare_used >= 1:
                continue
            bare_used += 1
        seen.add(f["claim"])
        chosen.append(f)
        if len(chosen) >= 6:
            break
    if len(chosen) < 3:
        raise Discard("only %d usable fact(s), the compile gate needs three" % len(chosen))
    return chosen


CHANGE = re.compile(
    r"\b(began|started|discovered|invented|introduced|launched|opened|collapsed|failed|exploded|"
    r"infected|cured|replaced|banned|passed|ruled|agreed|signed|built|completed|switched|became|"
    r"turned|led to|resulted in|caused|prompted|forced|sparked|triggered|adopted|approved|"
    r"established|founded|set up|abolished|ended|stopped|reduced|rose|fell|grew|spread)\b", re.I)
RESULT = re.compile(
    r"\b(died|killed|injured|compensat|settlement|verdict|ruled|ban|banned|law|act\b|standard|"
    r"replaced|cleaned up|remediated|survived|recovered|cured|saved|lives|health|safety|"
    r"regulation|required|improved|reduced|fell|rose)\b", re.I)
DAMAGE = re.compile(r"\b(collapsed|collapse|destroyed|demolished|flattened|burned|burnt|"
                    r"flood|flooded|contaminated|poisoned|sank|sunk|wrecked|swept away|"
                    r"blew|blast|explosion|exploded)\b", re.I)
STATE_WORD = re.compile(
    r"\b(was|were|had|remained|only|without|could not|lacked|suffered|died|killed|ill|poor|short|"
    r"absent|common|unknown|unproven|unexplained|no cure|no treatment|no law|no standard)\b", re.I)


SUBORDINATE = re.compile(r"^\s*(because|although|though|while|whereas|if|when|since|as)\b", re.I)
RESEARCH = re.compile(r"\b(radar|survey|archaeolog\w*|researchers?|historians?|study|studies|"
                      r"excavation|investigat\w*|identified|analysis|analysed|reported|records? show|"
                      r"estimates?)\b", re.I)
STATE_WORD_ARC = re.compile(r"\b(was|were|had|stood|held|contained|operated|remained|served|"
                            r"housed|carried|only|no|without|lacked)\b", re.I)


def usable_cause(f):
    """A cause sentence states a physical act in its own main clause, and is not cut in half."""
    c = (f.get("claim") or "").strip()
    if len(c) < 20 or len(c) > 240:
        return False
    if SUBORDINATE.match(c):
        return False
    if re.search(r"\b[A-Z]\.$", c):
        return False
    return True


def usable_state(f):
    """A before-state describes how things stood, not a later study of them."""
    c = (f.get("claim") or "").strip()
    if not STATE_WORD_ARC.search(c):
        return False
    if RESEARCH.search(c) and not re.search(r"\b(was|were|had|stood|held|contained)\b", c, re.I):
        return False
    return True


WARNING = re.compile(r"\b(warned|warnings?|wrote (?:repeatedly|again|to)|raised (?:concerns?|"
                     r"objections?)|concerns? (?:were|was) raised|complained|alerted|flagged|"
                     r"protested|objected|recommended|advised|pointed out|requested (?:that|"
                     r"changes?)|urged|insisted|cabled|telegraphed)\b", re.I)
IGNORED = re.compile(r"\b(ignored|dismissed|not passed on|never passed|failed to (?:act|forward|"
                     r"inform|report|stop)|did not act|took no action|\bminor\b|no cause for "
                     r"concern|overruled|rejected|brushed (?:off|aside)|disregarded|unheeded|"
                     r"downplayed|paid no attention)\b", re.I)
ADMIN = re.compile(r"\b(demoted|replaced as|appointed|promoted|resigned|elected|hired|laid off|"
                   r"cut production|production cut|purchased|acquired|sold|merged|renamed|"
                   r"reorganized|restructured|takeover|bought|compensated|settled)\b", re.I)
CONDITION = re.compile(r"\b(design|load|weight|span|crew|staffing|capacity|condition|structure|"
                       r"structural|material|steel|rivets?|concrete|training|pressure|valve|"
                       r"system|plan|schedule|budget|inspection|maintenance|standard|procedure|"
                       r"permit|licence|license|supervision|safety|weather|temperature|wind|rain|"
                       r"water|soil|foundation|pipe|tank|reactor|seal|weld|bolts?|gusset|foam|"
                       r"insulation|alarm|backup|corrosion|treated|untreated|flow|sandwich|"
                       r"traffic|speed|height|depth|stock|supply|reserve)\b", re.I)
STOP = set("""the and for with from that this were was had has have are been being into onto over
under after before during while when where which who whom whose their there these those they them
its not but also than then more most less least about above below between through against
said says would could should will shall may might must can did does done made make makes""".split())


def _words(text):
    return set(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{3,}", text or "")
               if w.lower() not in STOP)


def anchored(fact, after, subject):
    """Does the cause share the subject with the consequence it is supposed to explain?"""
    here = _words(fact["claim"])
    there = _words(after["claim"]) | _words(subject or "")
    return bool(here & there)


# An act that opens, renames, sells or staffs a thing is not the act that broke it. These sentences
# reach the cause classifier on their verbs (began, started, opened) and then explain nothing: a plant
# opening in 1980 is not why gas escaped from it in 1984. On 25 Dec 2026 four of ten discarded
# candidates died on "no sourced cause" and the arcs that were assembled had this shape.
ADMIN_CAUSE = re.compile(r"\b(renamed|appointed|promoted|demoted|acquired|purchased|sold|merged|"
                         r"hired|laid off|elected|resigned|compensated|settled|awarded|inaugurated|"
                         r"incorporated|founded|established|opened|commenced (?:commercial )?"
                         r"(?:operations|production)|began (?:commercial )?(?:operations|production)|"
                         r"started (?:commercial )?(?:operations|production)|cut production|"
                         r"expanded|expanding|doubled (?:its )?(?:capacity|output))\b", re.I)


def explains(cause, after, subject):
    """Can this dated act actually produce this consequence? Returns (ok, why not).

    anchored() only asks whether two sentences are about the same thing, and that is how an opening
    date becomes the cause of a disaster: both mention the plant, so the plant opening explains the
    gas that killed 2,500 people. Plausibility is three refusals, and none of them is a new bar on
    the story: the act has to be physical rather than administrative, it cannot be the consequence
    restated, and it has to be about the same thing as the consequence.
    """
    claim = cause.get("claim") or ""
    if ADMIN_CAUSE.search(claim):
        return False, "an administrative act (opening, renaming, sale or staffing), not the act " \
                      "that produced the consequence"
    if same_event(cause, after):
        return False, "the cause is the consequence restated"
    if not anchored(cause, after, subject):
        return False, "the cause is about something else than the consequence"
    return True, ""


def same_event(a, b):
    """Two sentences about the same event: one cannot be the cause of the other."""
    wa, wb = _words(a["claim"]), _words(b["claim"])
    if not wa or not wb:
        return False
    return len(wa & wb) / float(min(len(wa), len(wb))) >= 0.5


def warning_pair(rest, after, subject):
    """The shape this channel is made of: someone warned, and the warning was not acted on.

    Returns (warning_fact, failure_fact) or None. The failure is the cause; the warning is kept
    beside it, because the story is the pair and not either sentence alone.
    """
    warned = [f for f in rest if WARNING.search(f["claim"]) and not f.get("toll")]
    failed = [f for f in rest if IGNORED.search(f["claim"]) and not f.get("toll")]
    best = None
    for w in warned:
        for x in failed:
            if w is x:
                continue
            if x["year"] > after["year"]:
                continue
            if not (anchored(x, after, subject) or anchored(w, after, subject)):
                continue
            score = (w["year"] <= x["year"], bool(w.get("corroborated", True)),
                     bool(x.get("corroborated", True)), x["year"])
            if best is None or score > best[0]:
                best = (score, w, x)
    return (best[1], best[2]) if best else None


STATE_VERB = re.compile(r"\b(called for|specified|required|designed|built|constructed|used|"
                        r"carried|ran|allowed|permitted|consisted|comprised|measured|weighed|"
                        r"stood|sat|lay|held|contained|operated|relied on|depended on)\b", re.I)


def condition_state(fact):
    """A before-state is how the thing stood: its design, load, crew, condition. Not a promotion."""
    claim = fact.get("claim") or ""
    if ADMIN.search(claim):
        return False
    if not (STATE_WORD_ARC.search(claim) or STATE_VERB.search(claim)):
        return False
    if CONDITION.search(claim):
        return True
    # A sentence that states how the thing stood is a before-state even when it uses none of the words
    # on the condition list above. "Union Carbide built the plant in 1969" and "the plant was built to
    # make pesticides" both describe the thing before the cause; the list saw only "built" and refused
    # them, so on 26 Dec 2026 Bhopal died twice at "nothing dated before the cause in 1984 describes how
    # the thing stood", with sixteen dated events and fourteen carried facts in the article. What is left
    # is the rule itself: a state or a construction of the thing, never a promotion, a sale or a study.
    return bool(STATE_WORD_ARC.search(claim) or STATE_VERB.search(claim))


def attach_undated_consequences(facts, subject=""):
    """Give a toll sentence the year of the event it belongs to.

    A toll is stated once, in a sentence with no date of its own: "The gas that escaped killed about
    2,500 people." The date is in the sentence beside it, about the same incident. arc() needs a dated
    consequence, so those sentences were invisible, and on 26 Dec 2026 the Bhopal pack - 38 facts, 24
    carried, sixteen dated events - had no dated fact carrying the disaster's toll at all. The arc
    then fell back to whatever toll-shaped number it could find (a year, then a man's age) and the
    refusal blamed a before-state that was never the problem. A diagnostic run is what showed this.

    The attachment is deliberately narrow: an undated consequence joins a dated fact only when they
    share at least two content words, so a toll cannot be moved onto an unrelated incident in the same
    article. It is marked year_derived, which arc() already prefers against when choosing a
    before-state, and the fact is otherwise untouched.
    """
    dated = [f for f in facts if f.get("year")]
    if not dated:
        return facts
    for f in facts:
        if f.get("year") or not f.get("consequence"):
            continue
        here = _words(f.get("claim") or "")
        best = None
        for d in dated:
            shared = len(here & _words(d.get("claim") or ""))
            if shared >= 2 and (best is None or shared > best[0]):
                best = (shared, d)
        if best:
            f["year"] = best[1]["year"]
            f["year_derived"] = True
            f["year_from"] = (best[1].get("claim") or "")[:80]
    return facts


def question_arc(facts, subject, phrase, answer):
    """The arc fields the rest of the engine reads, from the question shape rather than a collapse."""
    dated = [f for f in facts if f.get("year")]
    dated.sort(key=lambda f: f["year"])
    before = dated[0]
    after = next((f for f in dated if (f.get("claim") or "").strip() == (answer or "").strip()), dated[-1])
    return {
        "shape": "question",
        "question": phrase,
        "before": {"claim": before.get("claim") or "", "year": before.get("year")},
        "cause": {"claim": answer, "year": after.get("year")},
        "consequence": {"claim": answer, "year": after.get("year"), "toll": 0, "extent": None},
        "y0": before.get("year"),
        "duration": max(0, (after.get("year") or 0) - (before.get("year") or 0)),
    }


def arc(facts, subject=""):
    """The change as structured input for the writer: a cause and a consequence, both dated.

    Three rules are hard, because a seed that breaks them is worse than no seed: the cause is
    dated at or before the consequence, the before-state strictly before the cause, and each side
    has to be about the same thing as the other.
    """
    facts = attach_undated_consequences(facts, subject)
    dated = [f for f in facts if f["year"]]
    if len(dated) < 2:
        raise Discard("no documented change over time: fewer than two dated events in the fact "
                      "pack")
    ordered = [f for f in dated if f.get("corroborated", True)] + \
              [f for f in dated if not f.get("corroborated", True)]
    scored = [(f.get("consequence") or (None, "", 0), f) for f in ordered]
    scored = [(c, f) for c, f in scored if c[0]]
    if not scored:
        raise Discard("not a butterfly: no dated fact states a large consequence (a toll, lives "
                      "saved, a ban, adoption at a stated scale, or a changed place)")
    ranked = sorted(scored, key=lambda cf: (cf[0][2], cf[1].get("corroborated", True),
                                            cf[1]["year"]), reverse=True)
    after = ranked[0][1]
    rest = [f for f in ordered if f is not after]

    warning = None
    consequence_spine = False
    pair = warning_pair(rest, after, subject)
    if pair:
        warning, turning = pair
    else:
        physical = [f for f in rest if f.get("cause") and usable_cause(f)
                    and not same_event(f, after)]
        later = [f for f in physical if f["year"] > after["year"]]
        causes = [f for f in physical if f["year"] <= after["year"]
                  and explains(f, after, subject)[0]]
        if not causes:
            # Shape B, the consequence spine. Approved by the owner on 30 Dec 2026 after three fuel
            # runs and fifteen candidates produced nothing: the gate required a dated causal act
            # before the consequence, and a real story usually arrives as "a thing stood, then on a
            # date it did not". Here the dated event is the turning point and the before is a stated
            # condition with its own date; no causal act is claimed, and the arc says so.
            # Limited for its first week to consequences that killed nobody: on 28 Dec 2026 the
            # channel was moved off disasters and this shape pulls towards them, so it has to prove it
            # can hold without the drift.
            cls = after.get("consequence") or (None, "", 0)
            spine = [f for f in rest if f["year"] < after["year"] and condition_state(f)]
            if not (after.get("toll") or 0) and cls[0] and spine:
                turning = after
                consequence_spine = True
                print("  shape B: consequence spine, %s (%d) with the state before it dated %d"
                      % (after["claim"][:60], after["year"], spine[-1]["year"]))
            else:
                consequence_spine = False
            if consequence_spine:
                pass
            else:
                topical = [f for f in physical if f["year"] <= after["year"]
                       and anchored(f, after, subject)]
                if topical:
                    raise Discard("no plausible cause: every dated act before the consequence in %d "
                                  "is %s" % (after["year"], explains(topical[0], after, subject)[1]))
                if later:
                    raise Discard("cause follows consequence: the only physical act the article dates "
                                  "is in %d, after the consequence in %d"
                                  % (min(f["year"] for f in later), after["year"]))
                raise Discard("no sourced cause: the article has no dated physical act before the "
                              "consequence that survived corroboration, and no dated condition before "
                              "it for a consequence spine")
        if not consequence_spine:
            turning = max(causes, key=lambda f: (f["year"], f.get("corroborated", True)))

    before_c = [f for f in rest if f is not turning and f is not warning
                and f["year"] < turning["year"] and condition_state(f)]
    if not before_c:
        earlier = [f for f in rest if f is not turning and f["year"] < turning["year"]]
        if earlier:
            raise Discard("before is not a condition: nothing dated before the cause in %d "
                          "describes how the thing stood" % turning["year"])
        raise Discard("before is not before the cause: nothing is dated earlier than the cause "
                      "in %d" % turning["year"])
    before = min(before_c, key=lambda f: (bool(f.get("year_derived")), -f["year"],
                                          not f.get("corroborated", True)))
    span = ("within %d" % before["year"]) if before["year"] == after["year"] else \
        ("%d to %d, %d years" % (before["year"], after["year"], after["year"] - before["year"]))

    def side(f):
        cls = f.get("consequence") or (None, "", 0)
        return {"claim": f["claim"], "year": f["year"], "year_derived": bool(f.get("year_derived")),
                "toll": f.get("toll") or 0, "extent": f.get("extent") or "",
                "class": cls[0], "magnitude": cls[1],
                "sources": [{"url": f["src1_url"], "publisher": f["src1_publisher"],
                             "tier": f.get("src1_tier", "secondary")},
                            {"url": f["src2_url"], "publisher": f["src2_publisher"],
                             "tier": f.get("src2_tier", "secondary")}]}

    out = {"cause": side(turning), "before": side(before), "consequence": side(after),
           "duration": span, "y0": before["year"], "y1": after["year"]}
    if consequence_spine:
        out["shape"] = "consequence spine"
        out["cause_claimed"] = False
    if warning is not None:
        out["warning"] = side(warning)
        out["pattern"] = "warning ignored"
    return out


def mechanism_spec_for(facts, subject="", spec_mod=None):
    """(spec, None) when the facts carry a card the validator would draw, else (None, reason)."""
    if spec_mod is None:
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render")
        if _p not in sys.path:
            sys.path.insert(0, _p)
        import diagram_spec as spec_mod
    try:
        arc_out = arc(facts, subject=subject)
    except Exception:
        arc_out = {}          # the card reads the facts; an arc it cannot build is not a refusal here
    seed = {"slug": subject, "facts": facts, "arc": arc_out}
    spec, why = spec_mod.from_seed(seed)
    if not spec:
        return None, why
    return spec, None


def mechanism_rescue_selftest():
    """The rule the owner set: no photograph survives only on a card the validator will draw."""
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    stated = [{"claim": "The deck sat on three piers over the road.", "year": 2016, "value": 3},
              {"claim": "The second pier gave way and the deck came down.", "year": 2016, "value": 0}]
    spec, why = mechanism_spec_for(stated, "a bridge")
    check("no photograph, stated mechanism: kept", spec is not None, str(why))
    check("the card is the collapse mechanism", (spec or {}).get("mechanism") == "collapse", str(spec))
    weak = [{"claim": "The bridge was approved in 2010 and cost Rs 5,920 crore.",
             "year": 2010, "value": 5920}]
    spec2, why2 = mechanism_spec_for(weak, "a bridge")
    check("no photograph, no mechanism: discarded", spec2 is None, str(spec2))
    check("and the refusal says why", bool(why2), "")
    half = [{"claim": "The deck came down in 2016.", "year": 2016, "value": 0}]
    check("no photograph, failure but no support count: discarded",
          mechanism_spec_for(half, "a bridge")[0] is None)
    print("MECHANISM RESCUE SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


def make_title(subject, change):
    """Lead with the consequence. fuel_hooks owns the wording."""
    return ascii_only(FH.title(subject, change["before"], change["after"]))


def build_candidate(title, state, config, seen, log=print, proposed=None):
    """One article to one passing seed, or a Discard with the reason it did not pass.

    The funnel runs in the order the owner asked for: the story and its visuals first, the sources
    for the exact claims second. A strong story is not thrown away because one article was thin on
    consequence facts; the fact pack goes back for the missing stake before the candidate is cut.
    """
    # a proposer's subject carries a date and a description; the page name is found by search
    resolved = FS.resolve_page(title)
    if not resolved["page"]:
        raise Unresolved("no Wikipedia page resolved for %r" % resolved["query"])
    art = FS.article(resolved["page"])
    ok, why = FS.looks_like_a_story(art)
    if not ok:
        raise Discard(why)
    subject = art["title"].split("(")[0].strip()
    dup = duplicate_of(subject, seen)
    if dup:
        raise Discard("duplicate of %s" % dup)
    log("  article: %s (%d references)" % (art["title"], len(FF.references(art["wikitext"]))))

    # 1. the story and its sources first: does the article document a change over time?
    facts = FF.build(art, max_refs=int(config.get("max_refs_per_article") or 16), log=log)
    # Two shapes are allowed since 29 Dec 2026. The disaster arc is the old one; the question shape
    # is the one the channel's own numbers point at, and a subject is tried against it before it is
    # thrown away for not being a collapse. The fact and licence rules are the same under both.
    try:
        arc_out = arc(facts, subject=subject)
        arc_out["shape"] = "change"
    except Discard as exc:
        import shape_question as SQ
        phrase = (proposed or {}).get("search_phrase") or ""
        ok, why, answer = SQ.check(subject, phrase, facts)
        if not ok:
            raise Discard("%s; and not a question shape either: %s" % (exc, why))
        log("  shape: question (%s)" % why)
        arc_out = question_arc(facts, subject, phrase, answer)
    # the article's own text says whether this story has a toll; if it does, an arc without one is
    # not this story, even when the toll sentence did not survive corroboration
    if FF.toll_count(FF.prose(art["wikitext"])) and not arc_out["consequence"]["toll"]:
        raise Discard("the article records a death toll, but no dated fact carrying it passed "
                      "corroboration: %s" % arc_out["consequence"]["claim"][:80])
    chosen = pick_facts(facts, must=(arc_out["before"]["claim"],
                                     arc_out["consequence"]["claim"]))
    clean = []
    for f in chosen:
        row_f = {k: ascii_only(f[k]) if isinstance(f.get(k), str) else f.get(k)
                 for k in FA.FACT_KEYS}
        row_f["event_year"] = f.get("year")
        tiers = f.get("tiers") or ["secondary", "secondary"]
        row_f["src1_tier"], row_f["src2_tier"] = tiers[0], tiers[1]
        clean.append(row_f)

    if proposed:
        overlap = tokens(proposed.get("cause", "")) & tokens(arc_out["cause"]["claim"])
        if len(overlap) < 3:
            log("  the sources do not carry the proposed cause; the sourced arc is used instead")
            proposed = dict(proposed, conflict=True)
    # Which term carried the consequence, so a run says whether the rows came from closed and reopened
    # or from something weaker. The owner asked for this on 30 Dec 2026 when the vocabulary widened.
    log("  consequence class: %s%s" % (arc_out["consequence"].get("class") or "(none)",
                                       " (%s)" % arc_out["consequence"]["magnitude"]
                                       if arc_out["consequence"].get("magnitude") else ""))
    log("  CAUSE: %s [%s]" % (arc_out["cause"]["claim"], arc_out["cause"]["year"]))
    log("  CONSEQUENCE: %s [%s, toll %d, extent %s]"
        % (arc_out["consequence"]["claim"], arc_out["consequence"]["year"],
           arc_out["consequence"]["toll"], arc_out["consequence"]["extent"] or "-"))

    # 2. can this subject be shown at all? The visuals used to be checked before anything else.
    # The owner's 30 Dec 2026 call makes the story first: a candidate has to arrive carrying a
    # before, an after and a source for each, or it is a topic and not a story. So the arc is
    # settled on the article's own text before a single photograph is fetched.
    terms = [subject] + [w for w in re.findall(r"[A-Za-z]{4,}", subject)][:3]
    slug_stem = re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_")[:24]
    need = int(config.get("need_assets") or FM.MIN_VISUALS)
    assets, media = FM.harvest(art, terms, slug_stem, need=need, config=config, log=log)
    photos, videos = assets["photos"], assets["videos"]
    total = FM.real_visuals(assets)
    if total < need:
        # The owner, 29 Dec 2026: "5 photos or instead animated clips or videos", and a subject that
        # cannot reach five "is not ready and does not draft". This deliberately takes out the
        # mechanism rescue of 28 Dec 2026 (keep_mechanism_subjects), which kept a subject with no
        # photograph when its facts described a drawable mechanism. That switch was the quiet
        # lowering of the visual bar: a drawing of the thing is not the thing, and it does not count
        # toward five. Nothing else about the bar moved.
        raise Discard("only %d real visual(s) of the subject after every provider (%d photograph, "
                      "%d clip, %d illustration); the bar is %d%s"
                      % (total, len(photos), len(videos), len(assets["illustrations"]), need,
                         "; " + media.get("reserve_note", "") if media.get("reserve_note") else ""))
    # The build takes photographs today; clip scenes are not in the render yet, so a subject also has
    # to carry enough photographs to fill its beats. When the clip path lands this number drops and
    # clips fill the rest, in the owner's order: a clip of the subject outranks a still of it.
    min_photos = int(config.get("min_photographs") or 5)
    if len(photos) < min_photos:
        raise Discard("only %d photograph(s) the production fetcher can take, and clip scenes are "
                      "not in the render yet (bar %d; %d clip, %d illustration)"
                      % (len(photos), min_photos, len(videos), len(assets["illustrations"])))

    # 3. no prose here. The pipeline's writer writes the title and the angle from this arc, and the
    # pipeline's gate runs the trace check in tools/fuel_writer.check. What this file writes is a
    # working label, marked non-authoritative, because the compile gate needs a title to compile.
    title = ascii_only("%s | Bharat Unfolded #Shorts" % subject)
    angle = ascii_only(arc_out["consequence"]["claim"])

    slug = "%02d-%s" % (next_slug(ROOT), re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")[:40])
    pillar = pillar_of(art)
    # The set this subject belongs to, planned before the first episode is built (the owner's
    # 29 Dec 2026 call: sets of three, sharing a phrase, a visual library and links to each other).
    # A subject with no planned set still builds, and the log says so, because the planner that
    # writes sets is fed by the weekly analytics read and is not wired yet. When it is, this
    # becomes a refusal rather than a note.
    import sets as SETS
    plan = SETS.for_subject(subject)
    series = SETS.block(plan, 1) if plan else None
    if series:
        log("  set: %s, episode %d of %d on %r" % (series["set_id"], series["position"],
                                                   series["of"], series["phrase"]))
    else:
        log("  no set planned for this subject: it builds as a one-off")
    row = {
        "slug": slug,
        "series": series,
        "status_deprecated_use_queue_json": "",
        "pillar": pillar,
        "title": ascii_only(title),
        "title_main": ascii_only(subject)[:60],
        "title_sub": "%s, %d" % (pillar.title(), arc_out["y0"]),
        "angle": ascii_only(angle),
        "stamp": "",
        "consequence_class": arc_out["consequence"].get("class") or "",
        "added_by": "fuel",
        "added_on": today(),
        "change_before": ascii_only(arc_out["before"]["claim"])[:200],
        "change_after": ascii_only(arc_out["consequence"]["claim"])[:200],
        "change_duration": arc_out["duration"],
    }
    photo_rows = [{k: p.get(k, "") for k in FA.PHOTO_KEYS} for p in photos]

    bad = SFS.check_episode(row, clean, photo_rows)
    if bad:
        raise Discard("the production compile gate refuses it: " + bad[0])

    return {
        "slug": slug,
        "series": series,
        "written_at": now(),
        "row": row,
        "facts": clean,
        "photos": photo_rows,
        "register": {"slug": slug, "title": ascii_only(subject),
                     "aliases": ascii_only(art["title"]), "subject_type": pillar},
        "media": {"assets": assets, "trail": media.get("trail"), "count": total},
        "arc": arc_out,
        "proposed": proposed,
        "title_authoritative": False,
        "angle_authoritative": False,
        "article": {"title": art["title"], "url": art["url"], "revid": art.get("revid"),
                    "subject": title, "resolved_from": resolved["query"],
                    "page_candidates": resolved["candidates"][:5]},
    }


def phrase_seeds(log=print):
    """Seeds from content/fuel/phrase-seeds.json, written by tools/phrase_well.py.

    Each is a question people actually type and the subject inside it. The engine still decides
    whether that subject resolves to an article, whether an arc exists, and whether it is a story.
    Nothing here is evidence: it is a lead, and the sources decide.
    """
    path = os.path.join(FUEL, "phrase-seeds.json")
    if not os.path.exists(path):
        return []
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        log("  phrase-seeds.json is unreadable; ignoring it")
        return []
    used = set((load(CANDIDATES_USED, {}) or {}).get("slugs") or [])
    out = []
    for row in (data.get("seeds") or []):
        subject = str(row.get("subject") or "").strip()
        if not subject:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")[:40]
        if slug in used or os.path.isfile(os.path.join(RECORDS, slug + ".json")):
            continue
        out.append({"slug": slug, "subject": subject, "search_phrase": row.get("phrase") or "",
                    "from": "phrase-well", "commons_note": "",
                    "primary_source": "Wikipedia, resolved from the phrase"})
    if out:
        log("  phrase well: %d lead(s) to resolve" % len(out))
    return out


def external(root, log=print):
    """Candidates written by the proposer into content/fuel/candidates.json.

    The proposer's cause and consequence are what to look for, not evidence: the engine's own
    extraction decides what the arc is, and the sources win. A malformed entry is skipped with the
    reason, never guessed at, and an entry stays in the file after it is consumed so the file remains
    append-friendly; content/fuel/candidates-used.json is what stops it being worked twice.
    """
    rows = load(CANDIDATES, [])
    if not isinstance(rows, list):
        log("  candidates.json is not a list; ignoring it")
        return []
    used = set((load(CANDIDATES_USED, {}) or {}).get("slugs") or [])
    out = []
    for entry in rows:
        if not isinstance(entry, dict):
            log("  candidates.json: entry is not an object, skipped")
            continue
        missing = [k for k in REQUIRED if not str(entry.get(k) or "").strip()]
        if missing:
            log("  candidates.json: %s skipped, missing %s"
                % (entry.get("slug") or "(no slug)", ", ".join(missing)))
            continue
        if entry["slug"] in used:
            continue
        if os.path.isfile(os.path.join(RECORDS, entry["slug"] + ".json")) or \
                os.path.isfile(os.path.join(ROOT, "content", "topics", entry["slug"] + ".json")):
            log("  candidates.json: %s skipped, that slug already exists as a seed" % entry["slug"])
            continue
        out.append(entry)
    return shape_order(out, log=log)


# The owner, 28 Dec 2026: stop asking the tank for failures and ask it for things that were built and
# work. A bridge that stands is a story about how it was made, and Commons is full of those pictures; a
# bridge that fell is a story about what went wrong, and the pictures often do not exist. Disasters are
# kept when a real photograph turns up; they are not the default shape.
BUILT = re.compile(r"\b(bridge|viaduct|tunnel|dam|barrage|metro|railway|rail|canal|aqueduct|airport|"
                   r"port|harbour|harbor|expressway|highway|flyover|stadium|tower|statue|plant|"
                   r"refinery|reservoir|irrigation|lift|pipeline|grid|observatory|spaceport)\b", re.I)
BROKE = re.compile(r"\b(collapse[ds]?|collapsing|disaster|fire|explosion|blast|crash|derail\w*|sank|"
                   r"sinking|flood\w*|failure|failed|killed|dead|deaths|massacre|riot|stampede)\b", re.I)


def shape_rank(subject):
    """2 for a thing that was built and works, 0 for a thing that failed, 1 for neither."""
    text = str(subject or "")
    built = bool(BUILT.search(text))
    broke = bool(BROKE.search(text))
    if built and not broke:
        return 2
    if broke:
        return 0
    return 1


def shape_order(rows, log=print):
    """Built subjects first, then the rest, then the failures. Stable, so the proposer keeps its order."""
    if not rows:
        return rows
    ranked = sorted(rows, key=lambda e: -shape_rank(e.get("subject") or e.get("slug")))
    if ranked and ranked[0] is not rows[0]:
        log("  shape: %d built subject(s) tried before %d failure subject(s)"
            % (sum(1 for e in ranked if shape_rank(e.get("subject") or e.get("slug")) == 2),
               sum(1 for e in ranked if shape_rank(e.get("subject") or e.get("slug")) == 0)))
    return ranked


def mark_used(root, slugs, why=None):
    """Spend a candidate, and say why it was spent.

    The owner's point, 24 Dec 2026: a slug consumed because a seed was written and a slug consumed
    because it was worked and rejected are different things, and the file could not tell them apart -
    so a batch that was never really tried looked exactly like a batch that had been.

    PIPELINE CHANGE, not the producer's. Reverted three times by tarballs cut from a copy that predates
    it (22:58, 23:20, 23:40). tools/fuel_engine_selftest.py asserts it and the fuel-daily workflow runs
    that test before the engine, so a fold-back now fails a check instead of losing the reasons.
    """
    if not slugs:
        return
    used = load(CANDIDATES_USED, {}) or {}
    have = list(used.get("slugs") or [])
    reasons = used.setdefault("why", {})
    for slug in slugs:
        if slug not in have:
            have.append(slug)
        if why and slug in why:
            reasons[slug] = {"at": now(), "reason": str(why[slug])[:200]}
    used["slugs"] = have
    used["updated_at"] = now()
    save(CANDIDATES_USED, used)


def count_buffer(root, target):
    if target == "queue":
        q = load(os.path.join(root, "content", "queue.json"), {"episodes": []})
        topics = os.path.join(root, "content", "topics")
        return sum(1 for e in q.get("episodes") or []
                   if e.get("status") == "proposed"
                   and os.path.isfile(os.path.join(topics, e["dir"].split("/")[-1] + ".json")))
    if target == "pr":
        # A seed already carried by a queue row is not waiting for anything: it is either drafted, or
        # blocked with a reason. Counting every file in the directory made the buffer read as full on
        # 2 Jan 2027 with ten seeds in it, seven of which the pipeline had already worked, so a
        # dispatched tank would have said "buffer full, nothing to do" and written nothing.
        q = load(os.path.join(root, "content", "queue.json"), {"episodes": []})
        have = {str(e.get("dir") or "").split("/")[-1] for e in q.get("episodes") or []}
        waiting = set()
        for d in (FA.FUEL_SEEDS,):
            full = os.path.join(root, d)
            if not os.path.isdir(full):
                continue
            for n in os.listdir(full):
                if n.endswith(".json") and n[:-5] not in have:
                    waiting.add(n[:-5])
        return len(waiting)
    outbox = os.path.join(root, FA.OUTBOX)
    return len([n for n in os.listdir(outbox) if n.endswith(".json")]) if os.path.isdir(outbox) else 0


def main(argv):
    config = load(CONFIG, {})
    dry = "--dry-run" in argv
    target = config.get("target") or "auto"
    if "--target" in argv:
        target = argv[argv.index("--target") + 1]
    if target == "auto":
        target = "pr"          # own repo, narrow PR to bharat-unfolded
    want = int(config.get("max_new_per_run") or 3)
    if "--max-new" in argv:
        want = int(argv[argv.index("--max-new") + 1])
    tries = int(config.get("max_candidates_per_run") or 12)
    named = [argv[i + 1] for i, a in enumerate(argv) if a == "--candidate"]

    try:
        spec, spec_source = FSPEC.load()
        spec_version = FSPEC.check(spec, spec_source)
    except FSPEC.SpecMismatch as e:
        print("fuel: not writing anything: %s" % e)
        return 2
    print("fuel: gate spec %s (%s)" % (spec_version, spec_source))
    budget = float(argv[argv.index("--budget") + 1]) if "--budget" in argv else 600.0
    started = time.time()
    state = load(STATE, {"tried": {}, "hook_index": 0})
    buffer = count_buffer(ROOT, target)
    goal = int(config.get("buffer_target") or 30)
    print("fuel: %d seed(s) in the buffer, target %d, target writer %s" % (buffer, goal, target))
    if buffer >= goal and not named and not dry:
        print("fuel: buffer full, nothing to do")
        return 0

    seen = dup_index(ROOT)
    written, discards = [], []
    unprocessed = set()
    queue = []
    incoming = external(ROOT, log=print)
    if not incoming and not named:
        if buffer >= goal:
            print("fuel: nothing new from the proposer and the buffer is at %d of %d, nothing to do"
                  % (buffer, goal))
            return 0
        if not config.get("shelf_when_empty", True):
            print("fuel: nothing new from the proposer, nothing to do")
            return 0
        print("fuel: nothing new from the proposer; working the shelf to fill the buffer")
    # The channel's own country first, on the owner's 28 Dec 2026 word. candidates() was made
    # India-first on 27 Dec and that ordering was then spent behind the proposer's list, which is
    # where the foreign subjects come from: on 1 Jan the proposer queued ten entries, all aviation
    # and maritime failures, ahead of every Indian subject on the shelf. The shelf is read first now
    # and the proposer's entries follow it. Nothing is refused for its country; it is a queue order.
    # A run used to look at five candidates, which is too few to learn anything when each one dies on a
    # different bar: 30 Dec 2026 spent four runs and twenty candidates on zero seeds. The work per
    # candidate is a fetch and a text pass, so the queue is widened and the time budget still stops it.
    for title in (named or FS.candidates(state, max(tries, 20))):
        queue.append((title, None))
    for entry in incoming:
        queue.append((entry["subject"], entry))
    # The phrase well's survivors, from the daily run at 05:50. A phrase is a question, not an
    # article: the engine resolves the subject it names and builds the arc itself, so these entries
    # carry no proposed cause and no proposed consequence. They go after the proposer's candidates,
    # because a proposed cause is a head start and a phrase is not.
    for entry in phrase_seeds(log=print):
        if any(entry["slug"] == (e or {}).get("slug") for _, e in queue if e):
            continue
        queue.append((entry["subject"], entry))
    def checkpoint(title, proposed, spent=True, note=None):
        """Write progress after every candidate: a killed run must not spend its whole batch."""
        if note:
            try:
                with open(DISCARDS, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"candidate": title, "reason": note,
                                        "at": now()}, ensure_ascii=False) + "\n")
            except OSError:
                pass
        save(STATE, state)
        if proposed and spent:
            mark_used(ROOT, [proposed["slug"]], {proposed["slug"]: "written"})

    signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(TimedOut()))
    # Duplicates are dropped here, before the article is fetched, not after the arc gate catches them.
    # On 30 Dec 2026 three of five candidates in a run were subjects already made (Tehri, Bhakra Nangal,
    # Sardar Sarovar), which spent the most expensive step on work that could never be used.
    kept = []
    LISTY = re.compile(r"^(list of|timeline of|index of|outline of|\d{4} in |\d{4}s in )", re.I)
    for title, proposed in queue:
        if LISTY.match(str(title or "")):
            # A search for a consequence returns list and year pages ("List of building and structure
            # collapses", "2026 in India"). They are not stories and they cost a fetch to find out.
            print("candidate: %s\n  DISCARD: a list or year page, not a story (skipped before the fetch)"
                  % title)
            continue
        dup = duplicate_of(title, seen)
        if dup:
            print("candidate: %s\n  DISCARD: duplicate of %s (skipped before the article was fetched)"
                  % (title, dup))
            continue
        kept.append((title, proposed))
    queue = kept
    for title, proposed in queue:
        if len(written) >= want:
            break
        if time.time() - started > budget:
            print("fuel: time budget spent, stopping cleanly before %s" % title)
            break
        print("candidate: %s" % title)
        signal.alarm(int(config.get("candidate_seconds") or 90))
        try:
            seed = build_candidate(title, state, config, seen, log=lambda m: print(m),
                                   proposed=proposed)
        except Unresolved as u:
            tries = int(state.setdefault("attempts", {}).get(title, 0)) + 1
            state["attempts"][title] = tries
            unprocessed.add(title)
            discards.append({"candidate": title, "reason": "unresolved: %s" % u})
            print("  UNPROCESSED: %s (attempt %d, comes back next run)" % (u, tries))
            checkpoint(title, proposed, spent=False)
            continue
        except TimedOut:
            unprocessed.add(title)
            discards.append({"candidate": title, "reason": "timed out on its slice"})
            print("  UNPROCESSED: timed out on its slice, comes back next run")
            checkpoint(title, proposed, spent=False)
            continue
        except Discard as d:
            discards.append({"candidate": title, "reason": str(d)})
            state.setdefault("tried", {})[title] = today()
            print("  DISCARD: %s" % d)
            checkpoint(title, proposed, note=str(d))
            continue
        except Exception as e:                   # noqa: BLE001 - one bad candidate is not a failed run
            tries = int(state.setdefault("attempts", {}).get(title, 0)) + 1
            state["attempts"][title] = tries
            discards.append({"candidate": title, "reason": "error: %s: %s" % (type(e).__name__, e)})
            if tries < int(config.get("attempts_before_spent") or 3):
                unprocessed.add(title)
                print("  ERROR: %s: %s (attempt %d, comes back next run)"
                      % (type(e).__name__, e, tries))
            else:
                state.setdefault("tried", {})[title] = today()
                print("  ERROR: %s: %s (attempt %d, spent)" % (type(e).__name__, e, tries))
            checkpoint(title, proposed, spent=title in state.get("tried", {}))
            continue
        finally:
            signal.alarm(0)
        if dry:
            print(json.dumps(seed, ensure_ascii=False, indent=1)[:4000])
            written.append(seed)
            continue
        os.makedirs(RECORDS, exist_ok=True)
        seed["gate_spec_version"] = spec_version
        save(os.path.join(RECORDS, seed["slug"] + ".json"), seed)
        if target == "pr":
            seed_path, topic_path = FA.write_payload(ROOT, seed, spec_version)
            ok = FA.preflight(topic_path)
            if not ok:
                discards.append({"candidate": title, "reason": "failed seed_preflight on the compiled packet"})
                os.remove(seed_path); os.remove(topic_path)
                print("  DISCARD: failed seed_preflight")
                continue
            print("  WROTE %s -> %s + %s" % (seed["slug"], seed_path, topic_path))
            written.append(seed)
            state["hook_index"] = int(state.get("hook_index") or 0) + 1
            state.setdefault("tried", {})[title] = today()
            checkpoint(title, proposed)
            continue
        if target == "queue":
            result = FA.apply_seed(ROOT, seed)
            if not (result.get("compiled") and result.get("preflight", True)):
                discards.append({"candidate": title,
                                 "reason": "compiled but failed the pre-draft gate"})
                os.remove(os.path.join(RECORDS, seed["slug"] + ".json"))
                print("  DISCARD: failed the pre-draft gate")
                continue
        else:
            FA.write_outbox(ROOT, seed)
        written.append(seed)
        state["hook_index"] = int(state.get("hook_index") or 0) + 1
        state.setdefault("tried", {})[title] = today()
        seen.append((seed["slug"], tokens(seed["row"]["title"])))
        print("  WROTE %s: %s" % (seed["slug"], seed["row"]["title"]))
        checkpoint(title, proposed)

    if not dry:
        # consumed means worked, not only written: a discarded entry is done with too
        reasons = {}
        for title, p in queue:
            if not p or p["slug"] in unprocessed:
                continue
            if any(w.get("slug") == p["slug"] for w in written):
                reasons[p["slug"]] = "written: a seed"
            else:
                hit = next((d["reason"] for d in discards if d["candidate"] == title), "")
                reasons[p["slug"]] = ("rejected: " + hit) if hit else "rejected"
        mark_used(ROOT, list(reasons), reasons)
    state["last_run"] = now()
    state["last_result"] = {"written": [s["slug"] for s in written], "discarded": len(discards)}
    if not dry:
        save(STATE, state)
        with open(DISCARDS, "a", encoding="utf-8") as f:
            for d in discards:
                f.write(json.dumps(dict(d, at=now()), ensure_ascii=False) + "\n")
    print("fuel: wrote %d, discarded %d" % (len(written), len(discards)))
    if discards:
        print("fuel: rejected this run:")
        for d in discards:
            print("  - %s: %s" % (d["candidate"], d["reason"][:140]))
    if discards:
        from collections import Counter
        top = Counter(re.sub(r"\d+", "N", d["reason"])[:90] for d in discards).most_common(1)[0]
        print("fuel: top reason: %s (%d)" % (top[0], top[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
