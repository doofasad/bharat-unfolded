# Seed sync: how the seed-supply engine hands a seed to the pipeline

Agreed 24 December 2026. The engine produces seeds; the pipeline decides what may be built and
posted. The gate stays with the pipeline, because a producer that owns its own gate can loosen it.

## What the engine writes

A pull request against this repository, touching only:

- `content/seeds/fuel/<slug>.json` — the seed as the engine built it, with `gate_spec_version` set to
  the `content/gate_spec.json` version it read, and `arc` stated rather than left to be derived;
- `content/topics/<slug>.json` — the same seed in the form the compiler writes, so the pipeline does
  not have to translate it.

Nothing else. Not `content/queue.json`, not `content/seeds/facts.csv`, not `content/seeds/episodes.csv`,
not anything under `tools/` or `.github/`. A PR that touches a file outside those two paths fails the
check before anything else runs.

The engine reads `content/gate_spec.json` read-only at the start of every run and pins the version it
read into every seed it writes. If the spec it read is not the spec it was built against, it writes
nothing and says so.

## What the pipeline does

A pull request that touches those paths runs `0g-seed-pr`:

1. `tools/gate_spec_selftest.py` — the spec, the document and the gate code still agree.
2. For each changed seed: `tools/seed_preflight.py`, which checks the sources are live and the
   photographs exist under a licence the policy allows.
3. The spec version check: a seed whose `gate_spec_version` is not the current one is reported as
   stale, not as a failure of its content.

The result goes onto the PR as a comment and as a check. A refused seed names the clause that refused
it, so the engine can fix it without asking anyone.

## Who merges, and what happens after

I merge the PR by hand, after the check is green. At merge time the pipeline creates the queue entry
through the same path a hand-written subject takes. The PR never creates a queue entry itself, and
nothing auto-merges.

A refused seed stays on the branch. It does not enter the queue, it does not burn a drafting attempt,
and it does not park the subject. The engine may amend and push again.

## Staleness

A seed built against an older spec is stale. The engine re-checks its own buffer on every run and
marks stale seeds for rebuild rather than shipping them. If a stale seed reaches the pipeline anyway,
it is refused with `built against spec X, the pipeline is on Y`, which counts as no attempt and parks
nothing. A version bump costs rebuilds, never subjects.

## What this contract does not cover

The engine does not fetch photographs into this repository, does not write to the queue, and cannot
reach the posting workflow. A seed that arrives is checked by exactly the gates a hand-written seed is
checked by: the same sources rule, the same licence policy, the same reviewer, the same shape and
duration bands, the same one-post-per-day guard.
