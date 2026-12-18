"""One licence policy, asked by every gate that sees a photograph.

Three gates used to decide this separately and disagreed. The seed gate tested
`licence.lower().startswith(("cc0", "cc by", ...))`, so "CC BY-SA 4.0" passed as "CC BY". The
fetch and quality gates refused share-alike. An episode could therefore be reviewed, voiced and
rendered on stock the build gate would refuse, and the refusal arrived after the spend: 12 Tehri
Dam, 13 December 2026, two CC BY-SA photographs refused at Gate 4 after voice and render.

Allowed: CC0, CC BY, CC BY-SA, Public domain, GODL, and the Government of India website
policy class - free reproduction with attribution - for a body whose own published policy says so.
Refused: non-commercial, no-derivatives, unrecognised or missing.

Share-alike changed on 18 Dec 2026. The owner, asked whether to use a CC BY-SA photograph or hold the
episode: "Always Use photos and also videos .... If it's good quality pic, then use it nevertheless
with credits... never drop...". So CC BY-SA is allowed and the credit and licence URL are written
into the description like any other; the 12 Dec rule that every share-alike image needed his
approval per image is withdrawn.

The government class is not a licence string that stands on its own. It is admitted only when the
photograph's record names the publishing body and the policy URL, the body is listed in
content/media/goi_policies.json as permissive, and the URL matches the one read there. A body that
requires written permission (DFCCIL) or refuses reproduction (NPCIL, ASI) is refused by name. A
general copyright notice is never permission.

The regex here is the same one fetch_photos.py and quality_gate.py already enforce, so a licence
this file passes is a licence the build gate passes. Change the policy here and every caller
moves with it.

Usage:
  python3 tools/licence_policy.py episodes/12-tehri-dam    # exit 3 when any photograph is refused
  python3 tools/licence_policy.py --bodies                 # the government bodies read so far
"""
import json
import os
import re
import sys

ALLOW = re.compile(r"^(CC0|CC BY|Public domain|GODL)", re.I)
GOI_CLASS = "Government of India website policy"
GOI = re.compile(r"^(government of india website policy|goi-website-policy)", re.I)
POLICIES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "content", "media", "goi_policies.json")
SHARE_ALIKE = re.compile(r"-SA\b|share.?alike", re.I)
NON_FREE = re.compile(r"-NC\b|-ND\b|non.?commercial|no.?deriv", re.I)


def reason(licence):
    """None when the licence is allowed, else one clause saying why it is not."""
    text = (licence or "").strip()
    if not text:
        return "no licence recorded"
    # Share-alike is allowed from 18 Dec 2026; the credit is what the licence asks for and it is
    # written into the description with the licence URL. The note stays so the record says which
    # photographs carry that condition.
    if NON_FREE.search(text):
        return "%s forbids commercial use or changes" % text
    if GOI.match(text):
        # The string alone proves nothing: the body and the policy URL are the permission.
        return "the government policy class needs its publishing body and policy URL recorded"
    if ALLOW.match(text):
        return None
    return "%s is not on the allowed licence list" % text


def bodies():
    """Every government body whose policy has been read, keyed by the name a record must carry."""
    try:
        with open(POLICIES, encoding="utf-8") as f:
            return json.load(f).get("bodies", {})
    except (OSError, ValueError):
        return {}


def record_reason(rec):
    """One clause saying why this photograph is refused, or None.

    Everything a licence claim needs is checked here: the licence itself, and for the government
    class the body, its registry entry and the policy URL the record cites.
    """
    licence = rec.get("licence")
    why = reason(licence)
    if not why:
        return None
    if not GOI.match((licence or "").strip()):
        return why
    body = (rec.get("publisher") or "").strip()
    url = (rec.get("policy_url") or "").strip()
    known = bodies()
    if not body:
        return "the government policy class needs the publishing body named"
    match = None
    for name, row in known.items():
        if body.lower() == name.lower() or body.lower().startswith(name.lower() + " ") or body.lower() == row.get("credit_style", "").lower():
            match = (name, row)
            break
    if not match:
        return "%s has no policy on file, so its photographs are not covered" % body
    name, row = match
    if row.get("kind") != "permissive":
        return "%s does not permit reproduction (%s)" % (name, row.get("kind"))
    if not url:
        return "%s photographs need the policy URL recorded" % name
    if url.rstrip("/") != (row.get("policy_url") or "").rstrip("/"):
        return "%s photographs must cite the policy page that was read for it" % name
    return None


def credit(rec):
    """The attribution this record requires, for a credit line that names who owns the material."""
    if GOI.match((rec.get("licence") or "").strip()):
        return "%s (%s, %s)" % (rec.get("publisher") or "Government of India", GOI_CLASS,
                                rec.get("policy_url") or "")
    return "%s (%s)" % (rec.get("creator") or rec.get("author") or rec.get("file") or "?", rec.get("licence") or "unlicensed")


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
        why = record_reason(rec)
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
    if "--bodies" in argv or "-b" in argv:
        for name, row in sorted(bodies().items()):
            print("%-10s %-20s %s" % (name, row.get("kind"), row.get("policy_url")))
        return 0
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
