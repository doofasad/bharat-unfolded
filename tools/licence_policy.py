"""One licence policy, asked by every gate that sees a photograph.

Three gates used to decide this separately and disagreed. The seed gate tested
`licence.lower().startswith(("cc0", "cc by", ...))`, so "CC BY-SA 4.0" passed as "CC BY". The
fetch and quality gates refused share-alike. An episode could therefore be reviewed, voiced and
rendered on stock the build gate would refuse, and the refusal arrived after the spend: 12 Tehri
Dam, 13 December 2026, two CC BY-SA photographs refused at Gate 4 after voice and render.

Allowed: CC0, CC BY (never CC BY-SA), Public domain, GODL.
Refused: share-alike, non-commercial, no-derivatives, unrecognised or missing.

The regex here is the same one fetch_photos.py and quality_gate.py already enforce, so a licence
this file passes is a licence the build gate passes. Change the policy here and every caller
moves with it.

Usage:
  python3 tools/licence_policy.py episodes/12-tehri-dam    # exit 3 when any photograph is refused
"""
import json
import os
import re
import sys

ALLOW = re.compile(r"^(CC0|CC BY(?!-SA)|Public domain|GODL)", re.I)
SHARE_ALIKE = re.compile(r"-SA\b|share.?alike", re.I)
NON_FREE = re.compile(r"-NC\b|-ND\b|non.?commercial|no.?deriv", re.I)


def reason(licence):
    """None when the licence is allowed, else one clause saying why it is not."""
    text = (licence or "").strip()
    if not text:
        return "no licence recorded"
    if SHARE_ALIKE.search(text):
        return "%s is share-alike" % text
    if NON_FREE.search(text):
        return "%s forbids commercial use or changes" % text
    if ALLOW.match(text):
        return None
    return "%s is not on the allowed licence list" % text


def records(directory):
    path = os.path.join(directory, "photos_licences.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def problems(directory):
    """[(file, reason)] for every photograph the build gate will refuse."""
    out = []
    for rec in records(directory):
        why = reason(rec.get("licence"))
        if why:
            out.append((rec.get("file") or "?", why))
    return out


def block_reason(directory):
    """One clause for a queue block, or None when every photograph passes.

    Kept to one clause and one period: dashboard_status.py refuses to publish a blocked row whose
    reason runs past 160 characters or holds more than one period.
    """
    bad = problems(directory)
    if not bad:
        return None
    total = len(records(directory))
    return "%d of %d photographs fail the licence policy: %s" % (len(bad), total, bad[0][1])


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1].strip())
        return 2
    bad = problems(argv[1])
    for name, why in bad:
        print("REFUSED: photograph %s: %s" % (name, why))
    if bad:
        print("LICENCE POLICY: REFUSED (%d of %d)" % (len(bad), len(records(argv[1]))))
        return 3
    print("LICENCE POLICY: OK (%d photographs)" % len(records(argv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
