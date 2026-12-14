#!/usr/bin/env bash
# A decided write that ends in a push gets one retry against a remote that moved underneath it.
#
# Three decided writes went missing on 13-14 Dec 2026 because a push lost the race and the caller
# swallowed the failure: a block that reached the queue but not main, a refusal count that reset to
# attempt one, and a dashboard regenerated from a stale copy. Anything that commits a decision and
# then pushes calls this, so the retry and the loud failure live in one place.
set -euo pipefail
if ! git push origin HEAD:main; then
  git fetch -q origin main
  git pull --rebase --autostash origin main
  git push origin HEAD:main
fi
