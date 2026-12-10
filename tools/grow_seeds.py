"""Stage 0: grow the story bucket.

Asks the writer model for N candidate stories in the series' own shape, then keeps only the ones
that survive the same checks the rest of the pipeline runs: every fact carried by two distinct
publishers with at least one corroborated live, and at least two Wikimedia Commons photos with an
allowed licence. Accepted stories are appended to content/seeds/episodes.csv, facts.csv and
photos.csv as status=ready, so the compile step turns them into content/topics/<slug>.json and the
daily run can draft them. Nothing here writes to content/topics directly.

Also probes the Sarvam credit balance the only way the API allows: the smallest real call, watching
for HTTP 402 insufficient_quota_error, and appends what it spent to content/usage.jsonl.

Usage: python3 tools/grow_seeds.py --count 5 [--dry-run] [--probe-only]
Exit: 0 fine, 3 credits exhausted (nothing written), 4 fewer than asked (what passed is written)
"""
import base64
import csv
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = os.path.join(ROOT, "content", "seeds")
TOPICS = os.path.join(ROOT, "content", "topics")
USAGE = os.path.join(ROOT, "content", "usage.jsonl")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
KEY = os.environ.get("SARVAM_API_KEY", "")
API = "https://api.sarvam.ai/v2/chat/completions"
MODEL = "sarvam-105b"
UA = "Mozilla/5.0 (compatible; bharat-unfolded-check/1.0; +https://github.com/doofasad/bharat-unfolded)"
ALLOWED = ("cc0", "public domain", "cc by 4.0", "cc by-sa 4.0", "cc by 3.0", "cc by-sa 3.0",
           "cc by 2.0", "cc by-sa 2.0", "godl", "godl-india")


# ---------------------------------------------------------------- small helpers
def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def read_csv(name):
    path = os.path.join(SEEDS, name)
    if not os.path.exists(path):
        return [], []
    with open(path, encoding="utf-8", newline="") as fh:
        r = csv.DictReader(fh)
        return list(r.fieldnames or []), list(r)


def write_csv(name, fields, rows):
    path = os.path.join(SEEDS, name)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def today():
    return datetime.datetime.now(IST).date().isoformat()


