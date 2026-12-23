#!/usr/bin/env python3
"""Turn one book-register entry into a compiled seed, with nothing hand-written in the sheet.

The register (docs/seed-register-export.csv) is research: a title, a field, a pebble, a chain and up
to four sources. It carries no photographs, no licences and no quotes, so it cannot be drafted from.
A seed is what the writer reads, and until 23 Dec 2026 the only way to get one was a person typing
rows into content/seeds/*.csv.

This is that step. It does the mechanical part (shape, dedupe, the sheet, the compile, the picker's
view) and it refuses the part that would be invention:

  * a fact needs two independent publishers, each with the exact sentence that supports it
  * every number in a claim has to appear in one of those sentences
  * a photograph needs a Commons page, a creator and a licence the build gate accepts
  * fewer than three facts, or a photograph set the supply check refuses, stops the run

It fails loudly and writes nothing rather than a weak row.

Usage:
  python3 tools/seed_from_register.py brief <n>          # the register entry, as a research brief
  python3 tools/seed_from_register.py write --slug S --facts F.json --photos P.json --episode E.json
  python3 tools/seed_from_register.py check --slug S     # re-validate and recompile what is there
  python3 tools/seed_from_register.py next              # the first register entry with no seed yet
  python3 tools/seed_from_register.py harvest --slug S --candidates titles.txt --max 4

Exit: 0 the seed compiled and the picker would take it, 1 refused (the reason is printed), 2 bad usage
"""
import csv
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

REGISTER = os.path.join(ROOT, "docs", "seed-register-export.csv")
SEEDS = os.path.join(ROOT, "content", "seeds")
QUEUE = os.path.join(ROOT, "content", "queue.json")
TOPICS = os.path.join(ROOT, "content", "topics")
SLUG = re.compile(r"^[0-9]{2}-[a-z0-9]+(-[a-z0-9]+)*$")
MIN_FACTS = 3
MIN_QUOTE = 25
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def die(msg, code=1):
    print("REFUSED: " + msg, file=sys.stderr)
    sys.exit(code)


