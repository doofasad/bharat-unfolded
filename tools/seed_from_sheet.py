#!/usr/bin/env python3
"""Compile the seed sheet into topic seeds the daily job can draft from.

The sheet is three tables, kept as CSV in content/seeds/ (and mirrored into
content/seeds.xlsx so it opens in Excel or Google Sheets):

  episodes.csv  slug,status_deprecated_use_queue_json,pillar,title,title_main,title_sub,angle,stamp,added_by,added_on
  facts.csv     slug,claim,value,unit,short,src1_url,src1_publisher,src2_url,src2_publisher
  photos.csv    slug,file,commons_page,author,licence

Only proposed episodes in content/queue.json compile; the sheet status is ignored.

Usage:
  python3 tools/seed_from_sheet.py                 compile ready rows
  python3 tools/seed_from_sheet.py --strict        exit 1 if any row is invalid
  python3 tools/seed_from_sheet.py --xlsx          write content/seeds.xlsx from the CSVs
  python3 tools/seed_from_sheet.py --from-xlsx     read content/seeds.xlsx instead of the CSVs
"""
import csv
import json
import os
import re
import sys

import licence_policy
import photo_supply

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = os.path.join(ROOT, "content", "seeds")
TOPICS = os.path.join(ROOT, "content", "topics")
QUEUE = os.path.join(ROOT, "content", "queue.json")
XLSX = os.path.join(ROOT, "content", "seeds.xlsx")
MUSIC = {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"}
SLUG = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
CHANGE = ("change_before", "change_after", "change_duration")
TABLES = {"episodes": "episodes.csv", "facts": "facts.csv", "photos": "photos.csv"}
GATE_REPORT = os.path.join(SEEDS, "gate_report.json")
SHAPES = {}
MIN_PHOTOS = 1   # supply rule off, 15 Dec 2026; the licence is what still gates a photograph
# A fact carries a stake when it names people, an obstacle or a consequence for them.
# Administrative facts (a listing, an inauguration, a rank) and bare measurements do not.
STAKE = re.compile(
    r"\b(villager|villagers|people|family|families|farmer|farmers|worker|workers|builder|builders|"
    r"resident|residents|commuter|commuters|passenger|passengers|student|students|patient|patients|"
    r"soldier|soldiers|traveller|travellers|traveler|travelers|fisher|fishers|fishermen|crew|"
    r"flood|floods|flooded|flooding|monsoon|landslide|landslides|storm|storms|drought|cut off|stranded|blocked|"
    r"closed for|detour|delay|delays|shortage|risk|risks|threat|threatened|lost|killed|injured|"
    r"died|evacuated|rescued|relief|buried|hours instead|days instead|instead of|so that|allowed them|"
    r"could not|no longer|struggle|struggled|cost|costs|budget|budgeted|cheap|cheaper|afford|"
    r"expensive|crore|first attempt|maiden attempt|failed|failure|despite|no other|only country|"
    # The money and fraud words. On 2 January 2027 a six-act fraud seed was refused as carrying fewer
    # than two facts about cost or consequence because none of these was here: a man who sent 30,000
    # USDT to a wallet a stranger named, and could not withdraw it, is the whole stake of that story.
    r"money|rupee|rupees|lakh|lakhs|wallet|wallets|tax|taxes|scam|scams|fraud|frauds|duped|"
    r"cheat|cheated|cheating|paid|pay|pays|payment|payments|transfer|transferred|deposit|deposited|"
    r"bank|account|accounts|invest|invested|investing|investment|bitcoin|crypto|usdt|withdraw|"
    r"withdrew|refund|refunded)\b", re.I)
ADMIN = re.compile(r"\b(unesco|world heritage|inaugurat|rank|ranked|tallest|largest|longest|"
                   r"40th|listed|listing|award)\b", re.I)


def read_csv(name):
    path = os.path.join(SEEDS, TABLES[name])
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def read_xlsx():
    from openpyxl import load_workbook
    wb = load_workbook(XLSX, read_only=True, data_only=True)
    out = {}
    for name in TABLES:
        if name not in wb.sheetnames:
            out[name] = []
            continue
        rows = list(wb[name].iter_rows(values_only=True))
        if not rows:
            out[name] = []
            continue
        head = [str(h or "").strip() for h in rows[0]]
        out[name] = [dict(zip(head, [("" if c is None else str(c)).strip() for c in r])) for r in rows[1:]]
    return out


# One clause, not the whole list. A blocked card says why in one line, and the first clause in the
# compiler's list is rarely the one that matters: a row with no pillar and a share-alike photo set
# is blocked by the licence, not by the pillar.
CLAUSE_ORDER = ("share-alike", "photograph", "licence", "publisher", "stake", "pillar", "change_")


def one_clause(whys):
    uniq = list(dict.fromkeys(str(w).strip() for w in whys if str(w).strip()))
    if not uniq:
        return "the sheet row is incomplete"
    for needle in CLAUSE_ORDER:
        for why in uniq:
            if needle in why.lower():
                return why if len(why) <= 140 else why[:140].rsplit(" ", 1)[0].rstrip(",.;:") + "..."
    return uniq[0][:140]


def park_refused(refused):
    """A proposed subject the sheet cannot compile is blocked with its own clause, once.

    It stays on the queue and on the dashboard with the reason it cannot build, and
    tools/refusals.py parks it so no later pick spends a Gemini call on it. Correcting the sheet
    changes the seed, and the park lifts by itself.
    """
    if not refused:
        return
    import episode_state
    import refusals
    try:
        q = episode_state.read()
    except (OSError, ValueError):
        return
    for slug, whys in sorted(refused.items()):
        row = next((e for e in q['episodes'] if e['dir'] == 'episodes/' + slug), None)
        if not row or row.get('status') != 'proposed':
            continue
        why = one_clause(whys)
        if not refusals.is_parked(slug):
            refusals.record(slug, 'seed', why)
        episode_state.block('episodes/' + slug, 'Seed cannot compile: ' + why, 'proposed')
        print("blocked %s: %s" % (slug, why))


def write_xlsx():
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for name in TABLES:
        rows = read_csv(name)
        ws = wb.create_sheet(name)
        head = list(rows[0].keys()) if rows else []
        if head:
            ws.append(head)
            for row in rows:
                ws.append([row.get(h, "") for h in head])
            for i, col in enumerate(head, start=1):
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(12, min(45, len(col) + 8))
            ws.freeze_panes = "A2"
    wb.save(XLSX)
    print("wrote", XLSX)


def packet_changed(directory):
    """True when the compiled packet's facts differ from the copy in the episode folder."""
    slug = os.path.basename(directory)
    packet = os.path.join(TOPICS, slug + ".json")
    meta = os.path.join(directory, "meta.json")
    if not (os.path.exists(packet) and os.path.exists(meta)):
        return True
    try:
        with open(packet, encoding="utf-8") as fh:
            p = json.load(fh).get("facts") or []
        with open(meta, encoding="utf-8") as fh:
            m = json.load(fh).get("facts") or []
    except ValueError:
        return True
    return p != m


def eligible_slugs():
    """Every row the compiler may compile.

    A blocked row is included when the compiler itself is what blocked it: a row refused for
    "Seed cannot compile" is a row whose sheet entry was wrong, and correcting the sheet is exactly
    how it comes back. Before this, those rows could never return - the compiler skipped anything
    that was not proposed, so fixing the sheet changed nothing and the row sat blocked forever.
    """
    with open(QUEUE, encoding="utf-8") as f:
        rows = json.load(f)["episodes"]
    out = set()
    for e in rows:
        if e.get("stages", {}).get("reviewed"):
            continue
        if e["status"] == "proposed":
            out.add(os.path.basename(e["dir"]))
        elif e["status"] == "blocked" and (
                str(e.get("reason", "")).startswith("Seed cannot compile")
                or e.get("blocked_stage") in ("proposed", "sources", "reviewed")):
            # Blocked at the seed or source stage: the sheet or the packet is what was wrong, so
            # correcting it is the only way back and the compiler has to look again. A row blocked
            # on its sources comes back when its packet changes; if nothing changed the check runs
            # again, finds the same fault, and blocks it again, which costs one local compile.
            if e.get("blocked_stage") in ("sources", "reviewed") and not packet_changed(e["dir"]):
                continue
            out.add(os.path.basename(e["dir"]))
    return out


SHAPE_CSV = os.path.join(SEEDS, "shape.csv")


def shapes():
    """slug -> shape, for the seeds that declare one. Empty for the sheet as it was before this."""
    out = {}
    if os.path.exists(SHAPE_CSV):
        with open(SHAPE_CSV, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("slug") or "").strip():
                    out[r["slug"].strip()] = (r.get("shape") or "").strip()
    return out


def check_episode(row, facts, photos, shape=""):
    bad = []
    slug = row["slug"]
    if not SLUG.match(slug):
        bad.append("%s: slug must look like 03-atal-tunnel" % slug)
    for key in ("title", "title_main", "pillar", "angle"):
        if not row.get(key):
            bad.append("%s: missing %s" % (slug, key))
    explainer = str(shape or "").strip() == "steps-only"
    if not explainer:
        for key in CHANGE:
            if not row.get(key):
                bad.append("%s: missing required %s" % (slug, key))
    # Owner's rule, 27 Dec 2026: the after states what happened, consequence first clause, as a
    # sentence. A label here makes the title builder improvise, and the improvised title is the fault.
    if row.get("change_after"):
        import arc_language
        why = arc_language.after_problem(row["change_after"])
        if why:
            bad.append("%s: change_after is %s" % (slug, why))
    if len(facts) < 3:
        bad.append("%s: needs at least 3 facts, has %d" % (slug, len(facts)))
    # The photograph set is judged in one place, photo_supply.py, so the compile gate and the
    # propose gate cannot disagree about whether a story can ever be built.
    _ok, _problems, _flags = photo_supply.assess(photos, need=0 if explainer else None)
    for _why in _problems:
        bad.append("%s: %s" % (slug, _why))
    # The reviewer refuses spec sheets, and it is right to. A seed that arrives as a list of numbers
    # makes the writer write a list of numbers. So the shape is enforced here, upstream of the
    # writer: at least two facts about people, labour, cost or consequence, and at most one bare
    # measurement. A number earns its place only if something happened to someone because of it.
    def people_fact(f):
        claim = f.get("claim", "")
        return bool(STAKE.search(claim)) and not ADMIN.search(claim)
    with_people = [f for f in facts if people_fact(f)]
    bare = [f for f in facts if not people_fact(f)]
    if explainer:
        # A mechanism's facts are the steps of the thing working, not what happened to somebody: the
        # stake test belongs to a history and would refuse every explainer for the wrong reason. The
        # sourcing bar is untouched, and it is checked below on every fact either way.
        with_people, bare = list(facts), []
    if facts and len(with_people) < 2:
        bad.append("%s: needs at least two facts about people, labour, cost or consequence, has %d"
                   % (slug, len(with_people)))
    if len(bare) > 1:
        bad.append("%s: at most one fact may be a bare measurement or an administrative fact, has %d"
                   % (slug, len(bare)))
    for f in facts:
        if not f.get("claim"):
            bad.append("%s: a fact row has no claim" % slug)
        urls = [f.get("src1_url", ""), f.get("src2_url", "")]
        pubs = [f.get("src1_publisher", ""), f.get("src2_publisher", "")]
        if any(not u.startswith("https://") for u in urls):
            bad.append("%s: every fact needs two https source URLs: %s" % (slug, f.get("claim", "")[:60]))
        if len(set(urls)) < 2:
            bad.append("%s: the two sources must be different URLs: %s" % (slug, f.get("claim", "")[:60]))
        if any(not p for p in pubs) or len({p.lower() for p in pubs}) < 2:
            bad.append("%s: the two sources must be different publishers: %s" % (slug, f.get("claim", "")[:60]))
        if any("example.com" in u for u in urls):
            bad.append("%s: placeholder source URL left in: %s" % (slug, f.get("claim", "")[:60]))
    files = set()
    for p in photos:
        if not p.get("file") or not re.search(r"\.(jpe?g|png)$", p["file"], re.I):
            bad.append("%s: photo needs a .jpg or .png file name" % slug)
        if p.get("file") in files:
            bad.append("%s: duplicate photo file %s" % (slug, p.get("file")))
        files.add(p.get("file"))
        if not p.get("commons_page", "").startswith("https://commons.wikimedia.org/wiki/File:"):
            bad.append("%s: photo %s needs its Wikimedia Commons page" % (slug, p.get("file")))
        if not p.get("author"):
            bad.append("%s: photo %s needs an author" % (slug, p.get("file")))
        # The licence itself is judged in photo_supply.assess above, with the rest of the set.
    return bad


def main():
    if "--xlsx" in sys.argv:
        write_xlsx()
        return 0
    SHAPES.update(shapes())
    strict = "--strict" in sys.argv
    if os.path.exists(XLSX) and "--from-xlsx" in sys.argv:
        tables = read_xlsx()
        print("reading content/seeds.xlsx")
    else:
        tables = {name: read_csv(name) for name in TABLES}

    by_slug = {}
    for row in tables["episodes"]:
        if row.get("slug"):
            by_slug.setdefault(row["slug"], {"row": row, "facts": [], "photos": []})
    for row in tables["facts"]:
        if row.get("slug") in by_slug:
            by_slug[row["slug"]]["facts"].append(row)
    for row in tables["photos"]:
        if row.get("slug") in by_slug:
            by_slug[row["slug"]]["photos"].append(row)

    eligible = eligible_slugs()
    problems = []
    compiled = 0
    ideas = 0
    for slug, item in sorted(by_slug.items()):
        row = item["row"]
        if slug not in eligible:
            continue
        existing = os.path.join(TOPICS, slug + ".json")
        if not item["facts"] and not item["photos"]:
            ideas += 1
            if os.path.isfile(existing):
                os.remove(existing)
            continue
        bad = check_episode(row, item["facts"], item["photos"], shape=SHAPES.get(row.get("slug"), ""))
        if bad:
            problems.extend(bad)
            if os.path.isfile(existing):
                os.remove(existing)
            continue
        seed = {
            "slug": slug,
            "title": row["title"],
            "title_main": row["title_main"],
            "title_sub": row.get("title_sub", ""),
            "angle": row["angle"],
            "change_over_time": {k.removeprefix("change_"): row[k] for k in CHANGE},
            "stamp": row.get("stamp", ""),
            "format": "E",
            "facts": [
                {
                    "claim": f["claim"],
                    "value": f.get("value", ""),
                    "unit": f.get("unit", ""),
                    "short": f.get("short", ""),
                    "sources": [
                        {"url": f["src1_url"], "publisher": f["src1_publisher"], "quote": f.get("src1_quote", "")},
                        {"url": f["src2_url"], "publisher": f["src2_publisher"], "quote": f.get("src2_quote", "")},
                    ],
                }
                for f in item["facts"]
            ],
            "photos": [
                {"file": p["file"], "page": p["commons_page"], "author": p["author"],
                 "licence": p["licence"], "source": "Wikimedia Commons"}
                for p in item["photos"]
            ],
            "music": MUSIC,
        }
        # The shape and the ordered steps travel with the packet, because the writer and the arc check
        # read the packet and not the sheet. Without them a mechanism seed arrived at the writer as a
        # plain set of facts, the arc check had nothing to recognise, and the writer refused it for
        # having no change over time - which is what the owner's 31 Dec mechanism rule says it does not
        # need. 2 Jan 2027: 96 was refused three times for exactly this.
        shape = (SHAPES.get(slug) or "").strip()
        if shape:
            seed["shape"] = shape
        try:
            with open(os.path.join("content", "seeds", "fuel", slug + ".json"), encoding="utf-8") as fh:
                record = json.load(fh)
            if record.get("steps"):
                seed["steps"] = record["steps"]
            if record.get("arc"):
                seed["arc"] = record["arc"]
            # The case statement travels with the packet for the same reason the steps do: the
            # precheck reads the packet, and on 2 Jan 2027 it refused 96 for having no case block
            # one run after the seed gained one, because only the fuel compiler carried it.
            if record.get("case"):
                seed["case"] = record["case"]
        except (OSError, ValueError):
            pass
        os.makedirs(TOPICS, exist_ok=True)
        with open(os.path.join(TOPICS, slug + ".json"), "w", encoding="utf-8") as fh:
            json.dump(seed, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        compiled += 1
        print("compiled content/topics/%s.json" % slug)
        # A row the compiler had blocked comes back the moment its sheet entry compiles, and its park
        # lifts with it, so the picker can take it without anyone remembering to undo the refusal.
        try:
            import episode_state
            import refusals
            # The episode folder keeps its own copy of the facts, and a copy is a second opinion
            # waiting to disagree. It is refreshed from the packet that just compiled.
            mpath = os.path.join("episodes", slug, "meta.json")
            if os.path.exists(mpath):
                try:
                    with open(mpath, encoding="utf-8") as fh:
                        m = json.load(fh)
                    m["facts"] = seed["facts"]
                    with open(mpath, "w", encoding="utf-8") as fh:
                        json.dump(m, fh, ensure_ascii=False, indent=1)
                        fh.write("\n")
                except ValueError:
                    pass
            row = episode_state.find(episode_state.read(), 'episodes/' + slug)
            if row and row.get('status') == 'blocked':
                # Only a block this compiler wrote is lifted here. On 2 Jan 2027 this call lifted
                # every block on a seed that compiled, including an owner hold and a dead source, and
                # the row came back into the intake without anyone deciding it should. A block for
                # another reason is somebody's decision and stays until somebody lifts it.
                if str(row.get('reason') or '').startswith('Seed cannot compile'):
                    episode_state.unblock('episodes/' + slug,
                                          'it compiles again: the sheet entry behind the block is fixed')
                else:
                    print('left %s blocked: it compiles, but its block is not about compiling (%s)'
                          % (slug, str(row.get('reason') or '')[:60]))
                    continue
            episode_state.stage('episodes/' + slug, 'proposed')
            refusals.clear(slug)
            print("re-proposed %s: it compiles now" % slug)
        except Exception as exc:
            print("compiled %s but could not re-propose it: %s" % (slug, type(exc).__name__))

    print("compiled %d ready seed(s), %d idea row(s), %d problem(s)" % (compiled, ideas, len(problems)))
    for p in problems:
        print("PROBLEM:", p)
    # One-clause reasons per refused subject, so a subject that cannot be built stays
    # visible with the reason it was refused instead of quietly going missing.
    refused = {}
    for p in problems:
        slug, _, why = p.partition(": ")
        refused.setdefault(slug, []).append(why)
    try:
        os.makedirs(SEEDS, exist_ok=True)
        with open(GATE_REPORT, "w", encoding="utf-8") as fh:
            json.dump(refused, fh, ensure_ascii=False, indent=1, sort_keys=True)
            fh.write("\n")
        if refused:
            print("refused %d subject(s); reasons in content/seeds/gate_report.json" % len(refused))
    except OSError as e:
        print("could not write the gate report (%s); the problems above are the record" % type(e).__name__)
    park_refused(refused)
    if problems and strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
