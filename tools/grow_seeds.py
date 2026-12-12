"""Stage 0: grow the story bucket, and the only place a story enters it.

The writer model proposes a story and its claims. It is not trusted with URLs: the pipeline finds
the pages itself. Every figure is checked against the English Wikipedia article for the topic (found
through the search API, so no invented links) and then against a second, different publisher found
by a web search for that figure. A fact survives only when both carry the figure near the claim's own
words. A story needs three surviving facts and two Wikimedia Commons photos with an allowed licence.
Nothing that fails is written.

Output: content/seeds/episodes.csv, facts.csv, photos.csv (status=ready, added_by=instinct-grow),
content/seeds/grown.jsonl (the day's accepted stories, for the Notion side) and content/usage.jsonl
(what the run spent). content/topics/<slug>.json comes from tools/seed_from_sheet.py afterwards.

Usage: python3 tools/grow_seeds.py --count 5 [--dry-run] [--probe-only]
Exit: 0 fine, 3 credits exhausted (nothing written), 4 fewer than asked (what passed is written)
"""
import csv
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = os.path.join(ROOT, "content", "seeds")
TOPICS = os.path.join(ROOT, "content", "topics")
USAGE = os.path.join(ROOT, "content", "usage.jsonl")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
KEY = os.environ.get("SARVAM_API_KEY", "")
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_API = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"   # free tier: 30 rpm, 1,000 requests and 200,000 tokens a day
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-3.5-flash-lite"   # free tier: input and output free of charge
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent"
API = "https://api.sarvam.ai/v2/chat/completions"
MODEL = "sarvam-105b"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
# Wikimedia asks for a named client with a contact page; a browser UA from a datacenter gets 429.
WIKI_UA = "bharat-unfolded-seedcheck/1.0 (https://github.com/doofasad/bharat-unfolded)"
ALLOWED = ("cc0", "public domain", "cc by 4.0", "cc by-sa 4.0", "cc by 3.0", "cc by-sa 3.0",
           "cc by 2.5", "cc by-sa 2.5", "cc by 2.0", "cc by-sa 2.0", "godl")
OFFICIAL = (".gov.in", ".nic.in", ".gov", "pib.gov.in", "indianrailways.gov.in", "isro.gov.in")
# Words that name a kind of thing rather than a subject. They never make two stories the same one.
GENERIC = {"india", "indian", "bridge", "bridges", "tunnel", "tunnels", "dam", "dams", "port", "ports",
           "metro", "airport", "airports", "rail", "railway", "railways", "road", "roads", "highway",
           "express", "expressway", "corridor", "city", "town", "village", "first", "second", "longest",
           "tallest", "largest", "deepest", "highest", "biggest", "world", "new", "old", "sea", "river",
           "water", "power", "station", "line", "lines", "network", "project", "projects", "link",
           "links", "pass", "lake", "temple", "fort", "island", "beach", "coastal", "trans", "harbour",
           "harbor", "creek", "bay", "valley", "canal", "barrage", "plant", "refinery", "terminal",
           "flyover", "underpass", "overpass", "national", "state", "south", "north", "east", "west",
           "central", "greater", "district", "region", "zone", "phase", "built", "made", "gets",
           "western", "eastern", "northern", "southern", "north", "south", "east", "west", "ghats",
           "coast", "coastal", "upper", "lower", "inner", "outer", "greater"}
STOP = {"the", "and", "for", "with", "that", "this", "from", "was", "were", "has", "have", "its",
        "into", "over", "than", "then", "been", "being", "which", "while", "about", "after", "also",
        "india", "indian", "first", "only", "most", "more", "made", "built", "used", "one", "two"}


# ---------------------------------------------------------------- io
def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_csv(name):
    path = os.path.join(SEEDS, name)
    if not os.path.exists(path):
        return [], []
    with open(path, encoding="utf-8", newline="") as fh:
        r = csv.DictReader(fh)
        return list(r.fieldnames or []), list(r)