def register():
    with open(REGISTER, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def entry(which):
    rows = register()
    if which.isdigit():
        for r in rows:
            if r["n"] == which:
                return r
        die("the register has no entry %s" % which)
    low = which.lower()
    for r in rows:
        if low in r["title"].lower():
            return r
    die("no register entry matches %r" % which)


def domain(url):
    m = re.match(r"https?://([^/]+)", url or "")
    if not m:
        return ""
    host = m.group(1).lower()
    return host[4:] if host.startswith("www.") else host


def cmd_brief(args):
    r = entry(args[0])
    print(json.dumps({
        "n": r["n"], "title": r["title"], "where": r["where"], "field": r["field"],
        "kind": r["kind"], "lands": r["lands"], "classification": r["classification"],
        "pebble": r["pebble"], "chain": r["chain"], "outcome": r["outcome"],
        "why_it_stayed_quiet": r["why_it_stayed_quiet"],
        "why_the_cause_is_absurd": r["why_the_cause_is_absurd"],
        "media_note": r["media_note"],
        "sources": [{"label": r["source%d_label" % i], "url": r["source%d_url" % i]}
                    for i in (1, 2, 3, 4) if r.get("source%d_url" % i)],
        "needs": "three facts, two independent publishers each with the supporting sentence; "
                 "one photograph set from Commons with page, creator and licence",
    }, indent=1, ensure_ascii=False))


def cmd_next(args):
    have = {os.path.basename(p)[:-5] for p in _topic_files()}
    sheet_slugs = {r["slug"] for r in _csv("episodes.csv")}
    for r in register():
        guess = re.sub(r"[^a-z0-9]+", "-", r["title"].lower()).strip("-")[:40]
        if guess in have or guess in sheet_slugs:
            continue
        print(json.dumps({"n": r["n"], "title": r["title"], "field": r["field"],
                          "suggested_slug": guess}, ensure_ascii=False))
        return
    die("every register entry already has a seed", 0)


def _csv(name):
    path = os.path.join(SEEDS, name)
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _topic_files():
    if not os.path.isdir(TOPICS):
        return []
    return [os.path.join(TOPICS, f) for f in os.listdir(TOPICS) if f.endswith(".json")]


def check_facts(facts):
    bad = []
    if len(facts) < MIN_FACTS:
        bad.append("needs at least %d facts, has %d" % (MIN_FACTS, len(facts)))
    for i, f in enumerate(facts, 1):
        claim = (f.get("claim") or "").strip()
        if not claim:
            bad.append("fact %d has no claim" % i)
            continue
        quotes = []
        for n in (1, 2):
            url = (f.get("src%d_url" % n) or "").strip()
            pub = (f.get("src%d_publisher" % n) or "").strip()
            quote = (f.get("src%d_quote" % n) or "").strip()
            if not url.startswith("http"):
                bad.append("fact %d source %d has no URL" % (i, n))
            if not pub:
                bad.append("fact %d source %d has no publisher" % (i, n))
            if len(quote) < MIN_QUOTE:
                bad.append("fact %d source %d has no supporting sentence (%d chars)"
                           % (i, n, len(quote)))
            quotes.append(quote)
        d1, d2 = domain(f.get("src1_url")), domain(f.get("src2_url"))
        if d1 and d1 == d2:
            bad.append("fact %d cites %s twice; two independent publishers are required" % (i, d1))
        # A number the sources do not carry is the cheapest way to invent one.
        for num in NUMBER.findall(claim):
            plain = num.replace(",", "")
            if not any(plain in q.replace(",", "") for q in quotes):
                bad.append("fact %d: the number %s is in the claim but in neither source sentence"
                           % (i, num))
    return bad


def check_photos(photos):
    bad = []
    if not photos:
        bad.append("no photographs")
        return bad
    import licence_policy
    for p in photos:
        name = p.get("file") or "(unnamed)"
        page = p.get("commons_page") or ""
        if "commons.wikimedia.org/wiki/File:" not in page:
            bad.append("%s: no Commons file page" % name)
        if not p.get("author"):
            bad.append("%s: no creator recorded" % name)
        if not licence_policy.ALLOW.match(p.get("licence") or ""):
            bad.append("%s: licence %r is not one the build gate accepts"
                       % (name, p.get("licence")))
    return bad


def check_episode(ep, slug):
    bad = []
    if not SLUG.match(slug):
        bad.append("slug %r must look like 09-broad-street-pump" % slug)
    for key in ("title", "title_main", "title_sub", "angle", "stamp", "pillar",
                "change_before", "change_after", "change_duration"):
        if not (ep.get(key) or "").strip():
            bad.append("episode row is missing %s" % key)
    return bad


def write_rows(slug, facts, photos, ep):
    """Replace this slug's rows rather than appending a second set, then add the queue row."""
    tables = {
        "facts.csv": ("slug,claim,value,unit,short,src1_url,src1_publisher,src1_quote,"
                      "src2_url,src2_publisher,src2_quote", facts),
        "photos.csv": ("slug,file,commons_page,author,licence,subject,publisher,policy_url", photos),
    }
    for name, (header, rows) in tables.items():
        path = os.path.join(SEEDS, name)
        keep = [r for r in _csv(name) if r.get("slug") != slug]
        fields = header.split(",")
        for r in rows:
            row = {k: (r.get(k) or "") for k in fields}
            row["slug"] = slug
            keep.append(row)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(keep)

    path = os.path.join(SEEDS, "episodes.csv")
    fields = list(_csv("episodes.csv")[0].keys()) if _csv("episodes.csv") else \
        "slug,status_deprecated_use_queue_json,pillar,title,title_main,title_sub,angle,stamp," \
        "added_by,added_on,change_before,change_after,change_duration".split(",")
    keep = [r for r in _csv("episodes.csv") if r.get("slug") != slug]
    row = {k: "" for k in fields}
    row.update({k: (ep.get(k) or "") for k in fields if k in ep})
    row["slug"] = slug
    row.setdefault("added_by", "seed_from_register")
    keep.append(row)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(keep)

    q = json.load(open(QUEUE, encoding="utf-8"))
    target = "episodes/" + slug
    found = next((e for e in q["episodes"] if e.get("dir") == target), None)
    if found is None:
        q["episodes"].append({"dir": target, "title": ep["title"], "status": "proposed",
                              "stages": {"proposed": ep.get("added_on") or ""}})
    else:
        # The compile only reads proposed rows, and a row blocked by an earlier refusal would leave
        # the old topic file in place for the check to test. A rewrite is a fresh proposal.
        found["status"] = "proposed"
        found.pop("reason", None)
        found.pop("blocked_at", None)
        found["title"] = ep["title"]
    with open(QUEUE, "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False, indent=1)
        f.write("\n")



HARVEST = os.path.join(SEEDS, "harvest")


def harvest_path(slug):
    return os.path.join(HARVEST, slug + ".json")


def cmd_harvest(args):
    """Check up to --max Commons candidates for a slug, remember them, and stop. Resumable.

    A story's photographs are gathered a few at a time so a run never bursts Commons into 429s. The
    file it writes is keyed by file title, so tomorrow's run skips what is already known, and the
    refused ones are kept with their reason: a photograph refused for being 480x640 is refused for
    good and should not be asked about again.
    """
    import argparse
    import urllib.parse
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--candidates", required=True, help="a file of Commons titles, one per line")
    ap.add_argument("--max", type=int, default=4)
    ap.add_argument("--pause", type=float, default=6.0)
    a = ap.parse_args(args)
    import time as _time
    from commons_api import api, ALLOW
    import re as _re
    os.makedirs(HARVEST, exist_ok=True)
    state = {"slug": a.slug, "accepted": [], "refused": [], "pending": []}
    if os.path.exists(harvest_path(a.slug)):
        state.update(json.load(open(harvest_path(a.slug), encoding="utf-8")))
    def base(name):
        return name[5:] if name.startswith("File:") else name
    known = {x["file"] for x in state["accepted"]} | {x["file"] for x in state["refused"]}
    titles = [l.strip() for l in open(a.candidates, encoding="utf-8") if l.strip()]
    todo = [t for t in titles if base(t) not in known]
    state["pending"] = todo
    checked = 0
    for title in todo:
        if checked >= a.max:
            break
        checked += 1
        _time.sleep(a.pause)
        try:
            url, em, small = api(title)
        except SystemExit:
            raise
        except Exception as e:                      # a refusal is data, not a crash
            state["refused"].append({"file": title, "why": "lookup failed: %s" % type(e).__name__})
            continue
        if not em or small:
            why = small or "no file behind this page"
            if base(title) not in {x["file"] for x in state["refused"]}:
                state["refused"].append({"file": base(title), "why": why})
            continue
        licence = (em.get("LicenseShortName") or {}).get("value", "")
        author = _re.sub("<[^>]+>", "", (em.get("Artist") or {}).get("value", "")).strip()
        if not ALLOW.match(licence):
            if base(title) not in {x["file"] for x in state["refused"]}:
                state["refused"].append({"file": base(title), "why": "licence %r" % licence})
            continue
        if base(title) in {x["file"] for x in state["accepted"]}:
            continue
        state["accepted"].append({
            "file": title[5:] if title.startswith("File:") else title,
            "commons_page": "https://commons.wikimedia.org/wiki/" + title.replace(" ", "_"),
            "author": author or "unknown",
            "licence": licence,
            "subject": "",
            "publisher": "Wikimedia Commons",
            "policy_url": "https://commons.wikimedia.org/wiki/Commons:Licensing",
        })
    state["pending"] = [t for t in titles if base(t) not in {x["file"] for x in state["accepted"]}
                        and base(t) not in {x["file"] for x in state["refused"]}]
    with open(harvest_path(a.slug), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("%s: %d accepted, %d refused, %d still to check"
          % (a.slug, len(state["accepted"]), len(state["refused"]), len(state["pending"])))
    if state["pending"]:
        print("resume with the same command; nothing is asked twice")


def pipeline_check(slug):
    """Run the checks the draft runs, in a scratch folder, before anything is called proved.

    verify_sources.py is the only opinion that counts on whether a fact is corroborated, and
    fetch_photos.py is the only opinion that counts on whether a photograph can be used. On 23 Dec
    2026 this tool called a seed proved while the draft's own source check blocked it, because the
    tool had its own idea of what corroboration meant: the quote it recorded was not the sentence
    the page carried at check time. Never again: the same two scripts, on the same seed packet.
    """
    import tempfile
    topic = os.path.join(TOPICS, slug + ".json")
    with tempfile.TemporaryDirectory() as tmp:
        ep = os.path.join(tmp, "episodes", slug)
        os.makedirs(ep, exist_ok=True)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "seed_meta.py"), topic, ep],
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0:
            return False, "seed_meta refused: " + (r.stderr or r.stdout).strip()[:400]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify_sources.py"), ep],
                           capture_output=True, text=True, cwd=ROOT)
        out = (r.stdout or "") + (r.stderr or "")
        print("\n".join(line for line in out.splitlines()
                        if line.strip().startswith(("CORROBORATED", "MISMATCH", "SOURCE CHECK",
                                                    "missing", "blocked"))))
        if r.returncode != 0:
            return False, "verify_sources refused: " + (out.strip().splitlines() or ["no output"])[-1]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fetch_photos.py"), ep],
                           capture_output=True, text=True, cwd=ROOT)
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode == 75:
            return False, "fetch_photos could not reach Commons this run; retry, nothing is proved"
        if r.returncode != 0:
            return False, "fetch_photos refused: " + (out.strip().splitlines() or ["no output"])[-1]
    return True, ""


