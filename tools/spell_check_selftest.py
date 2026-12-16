"""Fixtures for the Devanagari spelling gate.

Every case here is a word the gate got wrong, or a word it must never stop getting right. Run:
    python3 tools/spell_check_selftest.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spell_check as SC

# Correct Hindi the gate refused on 14 and 16 Dec 2026, and must now accept.
MUST_PASS = [
    "उठाएंगे",       # 16 Dec: refused as "not a Hindi word"; उठाना + आएंगे
    "दिखाएंगे",
    "बनाएंगे",
    "करेंगे",
    "होंगे",
    "जाएगा",
    "लगेंगे",
    "छोटे",          # 14 Dec: an affix form of छोटा, not in the .dic
    "यहाँ",
    "सभी",
    "वीं",           # 14 Dec: an ordinal ending, not a word
    "शिखर",
]

# Misspellings the gate exists to catch. These must keep failing.
MUST_FAIL = [
    "सिखर",          # the 14 Dec catch: शिखर one letter off
    "पत्थरर",        # a doubled letter, caught as a near miss of पत्थार
    "बवेर",          # a variant's nonsense word, near misses पवेर/बखेर/बटेर
]


def main():
    bad = []
    for w in MUST_PASS:
        if not SC.in_dictionary(w):
            bad.append("refused correct Hindi: %s" % w)
    for w in MUST_FAIL:
        if SC.in_dictionary(w):
            bad.append("accepted a misspelling: %s" % w)
    # The ordinal strip and the near-miss report, end to end, through the same call the gate makes.
    faults = SC.check_lines(["आँगन 82 गुणा 46 मीटर।", "यह 11वीं सदी में बना।"], "", None, set())
    if faults:
        bad.append("ordinals or correct Hindi flagged: %s" % faults)
    caught = SC.check_lines(["कारीगर ने कहा, 'इतना भारी, कैसे उठाएंगे?'"], "", None, set())
    if caught:
        bad.append("उठाएंगे still flagged: %s" % caught)
    miss = SC.check_lines(["मंदिर का सिखर ऊँचा है।"], "", None, set())
    if not miss:
        bad.append("सिखर no longer caught")
    for b in bad:
        print("FAIL " + b)
    print("spell_check selftest: %d passed, %d failed" % (len(MUST_PASS) + len(MUST_FAIL) + 3 - len(bad), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