# ---------------------------------------------------------------- the model
def ask(messages, max_tokens=8000):
    """One chat call. Returns (text, usage). Raises CreditGone on 402."""
    if not KEY:
        raise SystemExit("FAIL: SARVAM_API_KEY is not set")
    body = json.dumps({"messages": messages, "temperature": 0.4, "max_tokens": max_tokens,
                       "model": MODEL, "reasoning_effort": "none"}).encode()
    req = urllib.request.Request(API, data=body,
                                 headers={"api-subscription-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 402:
            raise CreditGone(e.read().decode("utf-8", "replace")[:300])
        raise SystemExit("FAIL: model call failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:300]))
    choice = (payload.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    usage = payload.get("usage") or {}
    usage["finish_reason"] = choice.get("finish_reason")
    usage["chars"] = len(text)
    return text, usage


class CreditGone(Exception):
    pass


def probe_credits():
    """The API has no balance endpoint. The smallest real call is the check: 402 means the
    organisation's credits are gone (distinct from a 429 rate limit)."""
    try:
        _, usage = ask([{"role": "user", "content": "hi"}], max_tokens=1)
    except CreditGone as e:
        return False, "402 insufficient_quota_error: %s" % e
    return True, usage


# ---------------------------------------------------------------- fact checking (same rules as verify_sources)
def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return "ok", r.read(4_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except urllib.error.HTTPError as e:
        return ("blocked" if e.code in (401, 403, 429, 503) else "dead"), "HTTP %s" % e.code
    except Exception as e:
        return "blocked", str(e)[:120]


def text_of(page):
    import html
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?s)<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(page)).strip()


def squeeze(s):
    s = re.sub(r"\s+", " ", str(s)).strip().casefold()
    return re.sub(r"\s+([.,;:!?)\]])", r"\1", s)


def needles(fact):
    out = set()
    value = str(fact.get("value", "")).strip()
    unit = str(fact.get("unit", "")).strip()
    if value:
        out.add(value)
        out.add(value.replace(",", ""))
        if unit:
            out.add(value + unit)
            out.add(value + " " + unit)
    if not out:
        out.update(re.findall(r"\d[\d,.]*", fact.get("claim", "")))
    return {squeeze(x) for x in out if x}


def check_source(src, fact, timeout=25):
    url = src.get("url", "")
    quote = src.get("quote", "")
    if not url:
        return {"url": url, "outcome": "missing", "detail": "no url"}
    state, body = fetch(url, timeout)
    if state != "ok":
        return {"url": url, "outcome": state, "detail": body}
    page = squeeze(text_of(body))
    if quote and squeeze(quote) in page:
        return {"url": url, "outcome": "corroborated", "detail": "quote found"}
    found = [n for n in needles(fact) if n and n in page]
    if found:
        return {"url": url, "outcome": "corroborated", "detail": "found: " + ", ".join(found[:3])}
    return {"url": url, "outcome": "missing", "detail": "figure not found"}


def verify_fact(fact):
    sources = fact.get("sources") or []
    pubs = {str(s.get("publisher", "")).strip() for s in sources if isinstance(s, dict)}
    urls = {s.get("url", "") for s in sources if isinstance(s, dict)}
    checks = [check_source(s, fact) for s in sources[:2]]
    ok = any(c["outcome"] == "corroborated" for c in checks)
    two = len(pubs - {""}) >= 2 and len(urls) >= 2
    return ok and two, checks


# ---------------------------------------------------------------- photos from Commons
def commons_photos(query, want=3):
    q = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search"
         "&gsrsearch=" + urllib.parse.quote("filetype:bitmap " + query) +
         "&gsrnamespace=6&gsrlimit=25&prop=imageinfo&iiprop=url|extmetadata|size&iiurlwidth=2000")
    state, body = fetch(q, 30)
    if state != "ok":
        return []
    try:
        pages = (json.loads(body).get("query") or {}).get("pages") or {}
    except ValueError:
        return []
    out = []
    for _, p in pages.items():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        title = p.get("title", "")
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        artist = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", "")).strip()
        if not title or not lic or not artist:
            continue
        if not any(a in lic.lower() for a in ALLOWED):
            continue
        if (ii.get("width") or 0) < 1200:
            continue
        if (ii.get("mime") or "") not in ("image/jpeg", "image/png"):
            continue
        out.append({"file": title.split(":", 1)[-1].replace(" ", "_").lower()[:60],
                    "commons_page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                    "author": artist[:80], "licence": lic, "subject": title.split(":", 1)[-1],
                    "width": ii.get("width"), "url": ii.get("url")})
        if len(out) >= want:
            break
    return out


# ---------------------------------------------------------------- candidate stories
PROMPT = """You research stories for 'Bharat Unfolded', a Hindi YouTube Shorts series about India's
engineering, infrastructure, science and history. The audience is Indian and the tone is calm and factual.

Give me ONE new story as a single JSON object and nothing else, no markdown, no array:

{"slug":"two-or-three-english-words", "title":"<English YouTube title, under 90 characters, ends with ' | Bharat Unfolded #Shorts'>",
 "title_main":"<2-4 Hindi words>", "title_sub":"<2-4 Hindi words>", "angle":"<one English sentence: what the story is>",
 "stamp":"<one Hindi word: the single idea, e.g. समुद्र, चुनौती, रिकॉर्ड>", "photo_query":"<what to search on Wikimedia Commons>",
 "facts":[{"claim":"<one sentence, a fact a viewer would repeat>", "value":"<the figure, digits, or empty>", "unit":"<km, crore, metres, or empty>", "short":"<one Hindi word for the figure>",
           "sources":[{"url":"<page 1>","publisher":"<publisher 1>"},{"url":"<page 2>","publisher":"<publisher 2>"}]}]}

Rules, and a story that breaks one is discarded before it reaches the queue:
- 4 to 6 facts. Every fact needs TWO DIFFERENT publishers. Prefer official pages (PIB, a ministry,
  the project's own site, an official authority, Wikipedia) over news.
- No politics, no religion, no disputes, nothing about a living person's reputation.
- Never invent a URL. Use pages that exist and that state the fact. If you are not sure a page
  carries the figure, leave that fact out.
- The figure must be in digits exactly as the source gives it, with its unit.
- A hook-worthy fact beats a list of measurements: what it is, where, when, why it matters, and the
  one number that makes it surprising.
- Do not reuse these topics, which are already in the series: %s
%s"""


def loads_tolerant(t):
    """The model's JSON, with the small breakages models actually produce: fences, prose around
    the object, and raw control characters inside strings."""
    t = t.strip()
    t = re.sub(r"^```(?:json)?|```$", "", t).strip()
    for cand in (t, t[t.find("{"):] if "{" in t else t):
        try:
            return json.loads(cand)
        except ValueError:
            pass
        dec = json.JSONDecoder()
        try:
            return dec.raw_decode(cand)[0]
        except ValueError:
            pass
        cleaned = re.sub(r"[\x00-\x1f]", " ", cand)
        try:
            return dec.raw_decode(cleaned)[0]
        except ValueError as e:
            last = e
    print("parse failed: %s | tail: %s" % (last, t[-200:].replace("\n", " ")))
    return None


def parse_candidates(text):
    """Tolerant of fences and of an object wrapper, strict about what a candidate must carry."""
    data = loads_tolerant(text)
    if isinstance(data, dict) and data.get("slug") and data.get("facts"):
        data = [data]
    elif isinstance(data, dict):
        for k in ("stories", "candidates", "items", "data"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    if not isinstance(data, list):
        return []
    return [d for d in data if isinstance(d, dict) and d.get("slug") and d.get("facts")]


def next_number(existing):
    nums = [int(s.split("-")[0]) for s in existing if re.match(r"^\d+-", s)]
    return (max(nums) + 1) if nums else 1


def main():
    count = 5
    if "--count" in sys.argv:
        count = int(sys.argv[sys.argv.index("--count") + 1])
    dry = "--dry-run" in sys.argv
    probe_only = "--probe-only" in sys.argv

    ok, usage = probe_credits()
    with open(USAGE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": datetime.datetime.now(IST).isoformat(timespec="seconds"),
                             "kind": "credit_probe", "ok": ok, "usage": usage}, ensure_ascii=False) + "\n")
    if not ok:
        print("CREDITS EXHAUSTED: %s" % usage)
        return 3
    print("credit probe ok")
    if probe_only:
        return 0

    efields, erows = read_csv("episodes.csv")
    ffields, frows = read_csv("facts.csv")
    pfields, prows = read_csv("photos.csv")
    have = [r["slug"] for r in erows]
    titles = [r.get("title", "").split("|")[0].strip() for r in erows]

    accepted, rejected = [], []
    n0 = next_number(have)
    attempts, budget = 0, count * 2
    while len(accepted) < count and attempts < budget:
        attempts += 1
        avoid = titles + [str(a["cand"].get("title", "")) for a in accepted]
        feedback = ""
        if rejected:
            feedback = ("\n- The last attempt was rejected because %s. Do not repeat it." % rejected[-1][1][:200])
        text, usage = ask([{"role": "user", "content": PROMPT % ("; ".join(avoid), feedback)}])
        with open(USAGE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": datetime.datetime.now(IST).isoformat(timespec="seconds"),
                                 "kind": "grow_seeds_chat", "attempt": attempts, "usage": usage},
                                ensure_ascii=False) + "\n")
        cands = parse_candidates(text)
        if not cands:
            print("attempt %d: no story parsed (finish=%s, %d chars): %s"
                  % (attempts, usage.get("finish_reason"), len(text), text[:200].replace("\n", " ")))
            rejected.append(("(unparsed)", "the reply was not a story object"))
            continue
        c = cands[0]
        slug_words = re.sub(r"[^a-z0-9]+", "-", str(c.get("slug", "")).lower()).strip("-")[:40]
        if not slug_words:
            rejected.append(("(bad slug)", "no usable slug"))
            continue
        facts_ok, why = [], []
        for f in (c.get("facts") or [])[:6]:
            good, checks = verify_fact(f)
            if good:
                facts_ok.append(f)
            else:
                why.append("%s -> %s" % (str(f.get("claim"))[:50],
                                         ",".join("%s:%s" % (ch["outcome"], ch["detail"][:30]) for ch in checks)))
        if len(facts_ok) < 3:
            rejected.append((slug_words, "only %d fact(s) held up: %s" % (len(facts_ok), "; ".join(why[:2]))))
            continue
        photos = commons_photos(c.get("photo_query") or c.get("title", ""), 3)
        if len(photos) < 2:
            rejected.append((slug_words, "only %d clean Commons photo(s)" % len(photos)))
            continue
        accepted.append({"cand": c, "slug_words": slug_words, "facts": facts_ok, "photos": photos})
        print("attempt %d: %s held up (%d facts, %d photos)" % (attempts, slug_words, len(facts_ok), len(photos)))

    written = []
    for i, a in enumerate(accepted):
        c = a["cand"]
        slug = "%02d-%s" % (n0 + i, a["slug_words"])
        if slug in have:
            continue
        written.append(slug)
        if dry:
            print("would add %s: %d facts, %d photos" % (slug, len(a["facts"]), len(a["photos"])))
            continue
        erows.append({"slug": slug, "status": "ready", "pillar": "", "title": str(c.get("title", ""))[:120],
                      "title_main": str(c.get("title_main", ""))[:40], "title_sub": str(c.get("title_sub", ""))[:40],
                      "angle": str(c.get("angle", ""))[:200], "stamp": str(c.get("stamp", ""))[:20],
                      "added_by": "instinct-grow", "added_on": today()})
        for f in a["facts"]:
            s1, s2 = (f["sources"] + [{}, {}])[:2]
            frows.append({"slug": slug, "claim": f.get("claim", ""), "value": f.get("value", ""),
                          "unit": f.get("unit", ""), "short": f.get("short", ""),
                          "src1_url": s1.get("url", ""), "src1_publisher": s1.get("publisher", ""), "src1_quote": s1.get("quote", ""),
                          "src2_url": s2.get("url", ""), "src2_publisher": s2.get("publisher", ""), "src2_quote": s2.get("quote", "")})
        for ph in a["photos"][:4]:
            prows.append({"slug": slug, "file": ph["file"], "commons_page": ph["commons_page"],
                          "author": ph["author"], "licence": ph["licence"], "subject": ph["subject"]})

    print("accepted %d, rejected %d" % (len(written), len(rejected)))
    for slug, why in rejected:
        print("  rejected %s: %s" % (slug, why))
    if dry or not written:
        return 0 if len(written) >= count else 4
    write_csv("episodes.csv", efields, erows)
    write_csv("facts.csv", ffields, frows)
    write_csv("photos.csv", pfields, prows)
    # the day's accepted stories, for the Notion side
    with open(os.path.join(SEEDS, "grown.jsonl"), "a", encoding="utf-8") as fh:
        for a, slug in zip(accepted, written):
            fh.write(json.dumps({"slug": slug, "added_on": today(), "title": a["cand"].get("title"),
                                 "facts": [f.get("claim") for f in a["facts"]],
                                 "sources": [[s.get("url") for s in (f.get("sources") or [])[:2]] for f in a["facts"]],
                                 "photos": [p["commons_page"] for p in a["photos"]]}, ensure_ascii=False) + "\n")
    return 0 if len(written) >= count else 4


if __name__ == "__main__":
    sys.exit(main())
