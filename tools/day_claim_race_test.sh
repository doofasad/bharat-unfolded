#!/usr/bin/env bash
# Prove the day claim admits exactly one run when two start at the same moment.
#
# This is the lock that stands between five post fires and two videos on the channel. It is a git
# push, not a read, so the proof is a real race between two real clones against one remote: two
# processes claim at the same instant and exactly one may win. The upload ledger is the second belt
# (9-upload-ledger-proof), but the claim is the first one and it is what the extra fires lean on.
#
# Usage: bash tools/day_claim_race_test.sh
set -uo pipefail

SRC="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
FAILS=0
pass() { echo "ok   $1"; }
fail() { echo "FAIL $1"; FAILS=$((FAILS + 1)); }

git init -q --bare --initial-branch=main "$T/remote.git"
git clone -q "$T/remote.git" "$T/seed"
(
  cd "$T/seed"
  git config user.email seed@example.com; git config user.name seed
  mkdir -p content tools
  cp "$SRC/tools/day_claim.py" tools/
  echo '{"episodes": []}' > content/queue.json
  git add -A; git commit -qm seed; git push -q origin HEAD:main
)
for who in a b; do
  git clone -q "$T/remote.git" "$T/$who"
  ( cd "$T/$who" && git config user.email "$who@example.com" && git config user.name "$who"
    cp "$SRC/tools/day_claim.py" tools/ )
done

claim() { ( cd "$T/$1" && python3 tools/day_claim.py claim --by "$1" >"$T/$1.out" 2>&1; echo $? >"$T/$1.rc" ); }

# 1. Two runs, one instant, one claim.
claim a & claim b & wait
RA="$(cat "$T/a.rc")"; RB="$(cat "$T/b.rc")"
WON=0
[ "$RA" = "0" ] && WON=$((WON + 1))
[ "$RB" = "0" ] && WON=$((WON + 1))
if [ "$WON" = "1" ]; then pass "two simultaneous claims, exactly one won (a=$RA b=$RB)"; else
  fail "two simultaneous claims, $WON won (a=$RA b=$RB)"; fi
WINNER=a; [ "$RB" = "0" ] && WINNER=b
REMOTE_BY="$(cd "$T/remote.git" && git show main:content/day-claim.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["by"])')"
if [ "$REMOTE_BY" = "$WINNER" ]; then pass "the remote claim names the winner ($REMOTE_BY)"; else
  fail "the remote claim names $REMOTE_BY but $WINNER won"; fi

# 2. A third run while the claim is held is refused, and says who holds it.
( cd "$T/$WINNER" && python3 tools/day_claim.py claim --by c >"$T/c.out" 2>&1; echo $? >"$T/c.rc" )
if [ "$(cat "$T/c.rc")" = "3" ]; then pass "a third claim while the day is held is refused"; else
  fail "a third claim returned $(cat "$T/c.rc"), wanted 3"; fi
grep -q "another run holds today's claim" "$T/c.out" && pass "the refusal names the holder" || fail "the refusal does not name the holder"

# 3. A failed run gives the day back, and the next claim wins at once instead of waiting 90 minutes.
( cd "$T/$WINNER" && python3 tools/day_claim.py abandon --by "$WINNER" >/dev/null 2>&1 )
# A fresh clone, because the run that lost the race is left on a diverged branch by design: in CI that
# job has already ended, and what must be proved is that a NEW run can claim the day it was given back.
git clone -q "$T/remote.git" "$T/d"
( cd "$T/d" && git config user.email d@example.com && git config user.name d
  cp "$SRC/tools/day_claim.py" tools/
  python3 tools/day_claim.py claim --by d >"$T/d.out" 2>&1; echo $? >"$T/d.rc" )
if [ "$(cat "$T/d.rc")" = "0" ]; then pass "after a failure the day can be claimed again immediately"; else
  fail "after abandon a new claim returned $(cat "$T/d.rc"), wanted 0"; fi

# 4. Once the queue records today as posted, no claim is possible at all.
(
  cd "$T/d"
  python3 - <<'PY'
import json, datetime
p = "content/queue.json"
q = json.load(open(p))
today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")
q["episodes"].append({"dir": "episodes/99-proof", "status": "posted", "posted_at": today})
json.dump(q, open(p, "w"), indent=1)
PY
  git add -A; git commit -qm posted; git push -q origin HEAD:main
  python3 tools/day_claim.py claim --by e >"$T/e.out" 2>&1; echo $? >"$T/e.rc"
)
if [ "$(cat "$T/e.rc")" = "3" ]; then pass "a day already posted cannot be claimed"; else
  fail "a posted day returned $(cat "$T/e.rc"), wanted 3"; fi

echo
if [ "$FAILS" -gt 0 ]; then echo "$FAILS failure(s)"; exit 1; fi
echo "day claim race test passes"
