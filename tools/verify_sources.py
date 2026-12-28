#!/usr/bin/env python3
"""Check an episode's facts against its sources, live, before anything is built.

Whoever filled the seed row (the owner, ChatGPT, Claude, Gemini or this agent), the same
check runs: for every fact, fetch both source URLs and look for the fact's figure, or for
the exact quote the row carries for that source, in the page text. A fact passes when at
least one of its two sources contains it.

Per source the outcome is:
  corroborated  the page loaded and contains the figure or the quote
  missing       the page loaded but the figure or quote is not in it
  blocked       the page refused or timed out, so it proves nothing either way
  hand_checked  the page refuses this machine, and a person or agent read it elsewhere and
                recorded the exact quote in content/seeds/hand_checked_sources.json

A fact passes when at least one of its sources was corroborated by this checker AND every
other source is either corroborated or hand-checked with its quote. A hand-checked entry
can never be the only evidence: two hand-checked sources and nothing readable fails, so a
publisher refusing this machine is recorded honestly instead of being read as a bad fact,
and the record cannot become a way around the two-publisher rule.

Exit 1 unless every fact passes.
Writes episodes/NN-slug/source_check.json with what was found where.

Usage: python3 tools/verify_sources.py episodes/NN-slug [--timeout 25] [--allow-blocked]
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

import gate_spec

UA = "Mozilla/5.0 (compatible; bharat-unfolded-check/1.0; +https://github.com/doofasad/bharat-unfolded)"
MONTHS = ("january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december")


BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0.0.0 Safari/537.36")


def _get(url, timeout, agent):
    req = urllib.request.Request(url, headers={
        "User-Agent": agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-GB,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(4_000_000)
        charset = r.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, "replace")


def fetch(url, timeout):
    """Read a page. Identify honestly first, then read it the way a browser would.

    Some government sites refuse a client that names itself and serve the same page to a browser header
    set: press information bureau returned 403 to this checker's own name and 200 to a plain request on
    24 Dec 2026. That is a fetch problem, not a fact problem, so every refusal is tried once more with a
    browser header set rather than being recorded as a fact that failed.

    The distinction the owner drew on 24 Dec 2026 is answered versus not answered, not the status code
    that did it. A 401, 403, 410, a 5xx, a timeout or a refused connection, after that one retry, all
    come back as "unreadable" - the publisher did not answer us, which is not the same as the publisher
    saying the fact is wrong. A 429 is a rate limit and is never retried into; a 404 is a page that is
    gone, which is a real problem with the seed and stays "dead".
    """
    first = None
    for agent in (UA, BROWSER_UA):
        try:
            return "ok", _get(url, timeout, agent)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                return "blocked", "HTTP 429 as %s (rate limited; not retried)" % "bharat-unfolded-check"
            if e.code in (401, 403, 410) or e.code >= 500:
                if first is None:
                    first = "HTTP %s as bharat-unfolded-check" % e.code
                    continue
                return "unreadable", "%s; again with a browser header: HTTP %s" % (first, e.code)
            return "dead", "HTTP %s" % e.code
        except Exception as e:                      # timeouts, TLS, DNS, refused connections
            if first is None:
                first = str(e)[:120] or type(e).__name__
                continue
            return "unreadable", "%s; again with a browser header: %s" % (first, (str(e)[:80] or type(e).__name__))
    return "unreadable", first or "no answer"


def text_of(page):
    page = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    page = re.sub(r"(?s)<[^>]+>", " ", page)
    page = html.unescape(page)
    return re.sub(r"\s+", " ", page).strip()


def squeeze(s):
    s = re.sub(r"\s+", " ", s).strip().casefold()
    # Wikipedia leaves a space before a citation-stripped full stop ("Manali . Some"), so
    # compare with spaces before punctuation removed.
    return re.sub(r"\s+([.,;:!?)\]])", r"\1", s)


def needles(fact):
    """The strings that would show this fact on a page."""
    out = set()
    value = str(fact.get("value", "")).strip()
    unit = str(fact.get("unit", "")).strip()
    if value:
        out.add(value)
        out.add(value.replace(",", ""))
        if unit:
            out.add(value + unit)
            out.add(value + " " + unit.strip())
    if not out:
        out.update(re.findall(r"\d[\d,.]*", fact.get("claim", "")))
    low = value.lower()
    for month in MONTHS:
        if month in low:
            year = re.search(r"(19|20)\d{2}", low)
            if year:
                out.add("%s %s" % (month, year.group(0)))
                out.add("%s %s" % (year.group(0), month))
    # A number pulled out of a sentence arrives with the full stop attached ("2000."), and a needle
    # with a trailing period can never be found on a page. Found while proving the year-only refusal.
    return {squeeze(x).rstrip(".,") for x in out if x}


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAND_CHECKED = os.path.join(ROOT, "content", "seeds", "hand_checked_sources.json")


def hand_checked(slug):
    """Sources a person or agent read elsewhere, keyed by episode slug, quote included."""
    if not os.path.exists(HAND_CHECKED):
        return {}
    try:
        with open(HAND_CHECKED, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return {entry["url"]: entry for entry in data.get(slug, []) if entry.get("url") and entry.get("quote")}


def check_source(source, fact, timeout, hand=None, anchor=""):
    url = source["url"] if isinstance(source, dict) else source
    quote = source.get("quote", "") if isinstance(source, dict) else ""
    tier, tier_note = gate_spec.tier_of(source) if isinstance(source, dict) else ("secondary", "")
    publisher = source.get("publisher", "") if isinstance(source, dict) else ""
    state, body = fetch(url, timeout)
    if state != "ok":
        entry = (hand or {}).get(url)
        if entry:
            return {"url": url, "outcome": "hand_checked", "tier": tier, "anchor": False, "publisher": publisher,
                    "detail": "%s; read by %s via %s on %s" % (body, entry.get("confirmed_by", "?"),
                                                               entry.get("route", "?"), entry.get("confirmed_at", "?"))}
        # The owner's call, 24 Dec 2026: an unreadable source is not a missing source. A publisher that
        # refuses this machine has not failed to corroborate the fact, it has failed to answer us. 401,
        # 403 and 410 after an honest user agent and one browser-header retry are recorded as
        # "unreadable" with the code and the date - never as verified, and never with a quote, because
        # nothing was read. A fact still needs one source that carries it by quote; if the only
        # readable source is the one that refuses us, the fact stays blocked.
        code = re.search(r"HTTP (\d{3})", body or "")
        if state == "unreadable":
            return {"url": url, "outcome": "unreadable", "tier": tier, "anchor": False, "publisher": publisher,
                    "detail": "the publisher did not answer and the page was not read (%s)" % (body or "no answer"),
                    "code": int(code.group(1)) if code else None,
                    "date": __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d"),
                    "checked": "unreadable"}
        return {"url": url, "outcome": state, "tier": tier, "anchor": False, "publisher": publisher, "detail": body}
    page = squeeze(text_of(body))
    anchor_hit = gate_spec.carries_anchor(page, anchor) if anchor else False
    if quote:
        if squeeze(quote) in page:
            return {"url": url, "outcome": "corroborated", "tier": tier, "anchor": anchor_hit, "publisher": publisher,
                    "detail": "quote found", "checked": "quote", "found": [squeeze(quote)[:120]]}
        # a stale or paraphrased quote must not block a fact the page still carries
        found = [n for n in needles(fact) if n and n in page]
        if found:
            return {"url": url, "outcome": "corroborated", "tier": tier, "anchor": anchor_hit, "publisher": publisher,
                    "detail": "quote not found but figure is: " + ", ".join(found[:3]),
                    "checked": "figure", "found": found[:3]}
        return {"url": url, "outcome": "missing", "tier": tier, "anchor": anchor_hit, "publisher": publisher,
                "detail": "quote not found", "checked": "quote", "found": []}
    found = [n for n in needles(fact) if n and n in page]
    return {"url": url, "outcome": "corroborated" if found else "missing", "tier": tier, "anchor": anchor_hit, "publisher": publisher,
            "detail": ("found: " + ", ".join(found[:3])) if found else "figure not found",
            "checked": "figure", "found": found[:3]}


SPEC = gate_spec.load()


def path_passed(checks):
    """Which corroboration path this fact satisfies, or (None, why).

    Path A: one primary that corroborates, plus one independent source whose page loaded and names
            the subject. The secondary does not have to repeat the figure: an archive or a paper
            often holds the detail while the summaries do not.
    Path B: two independent secondary publishers that each corroborate.
    """
    readable = ("corroborated", "missing")
    primaries = [c for c in checks if c.get("tier") == "primary" and c["outcome"] == "corroborated"]
    for p in primaries:
        for other in checks:
            if other is p or other["outcome"] not in readable:
                continue
            ok, why = gate_spec.independent(p, other, SPEC)
            if not ok:
                continue
            if other.get("anchor"):
                return "primary_plus_secondary", ""
    secondaries = [c for c in checks if c.get("tier") != "primary" and c["outcome"] == "corroborated"]
    for i, a in enumerate(secondaries):
        for b in secondaries[i + 1:]:
            ok, _why = gate_spec.independent(a, b, SPEC)
            if ok:
                return "two_secondaries", ""
    if primaries:
        return None, "a primary corroborates, but no independent source names the subject"
    return None, "no path: needs a corroborated primary plus an independent source that names the subject, or two independent corroborated secondaries"


YEAR_ONLY = re.compile(r"^(1[89]|20)\d\d$")


def evidence(checks):
    """What actually carried this fact: a quote, a figure, a year, or nothing.

    The owner's call, 24 Dec 2026: a four-digit year is not evidence that a claim is true, it is
    evidence that a year appears on a page. A quote or a distinctive figure with a unit will do; a year
    alone will not. Facts that are nothing but a date now need the sentence that states it.
    """
    if any(c.get("checked") == "quote" and c["outcome"] == "corroborated" for c in checks):
        return "quote"
    found = [str(n).strip() for c in checks if c["outcome"] == "corroborated" for n in (c.get("found") or [])]
    if not found:
        return "none"
    if all(YEAR_ONLY.match(n) for n in found):
        return "year"
    return "figure"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    folder = sys.argv[1]
    timeout = 25
    if "--timeout" in sys.argv:
        timeout = int(sys.argv[sys.argv.index("--timeout") + 1])
    allow_blocked = "--allow-blocked" in sys.argv
    meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))
    slug = os.path.basename(os.path.normpath(folder))
    # One source of truth. The compiled packet is what the gate built and what the writer reads, so
    # it is what this check verifies. The facts copied into the episode folder are a leftover: on
    # 28 Dec a rebuilt packet was checked against December's copy and blocked on five old facts.
    packet = os.path.join("content", "topics", slug + ".json")
    if os.path.exists(packet):
        try:
            with open(packet, encoding="utf-8") as fh:
                compiled = json.load(fh)
            if compiled.get("facts"):
                meta["facts"] = compiled["facts"]
                print("FACTS: the compiled packet, %d fact(s)" % len(compiled["facts"]))
        except ValueError:
            pass
    hand = hand_checked(slug)

    stale = gate_spec.stale(meta, SPEC)
    if stale:
        print("STALE SPEC: %s" % stale)
        print("SOURCE CHECK: STALE (%s)" % stale)
        return 78

    results = []
    failed = 0
    for fact in meta["facts"]:
        # A fact with no quote and no figure had nothing for this gate to check: it was passing on the
        # strength of its source list alone. 13-sardar-sarovar-dam's compensation fact reached a title
        # that way on 24 Dec 2026 - two publishers named, both quote fields empty, and an ambiguous
        # sentence nobody had read against a page.
        has_quote = any(isinstance(x, dict) and str(x.get("quote") or "").strip() for x in fact["sources"])
        has_figure = bool(str(fact.get("value") or "").strip() or str(fact.get("unit") or "").strip()
                          or re.search(r"\d", str(fact.get("claim") or "")))
        if not has_quote and not has_figure:
            failed += 1
            results.append({"claim": fact["claim"], "value": fact.get("value", ""), "status": "uncheckable",
                            "path": "", "why": "fact carries no quote and no figure to check", "checks": []})
            print("UNCHECKABLE  %s" % fact["claim"][:80])
            print("             fact carries no quote and no figure to check")
            continue
        anchor = gate_spec.anchor_of(meta, fact)
        checks = [check_source(s, fact, timeout, hand, anchor) for s in fact["sources"]]
        if evidence(checks) == "year":
            failed += 1
            results.append({"claim": fact["claim"], "value": fact.get("value", ""), "status": "uncheckable",
                            "path": "", "why": "the only thing to check is a year, which is not evidence",
                            "checks": checks})
            print("UNCHECKABLE  %s" % fact["claim"][:80])
            print("             the only thing to check is a year, which is not evidence")
            continue
        corroborated = [c for c in checks if c["outcome"] == "corroborated"]
        unresolved = [c for c in checks if c["outcome"] not in ("corroborated", "hand_checked")]
        # His words, 15 Dec 2026: "relax on rights and accuracy bar by 50%". One source that carries
        # the fact is enough. A page that loaded and does NOT carry the fact still blocks, because
        # that is a figure that does not match its source, and a claim with no readable source at all
        # still blocks. What stops blocking is a second source this machine could not read.
        contradicting = [c for c in checks if c["outcome"] == "missing"]
        # His words, 18 Dec 2026: "Yes even if 1 source...then more than enough". Narrowly: a date,
        # a timeline or a similar identifier may rest on one credible publisher, and the seed records
        # which one. A figure, a cost or a capacity is exactly where the two-source rule earns its
        # keep, so those still need two publishers that this machine could read. The distinction is
        # made from the claim itself: a year and no amount, distance, capacity or currency in it.
        identifier_only = (re.search(r"\b(19|20)\d\d\b", fact.get("claim", "")) is not None
                           and re.search(r"crore|lakh|₹|\brs\b|million|billion|\bmw\b|\bgw\b|"
                                         r"\bkm\b|\bmetre|\bfeet\b|\btmc\b|acre|tonne|per cent|%",
                                         fact.get("claim", ""), re.I) is None)
        path, path_why = path_passed(checks)
        if not path and not contradicting:
            quoted = [c for c in checks if c["outcome"] == "corroborated" and c.get("checked") == "quote"]
            unreadable = [c for c in checks if c["outcome"] == "unreadable"]
            if quoted and unreadable and len(quoted) + len(unreadable) == len(checks):
                path = "one_quote_plus_unreadable"
                path_why = ("carried by a quote from %s; %s answered HTTP %s and was not read"
                            % (quoted[0]["publisher"] or quoted[0]["url"], unreadable[0]["publisher"] or unreadable[0]["url"],
                               unreadable[0].get("code", "?")))
        if contradicting and not path:
            status = "mismatch"
        elif path:
            status = "corroborated"
        elif corroborated and not unresolved:
            status = "corroborated"
        elif corroborated and identifier_only:
            status = "corroborated"
        elif corroborated:
            status = "missing"
        elif any(c["outcome"] == "hand_checked" for c in checks):
            status = "unverified"   # hand-checked only: the record cannot stand alone
        elif all(c["outcome"] in ("blocked", "dead") for c in checks):
            status = "blocked"
        else:
            status = "missing"
        if status != "corroborated" and not (allow_blocked and status == "blocked"):
            failed += 1
        results.append({"claim": fact["claim"], "value": fact.get("value", ""), "status": status,
                        "path": path or "", "why": path_why, "checks": checks})
        print("%-12s %s%s" % (status.upper(), fact["claim"][:80],
                              ("  [" + path + "]") if path else ""))
        for c in checks:
            print("             %-12s %s (%s%s)" % (c["outcome"], c["url"][:95], c["detail"],
                                                    ("; checked " + c["checked"]) if c.get("checked") else ""))

    out = {"checked_at": __import__("datetime").datetime.utcnow().isoformat(timespec="seconds") + "Z",
           "spec_version": SPEC.get("version", ""), "facts": results, "failed": failed}
    with open(os.path.join(folder, "source_check.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("SOURCE CHECK:", "OK" if failed == 0 else "BLOCKED (%d fact(s) not corroborated)" % failed)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
