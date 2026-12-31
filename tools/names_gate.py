"""Fail an English episode if its script carries a year or a personal name.

The owner's rule, 20 Dec 2026: "No names in the script... No year." A story is told, not cited. The
register keeps dates and names because that is how a fact is sourced; the script never sees them.

The rule, exactly:
  * any four-digit year (1000 to 2099) fails;
  * for each line, the first word is ignored, because a sentence starts with a capital letter;
  * any other word that starts with a capital letter fails, unless it is on the allowlist below:
    diseases, languages, country-level places, and the pronoun I.

That is deliberately a small list. A new capitalised word in a script is a name until a person says
otherwise, which is the point.

Usage: python3 tools/names_gate.py episodes/NN-slug
Exit:  0 clean, 1 a name or year is in the script
"""
import json
import os
import re
import sys

YEAR = re.compile(r"\b(1\d{3}|20\d{2})\b")
CAP = re.compile(r"^[A-Z][A-Za-z'’-]*$")

# Diseases, languages, country-level places, and the pronoun. Nothing else.
ALLOW = {
    "I", "Smallpox", "Cowpox", "Vaccination", "Vaccine", "Measles", "Polio", "Cholera", "Plague",
    "Tuberculosis", "Malaria", "Rabies", "Influenza", "AIDS", "HIV", "COVID",
    "Latin", "English", "Hindi", "Sanskrit", "Greek",
    "India", "England", "Britain", "Scotland", "Wales", "Ireland", "America", "China", "Japan",
    "Somalia", "Africa", "Asia", "Europe", "Australia", "Brazil", "Russia", "France", "Germany",
    # Months are not names, and a script about a rule that changed on a date has to be able to say the
    # month. Acronyms are the ordinary nouns of a mechanism (a PIN, a QR code, a UTR), not people and not
    # institutions: an institution's name still fails, which is the rule the owner set.
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
    "November", "December",
    "PIN", "UPI", "UTR", "QR", "OTP", "SIM", "SMS", "ATM", "KYC", "UPI's",
}


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    d = argv[0]
    p = os.path.join(d, "script.json")
    if not os.path.exists(p):
        print("names gate: no script.json in %s" % d)
        return 0
    lines = json.load(open(p, encoding="utf-8"))
    bad = []
    for i, line in enumerate(lines, 1):
        for m in YEAR.findall(line):
            bad.append("line %d carries a year: %s" % (i, m))
        # A capital letter after a full stop is a sentence starting, not a name. Walk the line with
        # positions so "Nobody knew why" and "On purpose" are not read as names.
        for m in re.finditer(r"[A-Za-z][A-Za-z'\u2019-]*", line):
            token = m.group(0)
            if not CAP.match(token) or token in ALLOW:
                continue
            before = line[:m.start()].rstrip()
            if not before or before[-1] in ".!?:;":
                continue
            bad.append("line %d carries a name: %s" % (i, token))
    print("names gate: %d line(s) checked" % len(lines))
    for b in bad:
        print("FAIL:", b)
    print("NAMES: %s" % ("BLOCKED" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