def write_csv(name, fields, rows):
    with open(os.path.join(SEEDS, name), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def log_usage(entry):
    entry["at"] = datetime.datetime.now(IST).isoformat(timespec="seconds")
    os.makedirs(os.path.dirname(USAGE), exist_ok=True)
    with open(USAGE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def today():
    return datetime.datetime.now(IST).date().isoformat()


# ---------------------------------------------------------------- http
def fetch(url, timeout=25, want_json=False, tries=2):
    ua = WIKI_UA if "wikipedia.org/w/api.php" in url or "commons.wikimedia.org/w/api.php" in url else UA
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,application/json,*/*",
                                                   "Accept-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(4_000_000)
                body = raw.decode(r.headers.get_content_charset() or "utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt + 1 < tries:
                time.sleep(3)
                continue
            return None, "HTTP %s" % e.code
        except Exception as e:
            return None, str(e)[:80]
    if want_json:
        try:
            return json.loads(body), ""
        except ValueError:
            return None, "not json"
    return body, ""


def text_of(page):
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?s)<[^>]+>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(page)).strip()


def flat(s):
    return re.sub(r"\s+", " ", str(s)).casefold()


# ---------------------------------------------------------------- the panel of idea providers
class CreditGone(Exception):
    pass


class RateLimited(Exception):
    pass


def _openai_style(req):
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        if e.code == 402:
            raise CreditGone(detail)
        if e.code in (429, 500, 502, 503, 504):
            raise RateLimited("HTTP %s %s" % (e.code, detail))
        raise RuntimeError("HTTP %s %s" % (e.code, detail))
    choice = (payload.get("choices") or [{}])[0]
    usage = payload.get("usage") or {}
    usage["finish_reason"] = choice.get("finish_reason")
    return ((choice.get("message") or {}).get("content") or ""), usage


def call_groq(messages, max_tokens):
    body = json.dumps({"model": GROQ_MODEL, "messages": messages, "temperature": 0.6,
                       "max_tokens": max(max_tokens, 2000), "reasoning_effort": "low",
                       "response_format": {"type": "json_object"}}).encode()
    req = urllib.request.Request(GROQ_API, data=body,
                                 headers={"Authorization": "Bearer " + GROQ_KEY,
                                          "Content-Type": "application/json",
                                          "Accept": "application/json",
                                          "User-Agent": UA})
    return _openai_style(req)


def call_gemini(messages, max_tokens):
    contents = [{"role": "user" if m.get("role") != "assistant" else "model",
                 "parts": [{"text": m.get("content", "")}]} for m in messages]
    body = json.dumps({"contents": contents,
                       "generationConfig": {"temperature": 0.6, "maxOutputTokens": max(max_tokens, 2000),
                                            "responseMimeType": "application/json"}}).encode()
    req = urllib.request.Request(GEMINI_API % GEMINI_MODEL, data=body,
                                 headers={"x-goog-api-key": GEMINI_KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        if e.code in (429, 500, 502, 503, 504):
            raise RateLimited("HTTP %s %s" % (e.code, detail))
        raise RuntimeError("HTTP %s %s" % (e.code, detail))
    cand = (payload.get("candidates") or [{}])[0]
    text = "".join(part.get("text", "") for part in ((cand.get("content") or {}).get("parts") or []))
    um = payload.get("usageMetadata") or {}
    return text, {"prompt_tokens": um.get("promptTokenCount"),
                  "completion_tokens": um.get("candidatesTokenCount"),
                  "finish_reason": cand.get("finishReason")}


def call_sarvam(messages, max_tokens):
    body = json.dumps({"messages": messages, "temperature": 0.5, "max_tokens": max_tokens,
                       "model": MODEL, "reasoning_effort": "none"}).encode()
    req = urllib.request.Request(API, data=body, headers={"api-subscription-key": KEY,
                                                         "Content-Type": "application/json"})
    return _openai_style(req)


def panel():
    """Every free provider whose key is present. More than one is the point: ideas are
    brainstormed across models, not taken from one. Sarvam is only a fallback."""
    out = []
    if GROQ_KEY:
        out.append({"name": "groq", "model": GROQ_MODEL, "fn": call_groq})
    if GEMINI_KEY:
        out.append({"name": "gemini", "model": GEMINI_MODEL, "fn": call_gemini})
    if not out and KEY:
        out.append({"name": "sarvam", "model": MODEL, "fn": call_sarvam})
    return out


def probe_credits(provs):
    """Sarvam exposes no balance, so the smallest real call is the check: 402 means the
    organisation's credits are gone, a different thing from a 429. Free providers have no
    balance to exhaust."""
    if not any(p["name"] == "sarvam" for p in provs):
        return True, "free providers only: no balance to exhaust"
    try:
        call_sarvam([{"role": "user", "content": "hi"}], 1)
    except CreditGone as e:
        return False, str(e)
    return True, "sarvam credits available"


ARTICLE_PROMPT = """You write ONE story for 'Bharat Unfolded', a Hindi YouTube Shorts series about India's
engineering, infrastructure, science and history. This time the source comes first: below is a Wikipedia
article that already exists and already carries citations. Write the story from THIS article only.

ARTICLE: %(title)s

TEXT:
%(text)s

CITATIONS THE ARTICLE ALREADY CARRIES (for your own sense of what is solid):
%(refs)s

Give me ONE story as a single JSON object and nothing else, no markdown, no array:

{"slug":"two-or-three-english-words", "title":"<English YouTube title, under 90 characters, ends with ' | Bharat Unfolded #Shorts'>",
 "title_main":"<2-4 Hindi words>", "title_sub":"<2-4 Hindi words>",
 "angle":"<one English sentence: the single surprising or human thing in this story, and why a stranger should care - name the person, the obstacle, the surprise or what changed for people. Not the size, not the opening date.>",
 "stamp":"<one Hindi word: the single idea, e.g. समुद्र, चुनौती, रिकॉर्ड>",
 "wiki":"%(title)s",
 "photo_query":"<what to search on Wikimedia Commons>",
 "facts":[{"claim":"<one sentence, a fact a viewer would repeat>", "value":"<the figure in digits, or empty>", "unit":"<km, crore, metres, or empty>", "short":"<one Hindi word for the figure>"}]}

Rules, and a story that breaks one is discarded:
- Every fact must be a sentence from the TEXT above, kept as close to its wording as you can, with its
  figure intact. You may shorten it, but do not paraphrase the figure's sentence into your own words:
  the pipeline finds that exact sentence in the article and then checks the figure in the citations that
  sentence carries. Do not add a figure that is not in the text, do not round one, do not bring in
  anything you know from elsewhere. A figure that is not in the text is a failed story.
- 5 facts, each carrying a number or a year from the text.
- No politics, no religion, no disputes, nothing about a living person's reputation.
- The angle is the reason a stranger keeps watching. "It is the longest" and "it opened recently" are not
  angles. An angle says who was stuck, what it cost them, what was surprising, or what changed for people.
- Do not reuse these topics, which are already in the series: %(avoid)s
"""


def article_prompt(wiki, avoid, sentences=None):
    """The prompt for article-first mode. When cited sentences are available they replace the raw
    text: the model then writes from figures that already have a citation behind them."""
    if sentences:
        lines = []
        for i, s in enumerate(sentences, 1):
            lines.append("%d. %s" % (i, s["sentence"]))
            for u in s["refs"][:2]:
                lines.append("     cited: " + u)
        text = "SENTENCES THAT CARRY A CITATION:\n" + "\n".join(lines)
    else:
        text = "TEXT:\n" + str(wiki.get("text") or "")[:6000]
    refs = [u for u in (wiki.get("links") or [])][:12]
    return ARTICLE_PROMPT % {"title": wiki.get("title", ""), "text": text,
                             "refs": "\n".join("- " + u for u in refs) or "- none listed",
                             "avoid": "; ".join(avoid[:250])}


def gather_from_article(provs, answered, wiki, avoid, sentences=None):
    """One story per provider that can still answer, written to a named article."""
    out = []
    prompt = article_prompt(wiki, avoid, sentences)
    for p in provs:
        st = answered[p["name"]]
        if st["error"] or st["calls"] >= st["cap"]:
            continue
        st["calls"] += 1
        try:
            text, usage = p["fn"]([{"role": "user", "content": prompt}], 2000)
        except (RateLimited, RuntimeError, SystemExit, CreditGone) as e:
            st["error"] = str(e)[:80]
            print("  %s: %s" % (p["name"], str(e)[:120]))
            continue
        log_usage({"kind": "grow_seeds_chat", "provider": p["name"], "model": p["model"], "usage": usage})
        cand = parse_story(text)
        if cand:
            st["stories"] += 1
            out.append({"provider": p["name"], "cand": cand})
        else:
            st["unparsed"] += 1
            print("  %s: no story parsed on %s" % (p["name"], wiki.get("title", "")[:50]))
    return out


def gather(provs, answered, avoid, extra="", quiet=False):
    """One story from every provider that can still answer this round."""
    out = []
    prompt = build_prompt(avoid, "", extra)
    for p in provs:
        st = answered[p["name"]]
        if st["error"] or st["calls"] >= st["cap"]:
            continue
        st["calls"] += 1
        try:
            text, usage = p["fn"]([{"role": "user", "content": prompt}], 2000)
        except RateLimited as e:
            print("  %s: %s - retrying once in 10s" % (p["name"], str(e)[:80]))
            time.sleep(10)
            try:
                text, usage = p["fn"]([{"role": "user", "content": prompt}], 2000)
            except (RateLimited, RuntimeError) as e2:
                st["error"] = str(e2)[:80]
                print("  %s: still failing, sitting out (%s)" % (p["name"], str(e2)[:120]))
                continue
        except CreditGone:
            st["error"] = "credits exhausted"
            print("  %s: credits exhausted, sitting out" % p["name"])
            continue
        except (RuntimeError, SystemExit) as e:
            st["error"] = str(e)[:80]
            print("  %s: %s" % (p["name"], str(e)[:160]))
            continue
        log_usage({"kind": "grow_seeds_chat", "provider": p["name"], "model": p["model"], "usage": usage})
        cand = parse_story(text)
        if cand:
            st["stories"] += 1
            out.append({"provider": p["name"], "cand": cand})
        else:
            st["unparsed"] += 1
            print("  %s: no story parsed (finish=%s, %d chars): %s"
                  % (p["name"], usage.get("finish_reason"), len(text), text[:120].replace("\n", " ")))
    return out


# ---------------------------------------------------------------- sources found by the pipeline
def strip_wikitext(t):
    for _ in range(6):
        t2 = re.sub(r"\{\{[^{}]*\}\}", " ", t)
        if t2 == t:
            break
        t = t2
    t = re.sub(r"<ref[^>]*/>", "", t)
    t = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", t)   # [[link|text]] -> text
    t = re.sub(r"\[\[([^\]]*)\]\]", r"\1", t)             # [[link]] -> link
    t = re.sub(r"''+", "", t)
    t = re.sub(r"\[https?://[^\]]*\]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def wiki_article(query):
    """The English Wikipedia article for a topic: its sentences, the citations sitting in each
    sentence, and its lead image. The wikitext is used because it still has the <ref> tags in place,
    so a figure and the source that supports it stay together."""
    q = ("https://en.wikipedia.org/w/api.php?action=query&format=json&list=search&srlimit=5&srsearch="
         + urllib.parse.quote(query))
    data, err = fetch(q, want_json=True)
    if not data:
        print("  wiki search failed: %s" % err)
        return None
    hits = ((data.get("query") or {}).get("search") or [])
    if not hits:
        return None
    title = hits[0]["title"]
    q2 = ("https://en.wikipedia.org/w/api.php?action=parse&format=json&formatversion=2&prop=wikitext|text&page="
          + urllib.parse.quote(title))
    data2, _ = fetch(q2, 30, want_json=True)
    wikitext = ((data2 or {}).get("parse") or {}).get("wikitext") or ""
    rendered = html.unescape(((data2 or {}).get("parse") or {}).get("text") or "")
    if len(wikitext) < 1500:
        return None
    real = ((data2 or {}).get("parse") or {}).get("title", title)

    chunks, all_refs = [], []
    for raw in re.split(r"(?<=[.!?])\s+", wikitext):
        refs = []
        for m in re.finditer(r"<ref[^>]*>(.*?)</ref>", raw, re.S):
            for u in re.findall(r"https?://[^\s\|\]\}<]+", m.group(1)):
                u = html.unescape(u.rstrip(".,;"))
                host = urllib.parse.urlparse(u).netloc.lower()
                if any(b in host for b in ("wikipedia.org", "wikimedia.org", "doi.org", "archive.org",
                                           "youtube.com", "facebook.com", "x.com", "twitter.com",
                                           "instagram.com", "google.com/books", "jstor.org")):
                    continue
                if u not in refs:
                    refs.append(u)
        text = strip_wikitext(raw)
        if len(text) < 40:
            continue
        chunks.append({"text": text, "refs": refs})
        for u in refs:
            if u not in all_refs:
                all_refs.append(u)
    full = " ".join(c["text"] for c in chunks)
    if len(full) < 400:
        return None
    qe = ("https://en.wikipedia.org/w/api.php?action=query&format=json&prop=extracts&explaintext=1"
          "&redirects=1&titles=" + urllib.parse.quote(real))
    datae, _ = fetch(qe, want_json=True)
    extract = ""
    for pg in (((datae or {}).get("query") or {}).get("pages") or {}).values():
        extract = pg.get("extract") or ""
    if len(extract) > len(full):
        full = extract
    # figures that only exist in the infobox or a table still have to be checkable
    for table in re.findall(r'<table class="[^"]*infobox[^"]*"[^>]*>(.*?)</table>', rendered, re.S):
        rows = " ".join(text_of(r) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S))
        if rows:
            chunks.append({"text": rows, "refs": [u for u in re.findall(r'href="(https?://[^"]+)"', table)
                                                  if not any(b in u for b in ("wikipedia.org", "wikimedia.org"))]})
            full += " " + rows
    q3 = ("https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=original&titles="
          + urllib.parse.quote(real))
    data3, _ = fetch(q3, want_json=True)
    image = ""
    for pg in (((data3 or {}).get("query") or {}).get("pages") or {}).values():
        image = (pg.get("original") or {}).get("source", "")
    all_refs.sort(key=lambda u: (0 if any(d in u.lower() for d in OFFICIAL) else 1))
    return {"title": real,
            "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_")),
            "text": full, "paragraphs": chunks, "links": all_refs[:60], "image": image}


