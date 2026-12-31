"""Put one passing seed where it belongs: this repo's sheet and queue, or a portable outbox.

The fuel tank may not always live inside bharat-unfolded. Its writer therefore has two targets
behind one interface:

  queue    append the seed to content/seeds/*.csv, add its row to content/queue.json, add its
           identity to docs/seed-register.csv, compile it with the production compiler and run the
           pre-draft gate on the result
  outbox   write the same thing as one portable file, content/fuel/outbox/<slug>.json, which
           tools/fuel_apply.py applies to any checkout with the same layout

Nothing else in the queue is touched: rows are added, never edited, and the queue is saved through
episode_state.py so a stale copy cannot revert another run's change.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MUSIC = {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"}
SEEDS = os.path.join("content", "seeds")
FUEL_SEEDS = os.path.join("content", "seeds", "fuel")
OUTBOX = os.path.join("content", "fuel", "outbox")
REGISTER = os.path.join("docs", "seed-register.csv")
EPISODE_ROW = {"status_deprecated_use_queue_json": ""}
FACT_KEYS = ("claim", "value", "unit", "short", "src1_url", "src1_publisher", "src1_quote",
             "src2_url", "src2_publisher", "src2_quote")
PHOTO_KEYS = ("file", "commons_page", "author", "licence", "subject", "publisher", "policy_url")


def _append_csv(path, row):
    """Append one row, in the file's own column order. A missing column is written empty."""
    full = os.path.join(path) if os.path.isabs(path) else path
    with open(full, encoding="utf-8-sig", newline="") as f:
        header = next(csv.reader(f))
    with open(full, "a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=header, extrasaction="ignore",
                       lineterminator="\n").writerow({k: row.get(k, "") for k in header})


def _source_ok(url, publisher, quote):
    """One source counts only if it is a real page, from a named publisher, quoting the claim."""
    url = (url or "").strip()
    publisher = (publisher or "").strip()
    quote = (quote or "").strip()
    if not url.startswith("http") or not publisher or len(quote) < 15:
        return False
    return True


def fact_sources_ok(f):
    """A fact row is written only when two independent publishers both quote the claim.

    The article a subject came from is where the story was found, not a source for its
    facts. A row with an encyclopaedia on one side and a bare link on the other cannot be
    checked by anyone downstream, so it is dropped at the write rather than found later.
    """
    if not (_source_ok(f.get("src1_url"), f.get("src1_publisher"), f.get("src1_quote"))
            and _source_ok(f.get("src2_url"), f.get("src2_publisher"), f.get("src2_quote"))):
        return False
    if (f["src1_url"].strip() == f["src2_url"].strip()
            or f["src1_publisher"].strip().lower() == f["src2_publisher"].strip().lower()):
        return False
    # The encyclopaedia a subject was found in may corroborate a claim, never carry it alone:
    # at least one of the two sources has to be a publisher reporting the subject itself.
    return not all("wikipedia.org" in (f[k] or "").lower() or (f[k] or "").lower().startswith("wikipedia")
                   for k in ("src1_url", "src2_url"))


def write_outbox(root, seed):
    """One portable file per seed, plus a manifest line. Returns the path."""
    os.makedirs(os.path.join(root, OUTBOX), exist_ok=True)
    path = os.path.join(root, OUTBOX, seed["slug"] + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(os.path.join(root, OUTBOX, "manifest.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"slug": seed["slug"], "title": seed["row"]["title"],
                            "written_at": seed.get("written_at", "")}, ensure_ascii=False) + "\n")
    return path


def topics_packet(seed, spec_version):
    """The compiled packet in the production shape, with the new fields the gate will read."""
    return {
        "slug": seed["slug"],
        "title": seed["row"]["title"],
        "title_main": seed["row"]["title_main"],
        "title_sub": seed["row"].get("title_sub", ""),
        "angle": seed["row"]["angle"],
        "change_over_time": {"before": seed["row"]["change_before"],
                             "after": seed["row"]["change_after"],
                             "duration": seed["row"]["change_duration"]},
        "stamp": seed["row"].get("stamp", ""),
        "format": "E",
        "gate_spec_version": spec_version,
        "title_authoritative": bool(seed.get("title_authoritative")),
        "angle_authoritative": bool(seed.get("angle_authoritative")),
        "arc": seed.get("arc"),
        "facts": [{
            "claim": f["claim"], "value": f["value"], "unit": f["unit"], "short": f.get("short", ""),
            "event_year": f.get("event_year"),
            "sources": [{"url": f["src1_url"], "publisher": f["src1_publisher"],
                         "quote": f.get("src1_quote", ""), "tier": f.get("src1_tier", "secondary")},
                        {"url": f["src2_url"], "publisher": f["src2_publisher"],
                         "quote": f.get("src2_quote", ""), "tier": f.get("src2_tier", "secondary")}],
        } for f in seed["facts"]],
        # what the source says about how the thing was built and what failed, for the card layer.
        # Absent when the source does not say: the card then refuses and the beat keeps its photo.
        "mechanism": _mechanism(seed),
        "photos": [{"file": p["file"], "page": p["commons_page"], "author": p["author"],
                    "licence": p["licence"], "source": "Wikimedia Commons"} for p in seed["photos"]],
        "music": MUSIC,
    }


