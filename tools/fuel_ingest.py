"""Create the queue row for a seed the fuel engine wrote, at merge time.

The contract: the engine writes a seed and a compiled packet and never touches the queue; the
pipeline creates the row. Without this step a seed the engine writes sits in content/topics with no
row, so nothing ever drafts it - the fuel line ends in a directory nobody reads.

Rules, in order:
  1. A topic packet that already has a row is left alone. Running this twice adds nothing.
  2. A packet with no seed behind it is refused: content/seeds/fuel/<slug>.json must exist.
  3. A packet whose gate_spec_version is not the current one is refused. A stale packet would be
     drafted against rules it was never checked by.
  4. Everything refused is recorded with its reason in content/fuel/ingest.json, and printed.

Rows are written through tools/episode_state.py, so the queue is saved the same way every other tool
saves it and a stale copy cannot revert another run's change.

  python3 tools/fuel_ingest.py            # create the rows that are missing
  python3 tools/fuel_ingest.py --dry-run  # say what it would do, write nothing
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_state as ES
import gate_spec

TOPICS = os.path.join("content", "topics")
SEEDS = os.path.join("content", "seeds", "fuel")
# Two seed directories exist. content/seeds/fuel is the one the engine, the applier and this step
# were written around. content/fuel/seeds is where the tank's writer put its seeds first, and 25 of
# them are still there: a seed in that directory with no packet in content/topics is invisible to
# the draft, which is how 94 to 98 sat unbuilt for a day. Both are read here, and any seed with no
# packet is named in every run, so the next hand-written seed cannot disappear quietly.
LEGACY_SEEDS = os.path.join("content", "fuel", "seeds")
SEED_DIRS = (SEEDS, LEGACY_SEEDS)
RECORD = os.path.join("content", "fuel", "ingest.json")


def seed_path(root, slug):
    for d in SEED_DIRS:
        p = os.path.join(root, d, slug + ".json")
        if os.path.isfile(p):
            return p
    return None


def packets(root="."):
    d = os.path.join(root, TOPICS)
    if not os.path.isdir(d):
        return []
    return sorted(os.path.join(d, n) for n in os.listdir(d) if n.endswith(".json"))


def ingest(root=".", dry=False):
    spec = gate_spec.version()
    q = ES.read()
    have = {ES.key(r.get("dir", "")) for r in q.get("episodes", [])}
    added, refused = [], []
    for path in packets(root):
        slug = os.path.basename(path)[:-5]
        directory = "episodes/%s" % slug
        if ES.key(directory) in have:
            continue                                   # 1. idempotent
        try:
            packet = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            refused.append({"slug": slug, "reason": "packet is not readable json (%s)" % type(e).__name__})
            continue
        seed = seed_path(root, slug)
        if not seed:
            refused.append({"slug": slug, "reason": "no seed in %s" % " or ".join(SEED_DIRS)})
            continue                                   # 2. no seed, no row
        # The production compiler does not write the version into the packet; the seed it compiled
        # does. Read the packet first and the seed behind it second, so a packet compiled by
        # seed_from_sheet is judged on the version its seed was written against instead of being
        # refused for a field the compiler never writes.
        version = str(packet.get("gate_spec_version") or "").strip()
        if not version:
            try:
                version = str(json.load(open(seed, encoding="utf-8")).get("gate_spec_version") or "").strip()
            except Exception:
                version = ""
        if version != spec:
            refused.append({"slug": slug, "reason": "gate_spec_version %s is not the current %s"
                                                    % (version or "(none)", spec)})
            continue                                   # 3. stale packet
        title = str(packet.get("title") or "").strip()
        awaiting = False
        if not packet.get("title_authoritative"):
            # A packet whose title is not authoritative carries a working label, not the episode's
            # name. The owner's call, 24 Dec 2026: do not let a working label reach the dashboard as
            # if it were the episode. The row is titled from the subject line instead and flagged
            # until the writer's own title replaces it.
            subject = str(packet.get("title_main") or "").strip()
            if not subject or not subject.isascii():
                subject = slug.replace("-", " ").replace("_", " ").strip()
                subject = subject[:1].upper() + subject[1:] if subject else ""
            if subject:
                title, awaiting = subject, True
        if not title:
            refused.append({"slug": slug, "reason": "packet carries no title and no subject line"})
            continue
        row = {"dir": directory, "title": title, "status": "proposed",
               "stages": {"proposed": ES.now()}}
        if awaiting:
            row["awaiting_title"] = True
        added.append(row)
        have.add(ES.key(directory))
        if not dry:
            q.setdefault("episodes", []).append(row)
    if added and not dry:
        ES.save(q)
    # A seed with no packet is not a refusal, it is a seed nobody can draft. It is named every run
    # so it lands in ingest.json instead of waiting for someone to notice the draft is dry.
    unpacked = []
    for d in SEED_DIRS:
        full = os.path.join(root, d)
        if not os.path.isdir(full):
            continue
        for n in sorted(os.listdir(full)):
            if n.endswith(".json") and not os.path.isfile(os.path.join(root, TOPICS, n)):
                unpacked.append({"slug": n[:-5], "seed": os.path.join(d, n)})
    if not dry:
        os.makedirs(os.path.dirname(RECORD), exist_ok=True)
        prior = []
        if os.path.isfile(RECORD):
            try:
                prior = json.load(open(RECORD, encoding="utf-8")).get("runs", [])[-19:]
            except Exception:
                prior = []
        prior.append({"at": ES.now(), "spec_version": spec,
                      "added": [r["dir"] for r in added], "refused": refused,
                      "unpacked": unpacked})
        json.dump({"runs": prior}, open(RECORD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return added, refused, spec, unpacked


def main(argv):
    dry = "--dry-run" in argv
    added, refused, spec, unpacked = ingest(dry=dry)
    for row in added:
        print("%s %s: %s" % ("WOULD ADD" if dry else "ADDED", row["dir"], row["title"]))
    for r in refused:
        print("REFUSED %s: %s" % (r["slug"], r["reason"]))
    if unpacked:
        print("UNPACKED %d seed(s) have no packet and cannot be drafted: %s"
              % (len(unpacked), ", ".join(u["slug"] for u in unpacked[:8])
                 + (" ..." if len(unpacked) > 8 else "")))
    print("INGEST: %d added, %d refused, %d unpacked, spec %s%s"
          % (len(added), len(refused), len(unpacked), spec, " (dry run)" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
