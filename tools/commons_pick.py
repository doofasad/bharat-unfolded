"""Prefer CC0, public domain and CC BY when looking for an image on Commons.

The seed sheet names one file per photo slot. That file is kept when its licence is
auto-approvable. When it is not (today: every BY-SA pick), this searches Commons for the same
subject and accepts only candidates whose licence is auto-approvable AND whose title covers every
significant word of the sheet's subject. A candidate that cannot be tied to the subject is never
substituted: a wrong photo is worse than a manual decision.

The sheet's own pick is always returned last, so the caller falls back to a verified BY-SA image
rather than to nothing, and the gate then puts that image to a human by name.
"""
import re
import time

import commons_media as CM
import media_policy as MP

STOP = {"the", "and", "for", "from", "with", "view", "aerial", "photo", "image", "file", "jpg",
        "jpeg", "png", "tif", "tiff", "cropped", "new", "old", "copy", "edit", "px"}


def subject_of(page_url, fallback=""):
    """The subject a sheet pick stands for: its file name with the file-type noise removed."""
    title = CM.file_title_from_page(page_url) or (fallback or "")
    name = title.split(":", 1)[-1]
    name = name.rsplit(".", 1)[0].replace("_", " ")
    name = re.sub(r"\(.*?\)", " ", name)
    return " ".join(name.split())


def coverage(subject, title):
    """Fraction of the subject's significant words that appear in a candidate's title."""
    want = [t for t in CM.name_tokens(subject) if t not in STOP and not t.isdigit()]
    have = set(CM.name_tokens((title or "").split(":", 1)[-1]))
    if not want:
        return 0.0
    return sum(1 for t in want if t in have) / float(len(want))


def candidates(subject, limit=10, sleep=0.4):
    """Verified Commons candidates for a subject, each with its policy decision."""
    out = []
    try:
        titles = CM.search_candidates(subject, limit=limit * 2)
    except CM.CommonsError as e:
        print("search failed for %r: %s" % (subject, e))
        return out
    for title in titles:
        page = CM.canonical_page(title)
        ev = CM.fetch_asset(page)
        time.sleep(sleep)
        if ev["error"]:
            continue
        verdict = MP.decide(ev["licence"])
        out.append({"page": page, "title": title, "evidence": ev,
                    "decision": verdict["decision"], "reason": verdict["reason"],
                    "coverage": coverage(subject, title)})
    return out


def best_free(subject, limit=10, sleep=0.4, min_coverage=1.0):
    """The best auto-approvable candidate that clearly shows the same subject, or None."""
    pool = [c for c in candidates(subject, limit=limit, sleep=sleep)
            if c["decision"] == MP.APPROVED
            and c["coverage"] >= min_coverage
            and (c["evidence"].get("mime") in ("image/jpeg", "image/png"))]
    pool.sort(key=lambda c: (-c["coverage"], len(c["title"] or "")))
    return pool[0] if pool else None