def compile_and_verify(slug, facts_written=()):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "seed_from_sheet.py")],
                       capture_output=True, text=True, cwd=ROOT)
    print(r.stdout.strip() or r.stderr.strip())
    topic = os.path.join(TOPICS, slug + ".json")
    if not os.path.exists(topic):
        die("the compile ran but wrote no content/topics/%s.json; the sheet row is still invalid"
            % slug)
    fresh = json.load(open(topic, encoding="utf-8"))
    if [f.get("claim") for f in fresh.get("facts", [])] != [f.get("claim") for f in facts_written]:
        die("content/topics/%s.json is stale: it does not carry the facts just written, so a check "
            "against it would test the wrong seed" % slug)
    import photo_supply
    ok, problems, flags = photo_supply.assess(photo_supply.sheet(slug))
    if not ok:
        die("photo supply refuses this set: " + "; ".join(problems))
    print("compiled seed: content/topics/%s.json (%d bytes)" % (slug, os.path.getsize(topic)))
    print("photo supply: clears (%d photograph(s))%s"
          % (len(photo_supply.sheet(slug)), (" flags: " + ", ".join(flags)) if flags else ""))
    ok, why = pipeline_check(slug)
    if not ok:
        die("the draft's own check refuses this seed, so it is not proved: " + why)
    print("source check: the draft's verify_sources.py passes every fact")
    print("photographs: the draft's fetch_photos.py accepts every file")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "episode_state.py"),
                        "next-draft"], capture_output=True, text=True, cwd=ROOT)
    picked = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    print("picker next-draft: %s" % (picked or "rc=%d" % r.returncode))