def search_links(query, limit=8):
    """Result links from a plain search page. DuckDuckGo first, Mojeek as the fallback."""
    out = []
    body, _ = fetch("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query), 25)
    if body:
        for m in re.finditer(r'href="(?:https?://duckduckgo\.com/l/\?uddg=)?([^"]+)"[^>]*class="result__a"', body):
            pass
        for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"', body):
            u = html.unescape(m.group(1))
            if "uddg=" in u:
                u = urllib.parse.unquote(re.search(r"uddg=([^&]+)", u).group(1))
            out.append(u)
        if not out:
            for m in re.finditer(r'href="(//duckduckgo\.com/l/\?uddg=[^"]+)"', body):
                u = urllib.parse.unquote(re.search(r"uddg=([^&]+)", m.group(1)).group(1))
                out.append(u)
    if not out:
        body, _ = fetch("https://www.mojeek.com/search?q=" + urllib.parse.quote(query), 25)
        if body:
            for m in re.finditer(r'<a class="ob" href="(https?://[^"]+)"', body):
                out.append(html.unescape(m.group(1)))
    clean = []
    for u in out:
        u = u.split("&rut=")[0]
        if not u.startswith("http"):
            continue
        host = urllib.parse.urlparse(u).netloc.lower()
        if any(b in host for b in ("wikipedia.org", "wikimedia.org", "duckduckgo", "mojeek", "google.",
                                   "facebook.com", "youtube.com", "x.com", "twitter.com")):
            continue
        if u not in clean:
            clean.append(u)
    return clean[:limit]


def figure_variants(fact):
    value = str(fact.get("value", "")).strip()
    unit = str(fact.get("unit", "")).strip()
    out = set()
    if value:
        out.add(value)
        out.add(value.replace(",", ""))
        if value.replace(",", "").replace(".", "").isdigit():
            try:
                n = float(value.replace(",", ""))
                if n == int(n):
                    out.add("{:,}".format(int(n)))
                    out.add(str(int(n)))
            except ValueError:
                pass
    else:
        for d in re.findall(r"\d[\d,.]*", str(fact.get("claim", ""))):
            out.add(d)
    return {v for v in out if v}


def keywords(claim):
    words = re.findall(r"[a-z]{4,}", flat(claim))
    return [w for w in words if w not in STOP][:12]


def carries(text, fact, need_words=2):
    """The figure has to appear in the page, near enough to the claim's own words that it is the
    same fact and not a coincidence."""
    page = flat(text)
    keys = keywords(fact.get("claim", ""))
    for fig in figure_variants(fact):
        f = flat(fig)
        start = 0
        while True:
            i = page.find(f, start)
            if i < 0:
                break
            window = page[max(0, i - 350):i + 350]
            hit = sum(1 for k in keys if k in window)
            if hit >= need_words:
                return True, fig
            start = i + 1
    return False, ""


DEAD_HOSTS = set()


def get_page(url, cache, timeout=12):
    host = urllib.parse.urlparse(url).netloc.lower()
    if host in DEAD_HOSTS:
        return ""
    if url in cache:
        return cache[url]
    body, _ = fetch(url, timeout)
    text = text_of(body) if body else ""
    if not text:
        DEAD_HOSTS.add(host)
    cache[url] = text
    return text


def as_fact(f):
    """A fact as the checks want it. The models mostly answer with objects
    ({"claim": ..., "value": ..., "unit": ...}), but now and then with a bare string, which used to
    crash the whole run at the first fact check and throw away every candidate in it."""
    if isinstance(f, dict):
        return f
    text = str(f or "").strip()
    return {"claim": text, "value": None, "unit": ""}


def check_fact(fact, wiki, cache):
    """Two different publishers. First the article paragraph that carries the figure; then one of
    that paragraph's own citations, which is a real URL the article stands behind. A web search for
    the figure is the fallback when a paragraph has no usable citation."""
    claim = str(fact.get("claim", "")).strip()
    ok_wiki, fig = carries(wiki["text"], fact)
    if not ok_wiki:
        return None, "not in %s (%s)" % (wiki["title"], ", ".join(figure_variants(fact)) or "no figure")
    candidates = []
    for para in wiki.get("paragraphs", []):
        good, _ = carries(para["text"], fact, need_words=1)
        if good:
            candidates.extend(para["refs"])
    candidates = candidates + [u for u in wiki.get("links", []) if u not in candidates]
    seen = set()
    for url in candidates[:10]:
        if url in seen:
            continue
        seen.add(url)
        page_text = get_page(url, cache)
        if not page_text:
            continue
        good, _ = carries(page_text, fact, need_words=1)
        if good:
            return {"claim": claim, "value": fact.get("value", ""), "unit": fact.get("unit", ""),
                    "short": fact.get("short", ""),
                    "sources": [{"url": wiki["url"], "publisher": "en.wikipedia.org", "quote": ""},
                                {"url": url, "publisher": urllib.parse.urlparse(url).netloc.replace("www.", ""),
                                 "quote": ""}]}, ""
    for url in search_links("%s %s" % (fig, " ".join(keywords(claim)[:4])), 5):
        page_text = get_page(url, cache)
        if not page_text:
            continue
        good, _ = carries(page_text, fact, need_words=1)
        if good:
            return {"claim": claim, "value": fact.get("value", ""), "unit": fact.get("unit", ""),
                    "short": fact.get("short", ""),
                    "sources": [{"url": wiki["url"], "publisher": "en.wikipedia.org", "quote": ""},
                                {"url": url, "publisher": urllib.parse.urlparse(url).netloc.replace("www.", ""),
                                 "quote": ""}]}, ""
    if candidates:
        return None, "figure %s in the article but none of its %d citation(s) carried it" % (fig, len(seen))
    return None, "figure %s in the article but that paragraph cites nothing" % fig


# ---------------------------------------------------------------- photos
def commons_search(query, want=3):
    q = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search"
         "&gsrsearch=" + urllib.parse.quote("filetype:bitmap " + query) +
         "&gsrnamespace=6&gsrlimit=30&prop=imageinfo&iiprop=url|extmetadata|size|mime&iiurlwidth=2000")
    data, _ = fetch(q, 30, want_json=True)
    out = []
    pages = ((data or {}).get("query") or {}).get("pages") or {}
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
        mime = ii.get("mime") or ""
        if mime and mime not in ("image/jpeg", "image/png"):
            continue
        out.append({"file": title.split(":", 1)[-1].replace(" ", "_").lower()[:60],
                    "commons_page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                    "author": artist[:80], "licence": lic, "subject": title.split(":", 1)[-1],
                    "width": ii.get("width")})
        if len(out) >= want:
            break
    return out


