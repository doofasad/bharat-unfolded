#!/usr/bin/env python3
"""Attempt memory for draft refusals: three tries at the writer, then the subject is parked.

A content refusal is not a verdict on the subject the first time. The writer is stochastic: the same
seed drafted twice gives two different scripts, and the reviewer rejects one and passes the other.
Blocking on the first refusal throws subjects away over the writer's variance. But a seed refused
three times is not the writer's fault any more, and every further attempt costs a Gemini call, a
review and a photo pass, so at three it is parked exactly as it used to be blocked.

Keyed by slug and by the seed's own bytes. content/topics/<slug>.json is recompiled from the sheet at
every pick, so a corrected seed has a new sha and starts again at attempt one. Correcting the sheet
is the only way a parked subject comes back.

Three kinds of refusal, and only two of them are counted:

  retryable       the writer's output was refused: a format or length rule, or the reviewer's claim
                  check. Three of these park the subject.
  seed            the seed itself cannot build: fewer than two publishers, no licensed photo set, no
                  documented change over time, or a sheet row the compiler refuses outright. One of
                  these parks it at once, because the next attempt would read the same sheet and
                  refuse the same way.
  infrastructure  not a refusal at all: a Gemini quota, a 429 from Wikimedia, a reviewer that is
                  down. Never recorded here. Counting those would park good subjects over outages.

State: content/refusals.json
  {"<slug>": {"seed_sha": "...", "attempts": 2, "parked": false, "first": "...",
              "history": [{"at": "...", "gate": "review", "reason": "..."}]}}

Usage:
  python3 tools/refusals.py record --slug 46-dholavira-reservoirs --gate review --reason "..."
  python3 tools/refusals.py status            every subject with an attempt on it
  python3 tools/refusals.py parked            the parked slugs, one per line
  python3 tools/refusals.py clear --slug X    forget the attempts (a human decision to retry)
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MAX_ATTEMPTS = 3   # three tries, which is what this file's own docstring and the workflow's "attempt N of 3"
                   # have always said. It was 2 in the code, so the selftest that asserts three had been
                   # failing on every run. Three is affordable now that the writer shape is one table and the
                   # retries are not being spent on contradictions the code itself caused.
# "title" is a writer failure like any other: the writer is asked for a title and an angle and the
# gate refused what came back. On 28 Dec 2026 a Groq outage made every title ask fail, the workflow
# set the gate to "title", and this file raised ValueError instead of counting the attempt, so the run
# crashed and the real cause - no writer - was buried under a traceback.
RETRYABLE = ("validate", "review", "writer", "title")
SEED_GATES = ("sources", "photos", "subject_facts", "seed", "precheck")


def now():
    return datetime.now(IST).replace(microsecond=0).isoformat()


def slug_of(directory):
    return os.path.basename(str(directory).rstrip("/"))


def seed_sha(slug, root=None):
    """The seed's own bytes, so a corrected sheet is a new seed."""
    path = os.path.join(root or ROOT, "content", "topics", slug + ".json")
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def _state_path(root=None):
    return os.path.join(root or ROOT, "content", "refusals.json")


def _load(root=None):
    try:
        with open(_state_path(root), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(state, root=None):
    path = _state_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, sort_keys=True)


def record(slug, gate, reason, root=None):
    """Count one refusal. Returns {attempts, parked, max, slug, seed_sha}."""
    slug = slug_of(slug)
    if gate not in RETRYABLE and gate not in SEED_GATES:
        # An unknown gate name used to raise, and the raise landed inside a `set -e` workflow step:
        # the run went red, the refusal was never counted, and the reason was buried under a
        # traceback. That happened twice on 2 Jan 2027, first with 'precheck' and then with
        # 'gemini_quota'. A ledger that refuses to record what the pipeline tells it is worse than
        # one that records an unfamiliar name, so an unknown gate is counted as retryable and named
        # in the log for whoever adds the next gate.
        print("refusals: %r is not a gate this file knows; counting it as retryable" % gate,
              file=sys.stderr)
        gate = str(gate or "unknown")
    sha = seed_sha(slug, root)
    state = _load(root)
    row = state.get(slug) or {}
    if row.get("seed_sha") != sha:
        # A different seed: the sheet was corrected, so the subject starts clean.
        row = {"seed_sha": sha, "attempts": 0, "parked": False, "first": now(), "history": []}
    row["attempts"] = int(row.get("attempts") or 0) + 1
    row["history"] = (row.get("history") or [])[-9:] + [{"at": now(), "gate": gate, "reason": str(reason or "")[:300]}]
    if gate in SEED_GATES:
        row["parked"] = True
    elif row["attempts"] >= MAX_ATTEMPTS:
        row["parked"] = True
    state[slug] = row
    _save(state, root)
    return {"slug": slug, "attempts": row["attempts"], "parked": bool(row["parked"]),
            "max": MAX_ATTEMPTS, "seed_sha": sha, "gate": gate}


def is_parked(slug, root=None):
    """True only while the parked verdict still belongs to the seed on disk."""
    slug = slug_of(slug)
    row = _load(root).get(slug) or {}
    if not row.get("parked"):
        return False
    return row.get("seed_sha") == seed_sha(slug, root)


def attempts(slug, root=None):
    row = _load(root).get(slug_of(slug)) or {}
    if row.get("seed_sha") != seed_sha(slug_of(slug), root):
        return 0
    return int(row.get("attempts") or 0)


def parked(root=None):
    return sorted(s for s in _load(root) if is_parked(s, root))


def clear(slug, root=None):
    state = _load(root)
    gone = state.pop(slug_of(slug), None)
    _save(state, root)
    return bool(gone)


def main(argv):
    cmd = argv[0] if argv else "status"

    def opt(name, default=""):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return default

    if cmd == "record":
        slug = opt("--slug")
        gate = opt("--gate")
        if not slug or not gate:
            raise SystemExit("record needs --slug and --gate")
        out = record(slug, gate, opt("--reason"))
        if out["parked"]:
            print("parked: %s after %d attempt%s at %s" % (
                out["slug"], out["attempts"], "" if out["attempts"] == 1 else "s", gate))
        else:
            print("attempt %d of %d: %s will be drafted again with a fresh script" % (
                out["attempts"], out["max"], out["slug"]))
        return 0
    if cmd == "status":
        state = _load()
        if not state:
            print("no refusals recorded")
            return 0
        for slug in sorted(state):
            row = state[slug]
            stale = row.get("seed_sha") != seed_sha(slug)
            print("%-38s attempts=%d parked=%s%s" % (
                slug, int(row.get("attempts") or 0), bool(row.get("parked")),
                " (seed changed since, starts clean)" if stale else ""))
            last = (row.get("history") or [{}])[-1]
            if last.get("reason"):
                print("    last: %s / %s" % (last.get("gate"), last.get("reason")[:120]))
        return 0
    if cmd == "parked":
        for slug in parked():
            print(slug)
        return 0
    if cmd == "clear":
        slug = opt("--slug")
        print("cleared %s" % slug if clear(slug) else "nothing recorded for %s" % slug)
        return 0
    raise SystemExit("unknown command %r" % cmd)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