def cmd_write(args):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--photos", required=True)
    ap.add_argument("--episode", required=True)
    a = ap.parse_args(args)
    facts = json.load(open(a.facts, encoding="utf-8"))
    photos = json.load(open(a.photos, encoding="utf-8"))
    if isinstance(photos, dict) and "accepted" in photos:   # a harvest file, picked up as is
        photos = photos["accepted"]
    ep = json.load(open(a.episode, encoding="utf-8"))
    bad = check_episode(ep, a.slug) + check_facts(facts) + check_photos(photos)
    if bad:
        print("REFUSED: %d problem(s), nothing written:" % len(bad), file=sys.stderr)
        for b in bad:
            print("  - " + b, file=sys.stderr)
        sys.exit(1)
    backup = {name: open(os.path.join(SEEDS, name), encoding="utf-8").read()
              for name in ("facts.csv", "photos.csv", "episodes.csv")}
    backup["queue.json"] = open(QUEUE, encoding="utf-8").read()
    write_rows(a.slug, facts, photos, ep)
    print("wrote %d fact(s) and %d photograph(s) for %s" % (len(facts), len(photos), a.slug))
    try:
        compile_and_verify(a.slug, facts)
    except SystemExit:
        # The draft's own check refused it. Put the sheet back: a refused seed leaves no row behind,
        # so nobody finds a weak story sitting in the sheet tomorrow and wonders why it is there.
        for name in ("facts.csv", "photos.csv", "episodes.csv"):
            with open(os.path.join(SEEDS, name), "w", encoding="utf-8") as f:
                f.write(backup[name])
        with open(QUEUE, "w", encoding="utf-8") as f:
            f.write(backup["queue.json"])
        print("rolled back: the sheet and the queue are exactly as they were", file=sys.stderr)
        raise


def cmd_check(args):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    a = ap.parse_args(args)
    facts = [r for r in _csv("facts.csv") if r.get("slug") == a.slug]
    photos = [r for r in _csv("photos.csv") if r.get("slug") == a.slug]
    ep = [r for r in _csv("episodes.csv") if r.get("slug") == a.slug]
    if not ep:
        die("no episode row for %s" % a.slug)
    bad = check_episode(ep[0], a.slug) + check_facts(facts) + check_photos(photos)
    if bad:
        print("REFUSED:", file=sys.stderr)
        for b in bad:
            print("  - " + b, file=sys.stderr)
        sys.exit(1)
    compile_and_verify(a.slug)


def main(argv):
    if not argv:
        die("usage: seed_from_register.py brief <n> | write --slug ... | check --slug ...", 2)
    cmd, rest = argv[0], argv[1:]
    if cmd == "brief":
        cmd_brief(rest)
    elif cmd == "next":
        cmd_next(rest)
    elif cmd == "write":
        cmd_write(rest)
    elif cmd == "check":
        cmd_check(rest)
    elif cmd == "harvest":
        cmd_harvest(rest)
    else:
        die("unknown command %r" % cmd, 2)


if __name__ == "__main__":
    main(sys.argv[1:])