def commons_file_for_image_url(url):
    """The Commons file page behind a Wikipedia lead image, if it is a free one."""
    name = urllib.parse.unquote(url.rsplit("/", 1)[-1])
    if not name:
        return None
    q = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&titles=File:"
         + urllib.parse.quote(name) + "&prop=imageinfo&iiprop=url|extmetadata|size")
    data, _ = fetch(q, 25, want_json=True)
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    for _, p in pages.items():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        artist = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", "")).strip()
        if not lic or not artist or not any(a in lic.lower() for a in ALLOWED):
            return None
        if (ii.get("width") or 0) < 1200:
            return None
        return {"file": name.lower()[:60],
                "commons_page": "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(name),
                "author": artist[:80], "licence": lic, "subject": name, "width": ii.get("width")}
    return None


def find_photos(cand, wiki):
    seen, photos = set(), []

    def add(items):
        for p in items:
            if p["commons_page"] in seen:
                continue
            seen.add(p["commons_page"])
            photos.append(p)

    add(commons_search(cand.get("photo_query") or cand.get("title", ""), 3))
    if len(photos) < 2 and wiki:
        add(commons_search(wiki["title"], 3))
        lead = commons_file_for_image_url(wiki.get("image", ""))
        if lead:
            add([lead])
    if len(photos) < 2:
        add(commons_search(" ".join(keywords(cand.get("title", ""))[:3]), 3))
    return photos[:4]