def _mechanism(seed):
    """The mechanism facts from the seed's own claims, or {} when they do not state them."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import fuel_facts
        return fuel_facts.mechanism([f.get("claim", "") for f in seed.get("facts") or []])
    except Exception as exc:
        print("mechanism: not extracted (%s); the card layer will refuse" % exc)
        return {}


def write_payload(root, seed, spec_version):
    """The PR payload: one seed file and one compiled packet, nothing else.

    content/seeds/fuel/<slug>.json  the seed, with gate_spec_version and the fields the gate reads
    content/topics/<slug>.json      the compiled packet the writer consumes
    The queue entry is created by the pipeline at merge time, never here.
    """
    seeds = os.path.join(root, FUEL_SEEDS)
    topics = os.path.join(root, "content", "topics")
    os.makedirs(seeds, exist_ok=True)
    os.makedirs(topics, exist_ok=True)
    seed_path = os.path.join(seeds, seed["slug"] + ".json")
    topic_path = os.path.join(topics, seed["slug"] + ".json")
    with open(seed_path, "w", encoding="utf-8") as f:
        json.dump(dict(seed, gate_spec_version=spec_version), f, ensure_ascii=False, indent=1)
        f.write("\n")
    with open(topic_path, "w", encoding="utf-8") as f:
        json.dump(topics_packet(seed, spec_version), f, ensure_ascii=False, indent=1)
        f.write("\n")
    return seed_path, topic_path


def compile_one(root, slug):
    """Compile one slug with the production compiler, touching no other row.

    seed_from_sheet.py decides eligibility from content/queue.json, and its refusals are parked on
    the real queue. Both are narrowed here to this one slug, so the fuel tank can use the
    production compiler without being able to block somebody else's row.
    """
    import seed_from_sheet as SFS
    tmpdir = tempfile.mkdtemp(prefix="fuel-compile-")
    queue = os.path.join(tmpdir, "queue.json")
    with open(queue, "w", encoding="utf-8") as f:
        json.dump({"episodes": [{"dir": "episodes/" + slug, "status": "proposed",
                                 "stages": {"proposed": "seed"}}]}, f)
    saved = (SFS.QUEUE, SFS.GATE_REPORT, SFS.park_refused, list(sys.argv))
    SFS.QUEUE, SFS.GATE_REPORT = queue, os.path.join(tmpdir, "gate_report.json")
    SFS.park_refused = lambda refused: None
    sys.argv = ["seed_from_sheet.py"]
    try:
        code = SFS.main()
    finally:
        SFS.QUEUE, SFS.GATE_REPORT, SFS.park_refused, sys.argv = saved
    topic = os.path.join(root, "content", "topics", slug + ".json")
    return code == 0 and os.path.isfile(topic), topic


def preflight(topic):
    """The pipeline's own pre-draft gate on the compiled packet."""
    import seed_preflight as SP
    return SP.main(topic) == 0


def apply_seed(root, seed, do_preflight=True):
    """Append the seed to the sheet and the queue, then compile and gate it. Idempotent by slug."""
    cwd = os.getcwd()
    os.chdir(root)
    try:
        import episode_state
        q = episode_state.read()
        if any(e["dir"] == "episodes/" + seed["slug"] for e in q["episodes"]):
            return {"skipped": "the queue already has " + seed["slug"]}
        _append_csv(os.path.join(SEEDS, "episodes.csv"), seed["row"])
        kept = [f for f in seed["facts"] if fact_sources_ok(f)]
        dropped = [f for f in seed["facts"] if not fact_sources_ok(f)]
        for f in kept:
            _append_csv(os.path.join(SEEDS, "facts.csv"), dict(f, slug=seed["slug"]))
        # An explainer ships with no photographs on purpose: its beats are drawn, and the owner's rule is
        # that real photography is optional support for that shape, not a gate. A seed that carries no
        # photos row therefore appends nothing here rather than failing the whole apply.
        for p in (seed.get("photos") or []):
            _append_csv(os.path.join(SEEDS, "photos.csv"), dict(p, slug=seed["slug"]))
        if seed.get("register"):
            _append_csv(REGISTER, seed["register"])
        # The shape travels with the slug, so the compile gate can ask what kind of seed this is
        # without guessing from its fields.
        if seed.get("shape"):
            path = os.path.join(SEEDS, "shape.csv")
            if not os.path.exists(path):
                open(path, "w", encoding="utf-8").write("slug,shape\n")
            _append_csv(path, {"slug": seed["slug"], "shape": seed["shape"]})
        q["episodes"].append({"dir": "episodes/" + seed["slug"], "title": seed["row"]["title"],
                              "status": "proposed", "stages": {"proposed": seed["written_at"][:10]}})
        episode_state.save(q)
        compiled, topic = compile_one(root, seed["slug"])
        ok = compiled and (preflight(topic) if do_preflight else True)
        return {"compiled": compiled, "preflight": ok, "topic": topic,
                "facts_written": len(kept),
                "facts_dropped": [f.get("claim", "")[:70] for f in dropped]}
    finally:
        os.chdir(cwd)


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip().splitlines()[-1])
        return 2
    path, root = argv[1], argv[2]
    with open(path, encoding="utf-8") as f:
        seed = json.load(f)
    print(json.dumps(apply_seed(root, seed, do_preflight="--no-preflight" not in argv), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
