"""The upload's description: sources, per-photograph attribution, music, hashtags.

The credit line used to name the author and the licence and nothing else: no source page, no
licence deed, no word about what was changed. A CC BY image asks for the deed and for a note of
changes, so every photograph now carries its Commons source page, the deed URL for its licence,
its creator, and the change made to it. The data is in photos_licences.json, which the fetch step
writes; meta.json is the fallback for episodes fetched before that file existed.

Usage: python3 tools/make_description.py episodes/NN
"""
import json
import os
import re
import sys

CHANGE = "cropped, scaled and overlaid with text for a vertical video"

DEED = "https://creativecommons.org/licenses/%s/%s/"
KINDS = {"": "by", "-nc": "by-nc", "-nd": "by-nd", "-sa": "by-sa"}


def deed(licence):
    """The deed URL for a Creative Commons licence, or '' when there is no URL to stand behind."""
    text = (licence or "").strip().lower()
    m = re.match(r"cc by(-nc|-nd|-sa)?\s+(\d\.\d)", text)
    if m:
        return DEED % (KINDS[m.group(1) or ""], m.group(2))
    if text.startswith("cc0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    if text.startswith("public domain"):
        return "https://creativecommons.org/publicdomain/mark/1.0/"
    return ""


# A government policy permits reproduction that is accurate and not misleading. A vertical crop is
# framing, not a change to what the photograph shows, but the line says exactly what was done so the
# claim is checkable.
GOI_CHANGE = "cropped to vertical framing, no other change"


def goi_credit(rec):
    """A government-policy photograph must name the body and point at the policy page: that is the
    acknowledgement its permission depends on. licence_policy owns the wording."""
    import sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import licence_policy as _LP
    return _LP.credit(rec)


def credits(directory, meta):
    """One line per photograph, richest source first."""
    path = os.path.join(directory, "photos_licences.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            records = json.load(f)
        lines = []
        for rec in sorted(records, key=lambda r: (r.get("file") or "")):
            name = rec.get("file") or "?"
            who = rec.get("creator") or "unknown"
            lic = rec.get("licence") or "unlicensed"
            page = rec.get("commons_page") or rec.get("file_url") or rec.get("policy_url") or ""
            if lic.strip().lower().startswith("government of india website policy"):
                # The body's policy asks for the source to be acknowledged prominently: the body is
                # named here and the policy page is the source link.
                line = "%s: %s" % (name, goi_credit(rec))
            else:
                line = "%s: %s (%s)" % (name, who, lic)
            link = deed(lic)
            if link:
                line += ", " + link
            if page:
                line += " - source: " + page
            line += " - " + (GOI_CHANGE if lic.strip().lower().startswith("government of india website policy") else CHANGE)
            lines.append(line)
        if lines:
            return lines
    return ['%s (%s), %s' % (p["author"], p["licence"], p["source"]) for p in meta.get("photos", [])]


def main(argv):
    if len(argv) != 2:
        print("usage: make_description.py episodes/NN", file=sys.stderr)
        return 2
    directory = argv[1]
    with open(os.path.join(directory, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    sources = sorted({(s["publisher"] + ": " + s["url"]) if isinstance(s, dict) else s
                      for f in meta["facts"] for s in f["sources"]})
    # A drawn episode has no photographs, and a "Photo credits:" heading over nothing reads as a
    # missing licence line. On 1 Jan 2027 that heading was the only thing in 89's description between
    # its sources and its music. A card episode says instead that every card is drawn.
    photo_lines = credits(directory, meta)
    out = ["Sources:"] + sources
    if photo_lines:
        out += ["", "Photo credits:"] + photo_lines
    elif meta.get("illustration_credit"):
        out += ["", str(meta["illustration_credit"])]
    out += ['Music: "%s" by %s (%s)' % (meta["music"]["title"], meta["music"]["author"],
                                       meta["music"]["licence"]), "", "#BharatUnfolded #Shorts"]
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
