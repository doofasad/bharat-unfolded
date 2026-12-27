"""The hook bench: the shapes one episode's sourced fields can fill, and the pick.

One episode gets one title from fuel_hooks.title() and one opening shape from
content/hook_patterns.json, both chosen by the machine. This tool does not replace either.
It lays out, for one episode, the shapes its own sourced fields can actually fill, the
fragment behind every slot, the shapes it cannot fill and why, and the three it would try
first. The line is the writer's; the bench decides which shapes are available and what
evidence each one stands on.

Rules, from the series' own policy:
  * No invented words. Every slot is filled from meta.json: change_over_time.before,
    change_over_time.after, a fact's value+unit, a fact's short, or the years in the duration.
    Every row reports which field filled which slot.
  * A shape whose slot has no sourced value is reported unfilled, with what it needs.
  * A title stays under 90 characters including the series suffix.

Usage:
  python3 tools/hook_bench.py episodes/67-milkmaid-vaccine
  python3 tools/hook_bench.py episodes/67-milkmaid-vaccine --json
  python3 tools/hook_bench.py --all
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuel_hooks  # noqa: E402  (cap/say keep the cut rules identical to the title builder)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "content", "fuel", "hook_bench.json")
SUFFIX = " | Bharat Unfolded #Shorts"
TITLE_MAX = 90
DRAFT_MAX_WORDS = 26

DATE_LEAD = re.compile(
    r"^(?:in|by|on|during|after|before|from|since|until|as of|around|at)\s+"
    r"(?:the\s+)?(?:\d{1,2}\s+\w+\s+)?\d{4}[,\s]+", re.I)
FINITE = re.compile(
    r"\b(killed|died|made|took|grew|found|built|was|were|is|are|has|had|can|could|did|does|"
    r"drew|ran|came|went|became|produced|published|declared|stopped|ended|carried|proved)\b"
    r"|\b\w+ed\b", re.I)
TAIL = {"the", "a", "an", "and", "that", "which", "of", "to", "in", "by", "for", "with",
        "as", "at", "on", "from", "but", "or", "its", "his", "her", "their", "it"}


def load_lib():
    with open(LIB, encoding="utf-8") as f:
        return json.load(f)["shapes"]


def load_meta(ep_dir):
    path = os.path.join(ep_dir, "meta.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def clauses(text):
    s = re.sub(r"\([^)]*\)", "", text or "")
    s = DATE_LEAD.sub("", s.strip())
    s = s.replace(";", ",")
    return [p.strip(" .,;:") for p in
            re.split(r",\s*(?:and|but|yet|so)\s+|,\s+|\.\s+", s) if p.strip(" .,;:")]


def frag(text, limit=14):
    """The clause a hook can open on: the first one with a verb, else the first, cut at 14 words."""
    parts = clauses(text)
    if not parts:
        return ""
    with_verb = [p for p in parts if FINITE.search(p)]
    picked = with_verb[0] if with_verb else parts[0]
    words = picked.split()
    if len(words) > limit:
        words = words[:limit]
        boundary = {"that", "which", "who", "and", "but", "from", "into", "with", "for", "to",
                    "in", "on", "by", "as", "when", "where", "because"}
        for i in range(len(words) - 1, 5, -1):
            if words[i].lower() in boundary:
                words = words[:i]
                break
        while words and words[-1].lower().strip(",") in TAIL:
            words.pop()
    return " ".join(words).strip(" .,;:")


def first_url(fact):
    for s in fact.get("sources") or []:
        if s.get("url"):
            return s["url"]
    return ""


def count_facts(meta):
    """Facts that carry a count, not a year: a hook wants a figure that reads as a measurement."""
    out = []
    for fact in meta.get("facts") or []:
        value = str(fact.get("value") or "").strip()
        unit = str(fact.get("unit") or "").strip()
        if not re.search(r"\d", value):
            continue
        if unit.lower() in ("year", "years") or re.fullmatch(r"\d{4}", value):
            continue
        phrase = (value + " " + unit).strip()
        phrase = re.sub(r"\s+", " ", phrase)
        if len(phrase.split()) > 5 or len(phrase.split()) < 2:
            continue
        out.append({"phrase": phrase, "short": fact.get("short") or "",
                    "claim": fact.get("claim") or "", "source": first_url(fact)})
    out.sort(key=lambda f: len(f["phrase"]))
    return out


def object_facts(meta):
    """The physical thing the outcome turns on: a two-word-plus fact short that the after-text names."""
    after = ((meta.get("change_over_time") or {}).get("after") or "").lower()
    out = []
    for fact in meta.get("facts") or []:
        short = (fact.get("short") or "").split(",")[0].strip()
        if not short or len(short.split()) < 2 or len(short.split()) > 6:
            continue
        if re.fullmatch(r"[\d\s\w]*\d{4}", short):
            continue
        words = [w for w in re.findall(r"[a-z']+", short.lower()) if len(w) > 3]
        named = sum(1 for w in words if w in after)
        out.append({"phrase": short, "claim": fact.get("claim") or "",
                    "source": first_url(fact), "named": named})
    out.sort(key=lambda f: -f["named"])
    return [f for f in out if f["named"]] or []


def years_between(duration):
    nums = [int(y) for y in re.findall(r"\b(1[5-9]\d{2}|20\d{2})\b", duration or "")]
    if len(nums) < 2:
        return None
    span = max(nums) - min(nums)
    return span if 0 < span <= 60 else None


def slots_for(meta):
    cot = meta.get("change_over_time") or {}
    cause = frag(cot.get("before") or "")
    effect = frag(cot.get("after") or "")
    counts = count_facts(meta)
    objects = object_facts(meta)
    years = years_between(cot.get("duration") or "")
    return {
        "cause": ({"text": fuel_hooks.cap(cause), "from": "change_over_time.before"} if cause else None),
        "effect": ({"text": fuel_hooks.low(effect), "from": "change_over_time.after"} if effect else None),
        "number": ({"text": counts[0]["phrase"], "from": "facts.value + facts.unit",
                    "fact": counts[0]} if counts else None),
        "object": ({"text": fuel_hooks.cap(objects[0]["phrase"]), "from": "facts.short",
                    "fact": objects[0]} if objects else None),
        "years": ({"text": str(years), "from": "change_over_time.duration"} if years else None),
        "effect_low": ({"text": (effect[:1].lower() + effect[1:]) if effect else "", "from": "change_over_time.after"} if effect else None),
        "object_low": ({"text": fuel_hooks.low(objects[0]["phrase"]), "from": "facts.short",
                        "fact": objects[0]} if objects else None),
    }


def render(template, slots):
    missing = [n for n in re.findall(r"\{(\w+)\}", template) if not slots.get(n)]
    if missing:
        return None, missing
    text = template
    for name in set(re.findall(r"\{(\w+)\}", template)):
        text = text.replace("{%s}" % name, slots[name]["text"])
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\.\.", ".", text)
    text = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)
    return text, []


def title_of(line):
    room = TITLE_MAX - len(SUFFIX)
    text = line.rstrip(" .")
    if len(text) > room:
        text = text[:room].rsplit(" ", 1)[0].rstrip(" ,;:")
    return text + SUFFIX


def score(line, slots):
    points, reasons = 0, []
    words = len(line.split())
    if words <= 18:
        points += 2
        reasons.append("%d words, readable in one look" % words)
    if re.search(r"\b\d", line):
        points += 2
        reasons.append("carries a sourced figure")
    if slots.get("object"):
        points += 1
        reasons.append("opens on a thing you can photograph")
    if slots.get("years"):
        points += 1
    return points, reasons


def bench(ep_dir, lib):
    meta = load_meta(ep_dir)
    if meta is None:
        return None
    slots = slots_for(meta)
    cot = meta.get("change_over_time") or {}
    rows, unfilled = [], []
    for shape in lib:
        line, missing = render(shape["template"], slots)
        if line is None:
            unfilled.append({"shape": shape["id"], "needs": missing,
                             "because": "no sourced value for " + ", ".join(missing)})
            continue
        used = sorted({n for n in re.findall(r"\{(\w+)\}", shape["template"])})
        effect_text = slots["effect"]["text"] if slots.get("effect") else ""
        sentence = bool(FINITE.search(effect_text))
        points, reasons = score(line, slots)
        if slots.get("effect") and FINITE.search(slots["effect"]["text"]):
            points += 2
            reasons.append("the consequence reads as a sentence")
        if not FINITE.search(line):
            points -= 3
        rows.append({
            "shape": shape["id"],
            "draft": line if len(line.split()) <= DRAFT_MAX_WORDS else "",
            "title": title_of(line) if len(line.split()) <= DRAFT_MAX_WORDS else "",
            "slots": used,
            "fragments": {n: slots[n]["text"] for n in used},
            "sources": {n: slots[n]["from"] for n in used},
            "sentence": sentence,
            "score": points,
            "why": reasons,
        })
    seen, unique = set(), []
    for row in sorted(rows, key=lambda r: -r["score"]):
        if row["draft"] and row["draft"].lower() in seen:
            continue
        seen.add(row["draft"].lower())
        unique.append(row)
    return {
        "episode": os.path.basename(os.path.normpath(ep_dir)),
        "current_title": meta.get("title", ""),
        "before": cot.get("before", ""),
        "after": cot.get("after", ""),
        "duration": cot.get("duration", ""),
        "rows": unique,
        "unfilled": unfilled,
        "picks": [r["shape"] for r in unique[:3]],
    }


def md(result):
    out = ["## %s" % result["episode"], "", "Machine title now: %s" % result["current_title"], ""]
    for row in result["rows"]:
        star = "*" if row["shape"] in result["picks"] else " "
        out.append("%s %-12s %s" % (star, row["shape"], row["draft"] or "(fragments only)"))
        out.append("    " + " | ".join("%s = %s" % (k, v) for k, v in row["fragments"].items()))
    for u in result["unfilled"]:
        out.append("  %-12s not filled: %s" % (u["shape"], u["because"]))
    out.append("")
    out.append("Picks: " + ", ".join(result["picks"]))
    return "\n".join(out)


def main(argv):
    lib = load_lib()
    args = [a for a in argv if not a.startswith("--")]
    if "--all" in argv:
        dirs = [os.path.join(ROOT, "episodes", d) for d in sorted(os.listdir(os.path.join(ROOT, "episodes")))]
    elif args:
        dirs = [a if os.path.isabs(a) else os.path.join(ROOT, a) for a in args]
    else:
        print(__doc__)
        return 2
    results = [r for r in (bench(d, lib) for d in dirs) if r]
    if "--json" in argv:
        print(json.dumps(results, indent=1, ensure_ascii=False))
    else:
        print("\n\n".join(md(r) for r in results))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
