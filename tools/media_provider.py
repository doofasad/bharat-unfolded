#!/usr/bin/env python3
"""One interface for every image source the pipeline will accept.

Commons is not the only place a licensed photograph of an Indian subject lives. A museum, a national
archive or a government library often holds the right picture, and today none of them can be used
because fetch_photos.py only speaks Commons. This module is the seam: a provider implements four
functions and one licence check, fetch_photos dispatches on the record's "provider" field, and the
licence bar stays exactly where it is - a provider cannot admit a licence the policy refuses.

A provider module lives in tools/providers/<name>.py and exposes:

    NAME            the string a photo record names, e.g. "met"
    ALLOWED         a compiled regex of the licences it may return, or None to use the shared policy
    search(query, min_short_side)  -> [candidate]
    fetch(candidate, dest_path)    -> dest_path, or raises ProviderRefused / ProviderUnavailable
    licence_of(candidate)          -> (licence_string, rights_url, credit_line)

A candidate is a dict with at least:
    provider, id, title, page_url, image_url, author, licence, licence_url, credit,
    width, height, rights_statement

The pipeline will refuse a candidate when:
    - its short side is under MIN_SHORT_SIDE (the vertical frame cannot be filled from it);
    - its licence is not one licence_policy.reason() accepts, whatever the provider claims;
    - its rights statement is not one of the provider's own permissive statements (see the doc);
    - it shows a political figure (banned_media, unchanged).
"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licence_policy

MIN_SHORT_SIDE = 800     # the owner's floor from 28 Dec 2026: a real photograph of the actual
                         # subject at 800 beats a map at 4000. 1080 is still the target, and the
                         # hook frame never takes a sub-1080 asset (draft_episode._sharpest_first).


class ProviderRefused(Exception):
    """The provider says this candidate may not be used, and says why."""


class ProviderUnavailable(Exception):
    """The provider could not be reached. Infrastructure, not a bad photograph."""


def load(name):
    """The provider module for a record's "provider" field. Commons is the default."""
    name = (name or "commons").strip().lower()
    try:
        return importlib.import_module("providers.%s" % name)
    except ImportError as exc:
        raise ProviderRefused("no provider named %s is installed (%s)" % (name, exc))


def accept(candidate):
    """None when the candidate may be used, else the clause that refuses it.

    This is the one place the bar is applied, so a provider cannot lower it by claiming a licence
    string the policy does not accept.
    """
    lic = (candidate.get("licence") or "").strip()
    why = licence_policy.reason(lic)
    if why:
        return "licence refused: %s" % why
    short = min(int(candidate.get("width") or 0), int(candidate.get("height") or 0))
    if short and short < MIN_SHORT_SIDE:
        return "%dx%d is too small for a vertical frame (short side under %d)" % (
            candidate.get("width") or 0, candidate.get("height") or 0, MIN_SHORT_SIDE)
    if not candidate.get("credit"):
        return "no credit line recorded, and every licence we accept asks for one"
    if not candidate.get("page_url"):
        return "no page recording where the image came from"
    return None
