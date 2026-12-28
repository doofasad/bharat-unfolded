#!/usr/bin/env python3
"""Harvest candidate subjects from Wikipedia categories, with no subject limit.

The owner freed the niche on 26 Dec 2026 ("Bharat Unfolded can become anything as long as we are
getting views"), so the shelf is no longer limited to the India infrastructure register. What that
changes is where subjects come from. What it does not change is the bar: a subject still has to
document a change over time, still needs sourced facts, and still needs permissive Commons
photography. This tool only collects candidates and counts their evidence. It compiles nothing, gates
nothing and spends no model call.

For each article it records the two numbers the seed gate cares about before anyone spends a call:
how many references the article carries, and how many files it already uses. Those are a filter, not a
promise: a category of 155 articles is not 155 stories.

Usage:
  python3 tools/pool_harvest.py --categories History_of_medicine,Engineering_failures --depth 1
  python3 tools/pool_harvest.py --categories-file content/seeds/pool_categories.json --depth 2
Writes content/seeds/pool.json. Exit 0 always; a category that returns nothing is recorded as empty.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "content", "seeds", "pool.json")
API = "https://en.wikipedia.org/w/api.php"
UA = "bharat-unfolded-pool/1 (seed harvest; https://github.com/doofasad/bharat-unfolded)"
REF = re.compile(r"<ref[ >/]")
FILE = re.compile(r"\[\[(?:File|Image):", re.I)


def api(params, tries=3):
    params = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as exc:            # a single dropped call must not lose the harvest
            last = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError("wikipedia api failed: %s" % last)


def members(cat, kind, limit=500):
    out, cont = [], {}
    while True:
        data = api(dict({"action": "query", "list": "categorymembers", "cmtitle": "Category:" + cat,
                         "cmlimit": limit, "cmtype": kind}, **cont))
        out.extend(m.get("title", "") for m in (data.get("query") or {}).get("categorymembers") or [])
        cont = data.get("continue") or {}
        if not cont or len(out) >= 2000:
            return out


def walk(categories, depth=1, cap=1500):
    """Category names to article titles, subcategories included, depth limited."""
    seen_cats, articles, empty = set(), {}, []
    queue = [(c, 0) for c in categories]
    while queue:
        cat, d = queue.pop(0)
        if cat in seen_cats or len(articles) >= cap:
            continue
        seen_cats.add(cat)
        try:
            pages = members(cat, "page")
            subs = members(cat, "subcat") if d < depth else []
        except RuntimeError as exc:
            print("  %s: %s" % (cat, exc))
            empty.append(cat)
            continue
        if not pages:
            empty.append(cat)
        for p in pages:
            articles.setdefault(p, cat)
        for s in subs:
            queue.append((s.split(":", 1)[-1], d + 1))
        print("  %s: %d articles, %d subcategories" % (cat, len(pages), len(subs)))
    return articles, empty


def evidence(titles, batch=50):
    """Reference count and file count per article, from one batched content fetch."""
    out = {}
    titles = list(titles)
    for i in range(0, len(titles), batch):
        chunk = titles[i:i + batch]
        try:
            data = api({"action": "query", "prop": "revisions", "rvprop": "content",
                        "rvslots": "main", "titles": "|".join(chunk), "redirects": 1})
        except RuntimeError as exc:
            print("  content batch %d failed: %s" % (i // batch + 1, exc))
            continue
        for page in (data.get("query") or {}).get("pages") or []:
            try:
                text = page["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError):
                continue
            out[page.get("title", "")] = {"refs": len(REF.findall(text)),
                                          "files": len(FILE.findall(text)),
                                          "chars": len(text)}
        print("  content %d/%d" % (min(i + batch, len(titles)), len(titles)))
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--categories", default="")
    ap.add_argument("--categories-file", default="")
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--cap", type=int, default=1500)
    ap.add_argument("--min-refs", type=int, default=6)
    args = ap.parse_args(argv)

    cats = [c.strip() for c in args.categories.split(",") if c.strip()]
    if args.categories_file:
        with open(args.categories_file, encoding="utf-8") as fh:
            data = json.load(fh)
        cats += [c if isinstance(c, str) else c.get("category", "") for c in (data.get("categories") or [])]
        cats = [c for c in cats if c]
    if not cats:
        print("no categories given")
        return 2

    print("walking %d category/ies, depth %d" % (len(cats), args.depth))
    articles, empty = walk(cats, args.depth, args.cap)
    print("articles found: %d, empty categories: %d" % (len(articles), len(empty)))
    ev = evidence(articles.keys())

    rows = []
    for title, cat in articles.items():
        e = ev.get(title) or {}
        rows.append({"title": title, "category": cat, "refs": e.get("refs", 0),
                     "files": e.get("files", 0), "chars": e.get("chars", 0)})
    rows.sort(key=lambda r: (-r["refs"], r["title"]))
    ready = [r for r in rows if r["refs"] >= args.min_refs and r["files"] >= 6]

    out = {"built_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "categories": cats, "depth": args.depth,
           "empty_categories": empty, "count": len(rows), "min_refs": args.min_refs,
           "candidates": len(ready), "articles": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("wrote %s: %d articles, %d with %d+ references and 6+ files"
          % (os.path.relpath(OUT, ROOT), len(rows), len(ready), args.min_refs))
    for r in ready[:15]:
        print("  %-60s refs %3d files %3d" % (r["title"][:60], r["refs"], r["files"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
