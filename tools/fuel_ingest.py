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
RECORD = os.path.join("content", "fuel", "ingest.json")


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
        if not os.path.isfile(os.path.join(root, SEEDS, slug + ".json")):
            refused.append({"slug": slug, "reason": "no seed at %s/%s.json" % (SEEDS, slug)})
            continue                                   # 2. no seed, no row
        version = str(packet.get("gate_spec_version") or "").strip()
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
    if not dry:
        os.makedirs(os.path.dirname(RECORD), exist_ok=True)
        prior = []
        if os.path.isfile(RECORD):
            try:
                prior = json.load(open(RECORD, encoding="utf-8")).get("runs", [])[-19:]
            except Exception:
                prior = []
        prior.append({"at": ES.now(), "spec_version": spec,
                      "added": [r["dir"] for r in added], "refused": refused})
        json.dump({"runs": prior}, open(RECORD, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return added, refused, spec


def main(argv):
    dry = "--dry-run" in argv
    added, refused, spec = ingest(dry=dry)
    for row in added:
        print("%s %s: %s" % ("WOULD ADD" if dry else "ADDED", row["dir"], row["title"]))
    for r in refused:
        print("REFUSED %s: %s" % (r["slug"], r["reason"]))
    print("INGEST: %d added, %d refused, spec %s%s"
          % (len(added), len(refused), spec, " (dry run)" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