# ---------------------------------------------------------------- the story prompt
PROMPT = """You research stories for 'Bharat Unfolded', a Hindi YouTube Shorts series about India's
engineering, infrastructure, science and history. The audience is Indian and the tone is calm and factual.

Give me ONE new story as a single JSON object and nothing else, no markdown, no array:

{"slug":"two-or-three-english-words", "title":"<English YouTube title, under 90 characters, ends with ' | Bharat Unfolded #Shorts'>",
 "title_main":"<2-4 Hindi words>", "title_sub":"<2-4 Hindi words>",
 "angle":"<one English sentence: the single surprising or human thing in this story, and why a stranger should care - name the person, the obstacle, the surprise or what changed for people. Not the size, not the opening date.>",
 "stamp":"<one Hindi word: the single idea, e.g. समुद्र, चुनौती, रिकॉर्ड>",
 "wiki":"<the exact English Wikipedia article title this story is about>",
 "photo_query":"<what to search on Wikimedia Commons>",
 "facts":[{"claim":"<one sentence, a fact a viewer would repeat>", "value":"<the figure in digits, or empty>", "unit":"<km, crore, metres, or empty>", "short":"<one Hindi word for the figure>"}]}

Rules, and a story that breaks one is discarded before it reaches the queue:
- The story must have a Wikipedia article (that is where your figures are checked), so pick a real,
  named subject: a bridge, tunnel, dam, launch, mission, project, plant, line.
- 5 facts. Each must contain a number or a year, because every figure is checked against the article
  and then against a second publisher.
- No politics, no religion, no disputes, nothing about a living person's reputation.
- Use the figure exactly as the sources give it. Never invent or round a number.
- A hook-worthy fact beats a list of measurements: what it is, where, when, why it matters, and the
  one number that makes it surprising.
- The angle is the reason a stranger keeps watching, not a label for the subject. "It is the longest
  sea bridge" and "it opened recently" are not angles and the story is thrown away. An angle says who
  was stuck, what it cost them, what was surprising, or what changed for people once it was built.
- Two stories with the same angle are the same story, even about different subjects. Do not send a
  second angle that only swaps the bridge for a tunnel.
- Do not reuse these topics, which are already in the series: %s
%s"""

# the recency line and the weekly railway-history theme
RECENT = ("Today is %s. Lean towards recent news: a line, tunnel, port, plant, launch, mission or record "
          "that opened or happened in the last 18 months, so the story feels current.")
HISTORY = ("This week the story comes from the HISTORY OF INDIAN RAILWAYS instead of current news: a "
           "pre-2000 line, bridge, workshop, station, locomotive, ghat section or railway event. Pick "
           "something genuinely interesting and not the obvious one.")


def month_year():
    now = datetime.datetime.now(IST)
    return now.strftime("%B %Y")


def history_week():
    """One story a week comes from railway history instead of the news: Sunday, or --history."""
    if "--history" in sys.argv:
        return True
    return datetime.datetime.now(IST).weekday() == 6


def build_prompt(avoid, feedback, extra=""):
    """The made-list is passed whole: a repeated topic costs a whole candidate slot."""
    text = PROMPT % ("; ".join(avoid[:250]), feedback)
    text += "\n- " + (RECENT % month_year())
    if history_week():
        text += "\n- " + HISTORY
    return text + extra


