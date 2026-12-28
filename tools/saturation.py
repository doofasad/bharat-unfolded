"""Is this subject already saturated in Shorts? Count the last fourteen days before drafting it.

The owner's rule, 28 Dec 2026: run a YouTube search on the subject with the Shorts filter, record how
many Shorts went up in the last fourteen days and the top view count among them. Four or more Shorts
in fourteen days with a top count under 50K means the subject only goes ahead if the script carries a
twist the others do not state. Otherwise it is skipped and the reason is written down.

Why this is not the YouTube Data API: that endpoint needs a read-only OAuth scope the owner would have
to re-consent to, and it costs 100 quota units a search. The public search page is served by scripts
and returns nothing to a plain fetch (measured: CRAWL_EMPTY_CONTENT on both sp= encodings). The web
client's own search endpoint needs no account and no key of the owner's, and it returns the Shorts
shelf with each item's view count and age in one accessible string. That is what this reads.

A saturated subject is not a dead subject: potato chips did 12M five months ago. What is not pulling
is the plain retelling, which is why the rule asks for a twist and not for a different subject.

MEASURED LIMIT, 28 Dec 2026. This route works, but its counts are not the counts the Shorts-filtered
page shows. On the six subjects the owner checked in a browser it returned, against his figures:
post-it note 15 in 14 days / top 21,000 (his: 5 in 4 weeks, best 849); velcro 17 / 137,000 (his: 6,
best 8.1K); microwave 15 / 105,000 (his: 5, best 1.3K); popsicle 3 / 762,000 (his: 5, best 1.2K);
potato chips 7 / 42,000 (his: 4 in a day, best 631); penicillin 0 (his: 1, best 76). The shelf the web
client returns is not the filtered search results page, so the verdict can differ. Until the route
reproduces the page, this is a signal to look at, not the gate the owner described.

  python3 tools/saturation.py velcro
  python3 tools/saturation.py --selftest
  python3 tools/saturation.py "post-it note" --queue episodes/68-thalidomide
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENDPOINT = "https://www.youtube.com/youtubei/v1/search?key=" + \
           "AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"      # YouTube's own public web client key
WINDOW_DAYS = 14
SATURATED_COUNT = 4
SATURATED_TOP_VIEWS = 50000

# "How Velcro Works 🤨, 46 million views, 2 years ago - play Short"
ITEM = re.compile(r"^(?P<title>.*?),\s*(?P<views>[\d,.]+(?:\s*(?:K|M|B|thousand|million|billion))?"
                  r"\s*views?|No views),\s*(?P<age>[^-]+?)\s*-\s*play Short", re.I)


def _number(text):
    t = (text or "").lower().replace(",", "")
    m = re.search(r"([\d.]+)\s*(k|m|b|thousand|million|billion)?", t)
    if not m:
        return 0
    n = float(m.group(1))
    unit = (m.group(2) or "")[:1]
    mult = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(unit, 1)
    if "thousand" in t:
        mult = 1_000
    elif "million" in t:
        mult = 1_000_000
    elif "billion" in t:
        mult = 1_000_000_000
    return int(n * mult)


def age_days(text):
    """'3 days ago' -> 3, '2 weeks ago' -> 14, '1 month ago' -> 30, '5 hours ago' -> 0."""
    t = (text or "").lower()
    m = re.search(r"(\d+)\s*(second|minute|hour|day|week|month|year)", t)
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    mult = {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}[unit]
    return n * mult


def parse_items(payload):
    """Every Short the search shelf carries, as {title, views, days}."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            if "shortsLockupViewModel" in o:
                text = o["shortsLockupViewModel"].get("accessibilityText") or ""
                m = ITEM.match(text)
                if m:
                    out.append({"title": m.group("title").strip(),
                                "views": _number(m.group("views")),
                                "days": age_days(m.group("age")),
                                "raw": text})
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(payload)
    return out


