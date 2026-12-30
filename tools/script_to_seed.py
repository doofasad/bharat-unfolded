#!/usr/bin/env python3
"""An authored script becomes an episode folder and a seed packet, or it is refused.

The owner's ask of 30 Dec 2026: he writes the script, and the machine should not need an hour of hand
work before the pipeline can render it. This tool does that step and nothing else. It does not write,
rewrite or improve a line, and it does not soften a claim to make the pipeline run.

Two rules, both the owner's:

1. The sources stay real and independent. Every fact comes from the article's own references, two per
   fact, exactly as the fuel engine builds them. Nothing here invents a source, and nothing here
   rewrites a script line to match a source.
2. If the script asserts something the sources do not carry, the script is refused and the line is
   named. The seed does not absorb the script's version. That is the difference between a pipeline and
   an agreement machine.

The gates stay where they are: this writes the folder and the packet, and the pipeline's own gates
judge the result as they judge any other episode.

  python3 tools/script_to_seed.py --slug 71-some-subject --subject "Some Subject" --script lines.txt
  python3 tools/script_to_seed.py ... --dry-run          # say what it would write, write nothing
  python3 tools/script_to_seed.py --selftest             # no network, fixtures only
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

STOP = {"the", "and", "was", "were", "that", "this", "with", "from", "have", "been", "they", "them",
        "then", "than", "when", "what", "which", "into", "over", "under", "after", "before", "its",
        "his", "her", "their", "for", "not", "but", "are", "had", "has", "who", "all", "one", "two",
        "out", "off", "put", "made", "more", "most", "very", "still", "now", "did", "does", "him"}


def tokens(line):
    """What a line asserts that can be checked: numbers, years and names."""
    out = []
    for n in re.findall(r"\d[\d,.]*", line or ""):
        n = n.strip(".,")
        if n:
            out.append(("number", n))
    for w in re.findall(r"\b[A-Z][a-z]{2,}\b", line or ""):
        if w.casefold() not in STOP:
            out.append(("name", w))
    return out


def supported(line, claims, subject):
    """(ok, [the tokens the sources do not carry])."""
    haystack = " ".join(claims + [subject or ""]).casefold()
    missing = []
    for kind, tok in tokens(line):
        probe = tok.casefold()
        if kind == "number":
            # 1,800 and 1800 are the same figure; compare with separators stripped
            probe = probe.replace(",", "")
            if probe not in haystack.replace(",", ""):
                missing.append(tok)
        elif probe not in haystack:
            missing.append(tok)
    return (not missing), missing


def content_words(line):
    return {w for w in re.findall(r"[a-z]{4,}", (line or "").casefold()) if w not in STOP}


def check_script(lines, claims, subject):
    """(refused, warned). A line with a number or a name the sources do not carry is refused.

    A line with neither is narration, and narration cannot be checked by matching tokens: "He led that
    fight for more than two decades" is a true line that shares no word with a fact. Those are listed as
    warnings, with the words that do not appear in the sources, so a person reads them rather than the
    tool pretending it verified them.
    """
    bad, warned = [], []
    haystack = " ".join(claims + [subject or ""]).casefold()
    for i, line in enumerate(lines, 1):
        ok, missing = supported(line, claims, subject)
        if not ok:
            bad.append((i, line, missing))
            continue
        if not tokens(line):
            words = content_words(line)
            if words and not (words & set(re.findall(r"[a-z]{4,}", haystack))):
                warned.append((i, line, sorted(words)[:4]))
    return bad, warned


def selftest():
    fails = []

    def check(name, ok, detail=""):
        print("%-58s %s%s" % (name, "ok" if ok else "FAIL",
                              ("  " + detail) if detail and not ok else ""))
        if not ok:
            fails.append(name)

    claims = ["The bridge opened to traffic in 1998.", "It carried 40,000 vehicles a day by 2015."]
    ok, missing = supported("It opened in 1998 and carried 40,000 vehicles.", claims, "The Bridge")
    check("a line the sources carry passes", ok, str(missing))
    ok, missing = supported("It opened in 1998 and carried 90,000 vehicles.", claims, "The Bridge")
    check("a changed number is refused", not ok, str(missing))
    check("the refused token is named", missing == ["90,000"], str(missing))
    bad, warned = check_script(["It opened in 1998.", "It carried 90,000 vehicles."], claims, "The Bridge")
    check("the refused line is reported with its number", len(bad) == 1 and bad[0][0] == 2, str(bad))
    bad, warned = check_script(["A minister called it a marvel."], claims, "The Bridge")
    check("narration with no tokens is warned about, not refused", not bad and len(warned) == 1, str(bad))
    bad, warned = check_script(["It carried 40,000 vehicles a day."], claims, "The Bridge")
    check("a line the sources carry is not warned about", not bad and not warned, str(warned))
    check("a separator in a figure does not refuse it",
          supported("1,800 people", ["1800 people died"], "x")[0])
    print("\nscript to seed: %s" % ("ok" if not fails else "%d FAIL" % len(fails)))
    return 0 if not fails else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    def arg(name, default=""):
        return argv[argv.index(name) + 1] if name in argv else default
    slug, subject, script_path = arg("--slug"), arg("--subject"), arg("--script")
    dry = "--dry-run" in argv
    if not (slug and subject and script_path):
        print(__doc__)
        return 2
    lines = [l.strip() for l in open(script_path, encoding="utf-8").read().splitlines() if l.strip()]
    if not lines:
        print("script to seed: %s has no lines" % script_path)
        return 2

    import fuel_sources as FS
    import fuel_facts as FF
    resolved = FS.resolve_page(subject)
    if not resolved.get("page"):
        print("script to seed: no Wikipedia page resolves for %r, so there are no sources to check "
              "against. Nothing written." % subject)
        return 3
    art = FS.article(resolved["page"])
    facts = FF.build(art, max_refs=16)
    claims = [f.get("claim", "") for f in facts if f.get("corroborated", True)]
    if not claims:
        print("script to seed: the article's facts did not corroborate, so there is nothing to check "
              "the script against. Nothing written.")
        return 3

    bad, warned = check_script(lines, claims, art.get("title", subject))
    if warned:
        print("script to seed: %d line(s) carry no number or name to check, read them yourself:" % len(warned))
        for n, line, words in warned:
            print("  line %d: %s  (no source word in common: %s)" % (n, line[:80], ", ".join(words)))
    if bad:
        print("script to seed: REFUSED. %d line(s) assert something the sources do not carry:" % len(bad))
        for n, line, missing in bad:
            print("  line %d: %s" % (n, line[:90]))
            print("           not in the sources: %s" % ", ".join(missing))
        print("Nothing written. The seed does not absorb the script's version of a fact.")
        return 4

    directory = os.path.join(ROOT, "episodes", slug)
    seed_path = os.path.join(ROOT, "content", "seeds", "fuel", slug + ".json")
    if dry:
        print("script to seed: would write %s/script.json and %s" % (directory, seed_path))
        return 0
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "script.json"), "w", encoding="utf-8") as fh:
        json.dump(lines, fh, ensure_ascii=False, indent=1)
    seed = {"slug": slug, "subject": subject, "title_main": art.get("title", subject),
            "facts": facts, "added_by": "script_to_seed",
            "note": "the script came from the owner; every fact here is the article's own, two sources each"}
    with open(seed_path, "w", encoding="utf-8") as fh:
        json.dump(seed, fh, ensure_ascii=False, indent=1)
    print("script to seed: wrote %s/script.json (%d lines) and %s" % (directory, len(lines), seed_path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