def loads_tolerant(t):
    """The model's JSON, with the breakages models actually produce: fences, prose around the
    object, raw control characters inside strings."""
    t = (t or "").strip()
    t = re.sub(r"^```(?:json)?|```$", "", t).strip()
    last = None
    for cand in [c for c in (t, t[t.find("{"):] if "{" in t else t) if c]:
        for attempt in (cand, re.sub(r"[\x00-\x1f]", " ", cand)):
            try:
                return json.JSONDecoder().raw_decode(attempt)[0]
            except ValueError as e:
                last = e
    print("parse failed: %s | tail: %s" % (last, t[-160:].replace("\n", " ")))
    return None


def parse_story(text):
    data = loads_tolerant(text)
    if isinstance(data, dict) and data.get("slug") and data.get("facts"):
        return data
    return None


def signature(text):
    """The subject words in a name: proper nouns, with the generic kind-of-thing words dropped."""
    words = re.findall(r"[a-z][a-z0-9]{3,}", flat(text))
    return {w for w in words if w not in STOP and w not in GENERIC and not w.isdigit()}


def existing_subjects():
    """Everything the channel has already used, published included: the queue (posted episodes have
    no topic file), every topic file, the sheet, and the subjects this tool has already added."""
    labels = []

    def add(label):
        label = str(label or "").split("|")[0].strip()
        if label and label not in labels:
            labels.append(label)

    qp = os.path.join(ROOT, "content", "queue.json")
    if os.path.exists(qp):
        for ep in (load(qp) or {}).get("episodes", []):
            add(ep.get("title", ""))
            add(os.path.basename(str(ep.get("dir", ""))))
    if os.path.isdir(TOPICS):
        for name in sorted(os.listdir(TOPICS)):
            if name.endswith(".json"):
                d = load(os.path.join(TOPICS, name)) or {}
                add(d.get("title", ""))
                add(name[:-5])
    _, rows = read_csv("episodes.csv")
    for r in rows:
        add(r.get("title", ""))
        add(r.get("slug", ""))
    used_path = os.path.join(SEEDS, "used_topics.txt")
    if os.path.exists(used_path):
        with open(used_path, encoding="utf-8") as fh:
            for line in fh:
                add(line.strip())
    return [(label, signature(label)) for label in labels]


def already_covered(title, subjects, strict=False):
    """The label this subject collides with, or None. A subject is the same one when the
    distinctive words overlap by most of the shorter name.

    strict=True is for filtering a pool of candidates before any model is asked about them, where
    over-filtering costs nothing and letting a made subject through costs a whole attempt. It uses the
    loose rule: every distinctive word of a made label appearing in the candidate is enough. That is
    how "Delhi Metro" is caught even though "Delhi" is common across the made-list.
    """
    sig = signature(title)
    if not sig:
        return None
    df = {}
    for _label, _other in subjects:
        for _w in _other:
            df[_w] = df.get(_w, 0) + 1
    for label, other in subjects:
        if not other:
            continue
        shared = sig & other
        if not shared:
            continue
        if strict and other <= sig:
            return label
        # Two shared distinctive words are the bar. One word was enough before, and on 12 Dec 2026
        # that rejected "Uttarakhand tunnel rescue" as a duplicate of a Kolkata Metro episode, and
        # "ITO Barrage" as a duplicate of Delhi Metro, purely because a common word appeared in both.
        # The single exception is a long proper noun that names the subject on its own: every
        # distinctive word of the existing label appears in the candidate AND that label's only word
        # is eight characters or more, which is what "Mullaperiyar" against "Mullaperiyar Dam" is.
        if len(shared) >= 2 and len(shared) >= max(2, round(0.6 * min(len(sig), len(other)))):
            return label
        # A one-word subject still counts, but only when that word is rare in the made-list: at most
        # two labels carry it, which covers an episode's title and its slug. "Chenab" qualifies.
        # "Delhi" does not, because two different episodes carry it, and matching on it is how a
        # barrage became a duplicate of a metro.
        if other <= sig and len(other) == 1 and df.get(next(iter(other)), 0) <= 2:
            return label
    return None


def slug_from_title(title):
    t = re.sub(r"\s*\([^)]*\)", "", title).lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40]


def next_number(existing):
    nums = [int(s.split("-")[0]) for s in existing if re.match(r"^\d+-", s)]
    return (max(nums) + 1) if nums else 1


# ---------------------------------------------------------------- main
ANGLE_BIGNESS = re.compile(r"\b(largest|biggest|tallest|longest|highest|deepest|widest|first|newest|"
                           r"world'?s|asia'?s|india'?s|opened|opening|inaugurated|launched|recently|new)\b")
ANGLE_STAKE = ("people", "passenger", "commuter", "driver", "farmer", "worker", "villager", "fisher",
               "family", "families", "student", "school", "hospital", "patient", "trader", "market",
               "job", "income", "money", "hour", "hours", "day", "days", "week", "month", "winter",
               "monsoon", "time", "saved", "save", "cut", "blocked", "closed", "stuck", "stranded",
               "risk", "accident", "death", "safe", "struggle", "problem", "obstacle", "surprise",
               "instead", "longer", "until", "because", "so that", "means", "cheaper", "faster",
               "easier", "harder", "water", "power", "traffic", "pollution", "travel", "journey",
               "wait", "delay", "cost", "afford", "lost", "gain", "protect", "rescue", "change",
               "changed", "no longer", "shorter", "smoother")


def weak_angle(angle):
    """The angle has to be a reason to watch. 'It is big' and 'it opened' are the two the owner named."""
    a = flat(str(angle or "")).lower()
    words = re.findall(r"[a-z']+", a)
    if ANGLE_BIGNESS.search(a) and not any(s in a for s in ANGLE_STAKE):
        return "only says it is big or new"
    if len(words) < 10:
        return "too short to name a stake"
    if not any(s in a for s in ANGLE_STAKE):
        return "does not say why a stranger should care"
    return ""


