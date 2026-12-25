#!/usr/bin/env python3
"""Proves the character band and the seconds band cannot disagree.

On 25 Dec 2026 episode 13 passed this pipeline's own character gate at 492 characters and then died at
the voice step: the narration ran 29.9 s against a 30 s floor. The whole build - voice, render,
overlays - had already been paid for, and the day's post was lost to a tenth of a second. The cause was
arithmetic, not a short story: 480 characters was exactly 30 seconds at the measured 16 characters a
second, so the floor of one gate was the edge of the other.

What this proves, in order:
  1. the band in channel_locale is derived from the seconds band, with margin at both ends;
  2. a script of the shortest length the character gate accepts still clears the seconds floor at the
     fastest measured speaking rate - the case that failed;
  3. a script of the longest length it accepts still clears the ceiling at the slowest measured rate;
  4. an eight-line script at that shortest length passes tools/validate.py end to end, and one
     character shorter is refused - so the band is what is actually enforced, not what is described;
  5. the old 480 to 880 band fails 2 and 3, so this test would have caught the failure before it
     happened.

Stdlib only, no network, no model calls. Run: python3 tools/shape_selftest.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def seconds_for(chars, cps):
    return chars / float(cps)


# ---- 1. the band is derived, not written down --------------------------------------------------
import channel_locale as CL                                            # noqa: E402

lo, hi = CL.SHAPE["chars"]
slo, shi = CL.SHAPE["seconds"]
cps_slow, cps_fast = CL.CPS

check((slo, shi) == (30, 55), "the seconds band is the owner's 30 to 55, unchanged")
check((lo, hi) == CL.chars_band(), "the character band is computed from the seconds band")
check(lo > slo * 16.0, "the character floor sits above 30 s at 16 chars/s, not on it")

# ---- 2 and 3. a passing script clears the voice gate at either speaking rate ---------------------
fastest = seconds_for(lo, cps_fast)
slowest = seconds_for(hi, cps_slow)
check(fastest >= slo * 1.05,
      "the shortest accepted script runs %.1f s at %.1f chars/s, above the %.0f s floor with margin"
      % (fastest, cps_fast, slo))
check(slowest <= shi * 0.95,
      "the longest accepted script runs %.1f s at %.1f chars/s, under the %.0f s ceiling with margin"
      % (slowest, cps_slow, shi))

# ---- 4. validate.py enforces it, on an eight-line script ----------------------------------------
FILLER = {1: "a", 2: "so", 3: "and", 4: "then", 5: "where", 6: "before", 7: "without",
          8: "wherever", 9: "alongside", 10: "underneath", 11: "nevertheless"}
HOOK = "A bridge grows out of a living tree root"     # nine words, the owner's hook shape


def pad(line, want):
    """Grow a line to exactly `want` characters with a real word, never a filler of spaces."""
    diff = want - len(line)
    if diff <= 0:
        return line
    word = FILLER.get(diff - 1)
    if not word:
        return line
    return line + " " + word


def script_of(total, lines=8):
    """An eight-line script of exactly `total` characters, hook first and last, every line 40 to 120."""
    body_lines = lines - 2
    each = (total - 2 * len(HOOK)) // body_lines
    out = [HOOK]
    for i in range(body_lines):
        body = "The river ran past the village and the work went on for years and years"[:each]
        out.append(pad(body, each))
    out.append(HOOK)
    # hand the remainder to one middle line, a word at a time
    have = sum(len(x) for x in out)
    for i in range(1, body_lines + 1):
        if have >= total:
            break
        grown = pad(out[i], len(out[i]) + (total - have))
        have += len(grown) - len(out[i])
        out[i] = grown
    return out


def validate(script, tmp):
    d = os.path.join(tmp, "episodes", "99-shape-selftest")
    os.makedirs(d, exist_ok=True)
    json.dump(script, open(os.path.join(d, "script.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    meta = {
        "title": "Shape selftest: a bridge that grows | Bharat Unfolded #Shorts",
        "facts": [{"claim": "A fact with two publishers.", "sources": [
            {"url": "https://example.invalid/a", "publisher": "A"},
            {"url": "https://example.invalid/b", "publisher": "B"}]}],
        "photos": [{"file": "p.jpg", "page": "https://example.invalid/p.jpg",
                    "author": "A", "licence": "CC BY 4.0", "source": "Wikimedia"}],
        "music": {"author": "The channel's own score"},
    }
    json.dump(meta, open(os.path.join(d, "meta.json"), "w", encoding="utf-8"), indent=1)
    env = dict(os.environ, BU_LANG="en")
    return subprocess.run([sys.executable, os.path.join(HERE, "validate.py"), d],
                          capture_output=True, text=True, env=env)


with tempfile.TemporaryDirectory() as tmp:
    at_floor = script_of(lo)
    check(sum(len(x) for x in at_floor) == lo,
          "an eight-line script of exactly %d characters was built" % lo)
    check(len(at_floor) == 8 and all(40 <= len(x) <= 120 for x in at_floor),
          "every line is inside the 40 to 120 character band")
    r = validate(at_floor, tmp)
    check(r.returncode == 0, "validate.py accepts the eight-line script at the character floor")

    under = script_of(lo - 1)
    r = validate(under, tmp)
    check(r.returncode != 0, "validate.py refuses the same script one character shorter")

# ---- 5. the old band would have failed 2 and 3 --------------------------------------------------
old_lo, old_hi = 480, 880
check(seconds_for(old_lo, cps_fast) < slo,
      "the old floor of 480 ran %.1f s at %.1f chars/s, under the %.0f s floor: the 25 Dec failure"
      % (seconds_for(old_lo, cps_fast), cps_fast, slo))
check(seconds_for(old_hi, cps_slow) > shi,
      "the old ceiling of 880 ran %.1f s at %.1f chars/s, over the %.0f s ceiling"
      % (seconds_for(old_hi, cps_slow), cps_slow, shi))

print()
if FAILS:
    print("FAILED: %d check(s)" % len(FAILS))
    for f in FAILS:
        print("  - " + f)
    sys.exit(1)
print("all checks pass: the character band %d to %d keeps every accepted script inside %d to %d seconds"
      % (lo, hi, slo, shi))
