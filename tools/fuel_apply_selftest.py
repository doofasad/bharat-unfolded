#!/usr/bin/env python3
"""Selftest: the write path refuses a fact it cannot back.

A fact row is what every later stage reads. If it is written with an encyclopaedia as
source one and a bare link as source two, no packet built from it can ever be checked,
and the gate refuses the whole seed. So the refusal belongs here, at the write.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuel_apply as A  # noqa: E402

GOOD = {
    "src1_url": "https://indianexpress.com/article/x",
    "src1_publisher": "Indian Express",
    "src1_quote": "Bahuguna led the Chipko movement from 1973 until the movement's end.",
    "src2_url": "https://india.mongabay.com/2021/05/obituary",
    "src2_publisher": "Mongabay India",
    "src2_quote": "Sunderlal Bahuguna, who gave the Chipko movement its slogan, died in 2021.",
}

CASES = [
    ("two publishers, both quoting the claim", GOOD, True),
    ("two encyclopaedia pages cannot carry a claim", dict(GOOD, src1_url="https://en.wikipedia.org/wiki/Tehri_Dam", src1_publisher="Wikipedia", src2_url="https://en.wikipedia.org/wiki/Bhagirathi", src2_publisher="Wikipedia (Bhagirathi)"), False),
    ("the encyclopaedia may corroborate a quoted claim", dict(GOOD, src2_url="https://en.wikipedia.org/wiki/Tehri_Dam", src2_publisher="Wikipedia", src2_quote="Tehri Dam is a 260.5-metre-high rock and earth-fill embankment dam."), True),
    ("a publisher with no quote is not a source", dict(GOOD, src2_quote=""), False),
    ("a bare link with no publisher is not a source", dict(GOOD, src1_publisher=""), False),
    ("the same publisher twice is one source", dict(GOOD, src1_publisher="Indian Express", src2_publisher="indian express"), False),
    ("the same URL twice is one source", dict(GOOD, src2_url=GOOD["src1_url"]), False),
    ("a placeholder link with no quote is not a source", dict(GOOD, src2_url="https://example.com/x", src2_quote=""), False),
]


def main():
    bad = 0
    for name, fact, want in CASES:
        got = A.fact_sources_ok(fact)
        ok = got == want
        print(("ok   " if ok else "FAIL ") + name)
        bad += 0 if ok else 1
    print("FUEL APPLY SELFTEST: " + ("PASS" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