def same_angle(a, b):
    """Two angles are one story when most of the shorter one's distinctive words are in the other."""
    wa = {w for w in re.findall(r"[a-z][a-z0-9]{2,}", flat(str(a or "")).lower()) if w not in STOP}
    wb = {w for w in re.findall(r"[a-z][a-z0-9]{2,}", flat(str(b or "")).lower()) if w not in STOP}
    if not wa or not wb:
        return False
    shared = wa & wb
    return len(shared) >= 4 and len(shared) >= 0.6 * min(len(wa), len(wb))


def verify(cand, subjects, angles=(), wiki=None):
    """The gate. Same checks no matter which model proposed the story.

    wiki is the article the caller already resolved. Article-first mode passes it so the facts are
    judged against the page the model was actually shown, instead of a second resolution that could
    land somewhere else (that mismatch caused 16 of the 60 rejections on 11-12 Dec).
    """
    early = already_covered(str(cand.get("title", "")), subjects)
    if early:
        return None, "already in the channel: %s" % early[:60]
    why_angle = weak_angle(cand.get("angle"))
    if why_angle:
        return None, "weak angle, %s: %r" % (why_angle, str(cand.get("angle"))[:90])
    for old_angle in angles:
        if same_angle(cand.get("angle"), old_angle):
            return None, "same angle as an accepted story: %s" % str(old_angle)[:90]
    if wiki is None:
        wiki = wiki_article(cand.get("wiki") or cand.get("title", ""))
        if not wiki:
            return None, "no Wikipedia article found for %r" % str(cand.get("wiki"))[:60]
    slug_words = slug_from_title(wiki["title"])
    covered = already_covered(wiki["title"], subjects)
    if covered:
        return None, "already in the channel: %s" % covered[:60]
    kept, why, cache = [], [], {}
    for raw in (cand.get("facts") or [])[:6]:
        f = as_fact(raw)
        good, reason = check_fact(f, wiki, cache)
        if good:
            kept.append(good)
        else:
            why.append("%s -> %s" % (str(f.get("claim"))[:40], reason))
    if len(kept) < 3:
        return None, "only %d fact(s) held up on %s: %s" % (len(kept), wiki["title"], "; ".join(why[:3]))
    photos = find_photos(cand, wiki)
    if len(photos) < 2:
        return None, "only %d clean Commons photo(s)" % len(photos)
    return {"cand": cand, "slug_words": slug_words, "wiki": wiki, "facts": kept, "photos": photos}, ""


