"""Locks the licence policy against the bug that cost a render: "CC BY-SA" passing as "CC BY".

The seed gate tested a prefix, so share-alike entered at intake while the build gate refused it and
the refusal arrived after voice and render. These cases fail if that ever comes back, and they fail
if a block reason stops being one clause, because dashboard_status.py will not publish a blocked row
whose reason holds more than one period or runs past 160 characters.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licence_policy as L

CASES = [
    ("CC BY-SA 4.0", False), ("cc by-sa 2.0", False), ("CC BY-SA 3.0", False),
    ("CC BY 4.0", True), ("cc by 2.0", True), ("CC0", True), ("CC0 1.0", True),
    ("Public domain", True), ("GODL-India", True),
    ("CC BY-NC 4.0", False), ("CC BY-ND 4.0", False), ("", False), (None, False),
    ("All rights reserved", False),
]

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (("  " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


for licence, allowed in CASES:
    why = L.reason(licence)
    check("%r is %s" % (licence, "allowed" if allowed else "refused"),
          (why is None) == allowed, "reason=%r" % why)

with tempfile.TemporaryDirectory() as d:
    json.dump([{"file": "a.jpg", "licence": "CC BY 4.0"},
               {"file": "b.jpg", "licence": "CC0"},
               {"file": "c.jpg", "licence": "CC BY-SA 4.0"}],
              open(os.path.join(d, "photos_licences.json"), "w"))
    check("a mixed set reports only the refused photograph", len(L.problems(d)) == 1,
          repr(L.problems(d)))
    reason = L.block_reason(d)
    check("the block reason is one clause", reason is not None and reason.count(".") <= 1
          and len(reason) <= 160, repr(reason))

    json.dump([{"file": "a.jpg", "licence": "CC BY 4.0"}],
              open(os.path.join(d, "photos_licences.json"), "w"))
    check("a clean set gives no reason", L.block_reason(d) is None, repr(L.block_reason(d)))

    os.remove(os.path.join(d, "photos_licences.json"))
    check("no licence file is not a refusal", L.block_reason(d) is None)

# The government policy class is admitted on provenance, never on the licence string alone.
GOI = L.GOI_CLASS
ISRO_URL = "https://www.isro.gov.in/ISRO_EN/Copyright_Policy.html"
check("the class string alone proves nothing", L.reason(GOI) is not None, repr(L.reason(GOI)))
check("a full ISRO record is allowed",
      L.record_reason({"file": "a.jpg", "licence": GOI, "publisher": "ISRO",
                       "policy_url": ISRO_URL}) is None)
check("an ISRO record without the policy URL is refused",
      L.record_reason({"file": "a.jpg", "licence": GOI, "publisher": "ISRO"}) is not None)
check("an ISRO record without the body is refused",
      L.record_reason({"file": "a.jpg", "licence": GOI, "policy_url": ISRO_URL}) is not None)
check("an unregistered body is refused",
      L.record_reason({"file": "a.jpg", "licence": GOI, "publisher": "Some Ministry",
                       "policy_url": ISRO_URL}) is not None)
check("a policy URL that is not the one on file is refused",
      L.record_reason({"file": "a.jpg", "licence": GOI, "publisher": "ISRO",
                       "policy_url": "https://www.isro.gov.in/Website_Policy.html"}) is not None)
for body, why in (("DFCCIL", "needs written permission"), ("NPCIL", "refuses reproduction"),
                  ("ASI", "refuses reproduction")):
    row = L.bodies()[body]
    check("%s is not covered (%s)" % (body, why),
          L.record_reason({"file": "a.jpg", "licence": GOI, "publisher": body,
                           "policy_url": row["policy_url"]}) is not None)
check("the credit names the body and the policy page",
      L.credit({"licence": GOI, "publisher": "ISRO", "policy_url": ISRO_URL}).startswith("ISRO ("),
      L.credit({"licence": GOI, "publisher": "ISRO", "policy_url": ISRO_URL}))
with tempfile.TemporaryDirectory() as d:
    json.dump([{"file": "a.jpg", "licence": GOI, "publisher": "ISRO", "policy_url": ISRO_URL},
               {"file": "b.jpg", "licence": GOI, "publisher": "ASI",
                "policy_url": L.bodies()["ASI"]["policy_url"]}],
              open(os.path.join(d, "photos_licences.json"), "w"))
    check("a set mixing a covered body with ASI reports only ASI", len(L.problems(d)) == 1,
          repr(L.problems(d)))

print("\n%d checks, %d failed" % (len(CASES) + 4 + 12, len(fails)))
sys.exit(1 if fails else 0)