def search(query, timeout=40):
    body = {"context": {"client": {"clientName": "WEB", "clientVersion": "2.20240701.00.00",
                                   "hl": "en", "gl": "US"}},
            "query": query,
            # The Shorts filter, as the search page sends it: the protobuf field YouTube's own page
            # puts in `sp` for the Shorts tab. Measured: with it the reply carries a Shorts shelf
            # (25 items) beside the video results; without it the shelf is a related shelf, not a
            # filtered search, and the counts come out higher than the page shows.
            "params": "EgIYAQ%3D%3D"}
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0 (bharat-unfolded saturation check)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def verdict(items):
    """The owner's rule, applied to what the search returned."""
    recent = [i for i in items if i["days"] is not None and i["days"] <= WINDOW_DAYS]
    top = max([i["views"] for i in recent], default=0)
    saturated = len(recent) >= SATURATED_COUNT and top < SATURATED_TOP_VIEWS
    return {"shorts_14d": len(recent), "top_views_14d": top, "shorts_seen": len(items),
            "saturated": saturated,
            "verdict": "needs a twist the others do not state" if saturated else "clear"}


def check(query):
    got = parse_items(search(query))
    out = verdict(got)
    out["query"] = query
    out["top"] = sorted((i for i in got if i["days"] is not None and i["days"] <= WINDOW_DAYS),
                        key=lambda x: -x["views"])[:5]
    return out


def write_queue(ep_dir, result):
    """Record the check on the episode's queue row, so the reason is in the repository."""
    qpath = os.path.join(ROOT, "content", "queue.json")
    q = json.load(open(qpath, encoding="utf-8"))
    slug = os.path.basename(str(ep_dir).rstrip("/"))
    for e in q.get("episodes", []):
        if os.path.basename(e.get("dir", "")) == slug:
            e["saturation"] = {"checked": result.get("query"), "shorts_14d": result["shorts_14d"],
                               "top_views_14d": result["top_views_14d"],
                               "verdict": result["verdict"],
                               "route": "YouTube web-client Shorts shelf, not the Shorts-filtered "
                                        "results page the owner measured",
                               "use": "signal only. These are not the filtered-page figures and "
                                      "must not be used to block a seed; the gate waits for the "
                                      "Data API route."}
            json.dump(q, open(qpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            open(qpath, "a").write("\n")
            return True
    return False


def selftest():
    fails = []

    def check_(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    check_("views parse with a unit", _number("46 million") == 46_000_000, str(_number("46 million")))
    check_("views parse with a K", _number("8.1K") == 8_100, str(_number("8.1K")))
    check_("no views is zero", _number("No views") == 0)
    check_("days parse", age_days("12 days ago") == 12)
    check_("weeks become days", age_days("3 weeks ago") == 21)
    check_("years are out of the window", age_days("2 years ago") == 730)
    payload = {"a": [{"shortsLockupViewModel": {"accessibilityText":
                "How Velcro Works, 8.1K views, 3 days ago - play Short"}},
                {"shortsLockupViewModel": {"accessibilityText":
                "Old one, 2M views, 2 years ago - play Short"}}]}
    items = parse_items(payload)
    check_("the shelf is read", len(items) == 2 and items[0]["views"] == 8100, str(items))
    four_low = [{"views": 1200, "days": 3}, {"views": 800, "days": 6}, {"views": 400, "days": 9},
                {"views": 90, "days": 12}, {"views": 9_000_000, "days": 200}]
    v = verdict(four_low)
    check_("four low Shorts in the window is saturated", v["saturated"] is True, str(v))
    three_low = four_low[:3]
    check_("three is not saturated", verdict(three_low)["saturated"] is False)
    one_big = [{"views": 90_000, "days": 2}, {"views": 800, "days": 6}, {"views": 400, "days": 9},
               {"views": 90, "days": 12}]
    check_("a big one in the window clears it", verdict(one_big)["saturated"] is False)
    print("SATURATION SELFTEST: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(2)
    query = args[0]
    result = check(query)
    print("%-24s %2d Short(s) in 14 days, top %s views -> %s"
          % (query, result["shorts_14d"], "{:,}".format(result["top_views_14d"]), result["verdict"]))
    print("  signal only: this is the web client's Shorts shelf, not the Shorts-filtered page. "
          "It does not block a seed.")
    for item in result["top"]:
        print("    %-52s %8s views  %2s days" % (item["title"][:52], "{:,}".format(item["views"]),
                                                 item["days"]))
    if "--queue" in sys.argv:
        ep = sys.argv[sys.argv.index("--queue") + 1]
        print("queue row updated:", write_queue(ep, result))
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=1))