def main():
    count = 5
    if "--count" in sys.argv:
        count = int(sys.argv[sys.argv.index("--count") + 1])
    dry = "--dry-run" in sys.argv
    probe_only = "--probe-only" in sys.argv

    provs = panel()
    if not provs:
        raise SystemExit("FAIL: no idea provider. Set GROQ_API_KEY and/or GEMINI_API_KEY (both free).")
    print("panel: " + ", ".join("%s (%s)" % (p["name"], p["model"]) for p in provs))
    ok, info = probe_credits(provs)
    log_usage({"kind": "credit_probe", "ok": ok, "detail": str(info)[:200]})
    if not ok:
        print("CREDITS EXHAUSTED: %s" % info)
        return 3
    if probe_only:
        return 0

    efields, erows = read_csv("episodes.csv")
    ffields, frows = read_csv("facts.csv")
    pfields, prows = read_csv("photos.csv")
    have = [r["slug"] for r in erows]
    used_path = os.path.join(SEEDS, "used_topics.txt")
    subjects = existing_subjects()
    print("dedupe against %d existing subject(s)" % len(subjects))

    answered = {p["name"]: {"calls": 0, "cap": 6, "stories": 0, "unparsed": 0, "error": ""} for p in provs}
    accepted, rejected, angles = [], [], []

    # his own list first: ideas pasted into content/seeds/inbox.txt outrank anything a model offers
    inbox_path = os.path.join(SEEDS, "inbox.txt")
    pasted, used_inbox = [], []
    if os.path.exists(inbox_path):
        with open(inbox_path, encoding="utf-8") as fh:
            pasted = [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
    for line in pasted:
        if len(accepted) >= count:
            break
        topic = line.split("|")[0].strip()
        extra = ("\n- The story MUST be about: %s. Do not pick a different subject." % topic)
        pool = gather(provs, answered, [l for l, _ in subjects], extra=extra)
        if not pool:
            rejected.append((topic[:30], "no provider could research this pasted topic", "inbox"))
            continue
        got, why = verify(pool[0]["cand"], subjects, angles)
        if got:
            got["provider"] = pool[0]["provider"] + "+inbox"
            accepted.append(got)
            subjects.append((got["wiki"]["title"], signature(got["wiki"]["title"])))
            angles.append(str(got["cand"].get("angle", "")))
            used_inbox.append(line)
            print("inbox: %s held up via %s (%d facts, %d photos)"
                  % (got["slug_words"], pool[0]["provider"], len(got["facts"]), len(got["photos"])))
        else:
            rejected.append((topic[:30], why, "inbox"))

    if "--article-first" in sys.argv:
        import article_first as af
        print("article-first: reading the cached article pool")
        covered = lambda t: bool(already_covered(t, subjects))
        arts, note = af.load_cache(covered=covered)
        print("article cache: %s" % note)
        if not arts or note.startswith(("stale", "empty", "no cache")):
            # A stale or empty cache is rebuilt rather than trusted, because a cache that quietly
            # serves old articles is exactly the quiet failure this pipeline has already had once.
            print("rebuilding the pool at depth 2 with backoff; this takes a few minutes")
            af.build_cache()
            arts, note = af.load_cache(covered=covered)
            print("article cache after rebuild: %s" % note)
        if not arts:
            print("no usable articles in the pool; falling back to the model-proposes path")
            arts = []
        print("article pool: %d article(s) with citations, none already made" % len(arts))
        # one of each kind first, then a second of each kind only if the run still needs candidates
        wanted = max(6, count * 3)
        chosen = af.pick_varied(arts, wanted, per_type=1)
        if len(chosen) < wanted:
            chosen += af.pick_varied([a for a in arts if a not in chosen], wanted - len(chosen), per_type=1)
        print("this run will try %d article(s), one per kind: %s"
              % (len(chosen), ", ".join("%s (%s)" % (a["title"][:34], af.subject_type(a["title"]))
                                        for a in chosen[:8])))
        arts = chosen
        for art in arts:
            if len(accepted) >= count:
                break
            wiki = wiki_article(art["title"])
            if not wiki:
                rejected.append((art["title"][:30], "no article text could be read", "article-first"))
                continue
            sentences = af.cited_sentences(art["title"])
            if sentences:
                print("  %s: %d sentence(s) with a figure and a citation" % (art["title"][:50], len(sentences)))
            pool = gather_from_article(provs, answered, wiki, [l for l, _ in subjects], sentences)
            for item in pool:
                if len(accepted) >= count:
                    break
                got, why = verify(item["cand"], subjects, angles, wiki=wiki)
                if got:
                    got["provider"] = item["provider"]
                    accepted.append(got)
                    subjects.append((got["wiki"]["title"], signature(got["wiki"]["title"])))
                    angles.append(str(got["cand"].get("angle", "")))
                    print("%s: %s held up (%d facts, %d photos) on %s"
                          % (item["provider"], got["slug_words"], len(got["facts"]), len(got["photos"]),
                             got["wiki"]["title"]))
                else:
                    rejected.append((str(item["cand"].get("slug", ""))[:30], why, item["provider"]))
            if all(st["error"] for st in answered.values()):
                print("every provider is out; stopping the article loop")
                break

    rounds = 0
    while len(accepted) < count and rounds < max(2, count * 2):
        rounds += 1
        # the whole made-list, not the first forty: a candidate spent on Kochi Metro again is a
        # candidate wasted, and the model cannot avoid what it is not told
        avoid = ([l for l, _ in subjects]
                 + [str(a["cand"].get("title", "")) for a in accepted])
        pool = gather(provs, answered, avoid)
        if not pool:
            if all(st["error"] for st in answered.values()):
                break
            continue
        for item in pool:
            if len(accepted) >= count:
                break
            got, why = verify(item["cand"], subjects, angles)
            if got:
                got["provider"] = item["provider"]
                accepted.append(got)
                subjects.append((got["wiki"]["title"], signature(got["wiki"]["title"])))
                angles.append(str(got["cand"].get("angle", "")))
                print("%s: %s held up (%d facts, %d photos) on %s"
                      % (item["provider"], got["slug_words"], len(got["facts"]), len(got["photos"]),
                         got["wiki"]["title"]))
            else:
                rejected.append((str(item["cand"].get("slug", ""))[:30], why, item["provider"]))

    print("panel answered: " + "; ".join(
        "%s %d stor%s%s" % (name, st["stories"], "y" if st["stories"] == 1 else "ies",
                            (" [" + st["error"] + "]") if st["error"] else "")
        for name, st in answered.items()))

    n0 = next_number(have)
    written = []
    for i, a in enumerate(accepted):
        c, slug = a["cand"], "%02d-%s" % (n0 + i, a["slug_words"])
        if slug in have:
            continue
        written.append(slug)
        if dry:
            print("would add %s: %d facts, %d photos, %s (from %s)"
                  % (slug, len(a["facts"]), len(a["photos"]), a["wiki"]["url"], a.get("provider", "?")))
            print("   angle: %s" % str(c.get("angle", ""))[:200])
            continue
        erows.append({"slug": slug, "status": "ready", "pillar": "",
                      "title": str(c.get("title", ""))[:120],
                      "title_main": str(c.get("title_main", ""))[:40],
                      "title_sub": str(c.get("title_sub", ""))[:40],
                      "angle": str(c.get("angle", ""))[:200], "stamp": str(c.get("stamp", ""))[:20],
                      "added_by": "instinct-grow", "added_on": today()})
        for f in a["facts"]:
            s1, s2 = f["sources"][:2]
            frows.append({"slug": slug, "claim": f["claim"], "value": f["value"], "unit": f["unit"],
                          "short": f["short"], "src1_url": s1["url"], "src1_publisher": s1["publisher"],
                          "src1_quote": "", "src2_url": s2["url"], "src2_publisher": s2["publisher"],
                          "src2_quote": ""})
        for ph in a["photos"]:
            prows.append({"slug": slug, "file": ph["file"], "commons_page": ph["commons_page"],
                          "author": ph["author"], "licence": ph["licence"], "subject": ph["subject"]})

    print("accepted %d, rejected %d" % (len(written), len(rejected)))
    for slug, reason, who in rejected:
        print("  rejected %s [%s]: %s" % (slug, who, reason))
    if dry or not written:
        return 0 if len(written) >= count else 4
    write_csv("episodes.csv", efields, erows)
    write_csv("facts.csv", ffields, frows)
    write_csv("photos.csv", pfields, prows)
    if used_inbox:
        left = [l for l in pasted if l not in used_inbox]
        with open(inbox_path, "w", encoding="utf-8") as fh:
            fh.write("".join(l + "\n" for l in left))
    with open(used_path, "a", encoding="utf-8") as fh:
        for a in accepted[:len(written)]:
            fh.write(a["wiki"]["title"] + "\n")
    with open(os.path.join(SEEDS, "grown.jsonl"), "a", encoding="utf-8") as fh:
        for a, slug in zip(accepted, written):
            fh.write(json.dumps({"slug": slug, "added_on": today(), "title": a["cand"].get("title"),
                                 "provider": a.get("provider", ""), "wiki": a["wiki"]["url"],
                                 "facts": [f["claim"] for f in a["facts"]],
                                 "sources": [[s["url"] for s in f["sources"]] for f in a["facts"]],
                                 "photos": [p["commons_page"] for p in a["photos"]]}, ensure_ascii=False) + "\n")
    return 0 if len(written) >= count else 4


if __name__ == "__main__":
    sys.exit(main())
