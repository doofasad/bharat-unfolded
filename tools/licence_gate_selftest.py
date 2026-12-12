#!/usr/bin/env python3
"""Offline self-test for the media licence gate. No network.

Proves the policy matrix and the two refusals the gate exists for:
  - a licence that only starts with "CC BY" is not approved (the old prefix bug)
  - an asset with no record, or whose file changed after verification, is blocked

Run: python3 tools/licence_gate_selftest.py
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import media_policy as MP
import depiction_policy as DP

FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (name, got, want))
        print("FAIL %-58s got %r want %r" % (name, got, want))
    else:
        print("ok   %-58s %r" % (name, got))


def decision(licence, sheet=None):
    return MP.decide(licence, sheet)["decision"]


def main():
    check('Modi depiction hard refusal', DP.assess('Shri Narendra Damodardas Modi looks on', '')[0], MP.REJECTED)
    check('inauguration mention is not a hard refusal', DP.assess('Bridge inaugurated by Narendra Modi', '')[0], MP.MANUAL_REVIEW)
    check('other named officeholder needs review', DP.assess('Bridge opening', '', {'result':'officeholder','name':'Example Minister'})[0], MP.MANUAL_REVIEW)
    check('silent source cannot clear photo', DP.assess('Bridge', '')[0], MP.MANUAL_REVIEW)
    check('positive visual review clears depiction', DP.assess('Bridge', '', {'result':'clear','reviewed_by':'Reviewer','reviewed_at':'2026-12-12'})[0], MP.APPROVED)
    # --- the policy matrix
    check("CC0 approved", decision("CC0"), MP.APPROVED)
    check("CC0 1.0 approved", decision("CC0 1.0"), MP.APPROVED)
    check("public domain approved", decision("Public domain"), MP.APPROVED)
    check("CC BY 4.0 approved", decision("CC BY 4.0"), MP.APPROVED)
    check("CC BY 2.0 approved", decision("CC BY 2.0"), MP.APPROVED)
    check("CC BY 3.0 de approved", decision("CC BY 3.0 de"), MP.APPROVED)
    check("CC BY-SA 4.0 manual", decision("CC BY-SA 4.0"), MP.MANUAL_REVIEW)
    check("CC BY-SA 2.0 manual", decision("CC BY-SA 2.0"), MP.MANUAL_REVIEW)
    check("CC BY-SA 3.0 de manual", decision("CC BY-SA 3.0 de"), MP.MANUAL_REVIEW)
    check("GODL-India manual (not on the list)", decision("GODL-India"), MP.MANUAL_REVIEW)
    check("unknown licence manual", decision("Some Museum Licence"), MP.MANUAL_REVIEW)
    check("empty licence manual", decision(""), MP.MANUAL_REVIEW)
    check("None licence manual", decision(None), MP.MANUAL_REVIEW)

    # --- NC and ND, in every shape the prefix bug used to let through
    for lic in ("CC BY-NC 4.0", "CC BY-NC-SA 4.0", "CC BY-NC-ND 4.0", "CC BY-ND 4.0",
                "CC BY-ND 2.0", "cc by-nc 3.0", "CC BY 4.0 NonCommercial"):
        check("%s rejected" % lic, decision(lic), MP.REJECTED)

    # the exact bug: the old regex was a prefix match
    import re
    old_allow = re.compile(r"^(CC0|CC BY|CC BY-SA|Public domain|GODL)", re.I)
    check("old regex passes CC BY-NC-SA 4.0", bool(old_allow.match("CC BY-NC-SA 4.0")), True)
    check("new policy rejects CC BY-NC-SA 4.0", decision("CC BY-NC-SA 4.0"), MP.REJECTED)

    # --- conflicts
    check("sheet CC BY vs page CC BY-SA is a conflict",
          decision("CC BY-SA 4.0", "CC BY 4.0"), MP.MANUAL_REVIEW)
    check("sheet CC0 vs page CC BY 4.0 is a conflict",
          decision("CC BY 4.0", "CC0"), MP.MANUAL_REVIEW)
    check("sheet CC BY 3.0 vs page CC BY 4.0 is a conflict",
          decision("CC BY 4.0", "CC BY 3.0"), MP.MANUAL_REVIEW)
    check("same licence is not a conflict", decision("CC BY 4.0", "CC BY 4.0"), MP.APPROVED)
    check("sheet NC is rejected", decision("CC0", "CC BY-NC 4.0"), MP.REJECTED)

    # --- terms travel with the decision
    by = MP.decide("CC BY 4.0")
    check("CC BY commercial allowed", by["commercial_allowed"], True)
    check("CC BY derivatives allowed", by["derivatives_allowed"], True)
    check("CC BY attribution required", by["attribution_required"], True)
    check("CC BY commercial term quoted", "even commercially" in (by["commercial_term"] or ""), True)
    check("CC0 attribution not required", MP.decide("CC0")["attribution_required"], False)

    # --- credit generation
    line = MP.credit_description("Atal Tunnel.jpg", "Jagseer S Sidhu", "CC BY-SA 4.0",
                                 "https://creativecommons.org/licenses/by-sa/4.0",
                                 "https://commons.wikimedia.org/wiki/File:Atal_Tunnel.jpg", "CC_BY_SA")
    check("description credit names the title", "Atal Tunnel.jpg" in line, True)
    check("description credit links the licence", "creativecommons.org/licenses/by-sa/4.0" in line, True)
    check("description credit links the source", "File:Atal_Tunnel.jpg" in line, True)
    check("description credit says changes were made", "cropped" in line, True)

    # --- check(): the pipeline gate, against a temp register and temp episode
    tmp = tempfile.mkdtemp(prefix="lg_selftest_")
    media = os.path.join(tmp, "media")
    ep = os.path.join(tmp, "episodes", "99-selftest")
    os.makedirs(os.path.join(ep, "photos"))
    os.makedirs(media)
    with open(os.path.join(ep, "scenes.json"), "w") as f:
        json.dump([{"photo": "a.jpg"}, {"photo": "b.jpg"}], f)
    with open(os.path.join(ep, "meta.json"), "w") as f:
        json.dump({"photos": [{"file": "a.jpg", "page": "https://commons.wikimedia.org/wiki/File:A.jpg"},
                              {"file": "b.jpg", "page": "https://commons.wikimedia.org/wiki/File:B.jpg"}]}, f)
    for n in ("a.jpg", "b.jpg"):
        with open(os.path.join(ep, "photos", n), "wb") as f:
            f.write(n.encode())
    gate = os.path.join(os.path.dirname(os.path.abspath(__file__)), "licence_gate.py")

    def run_check():
        return subprocess.run([sys.executable, gate, "check", ep, "--media", media],
                              capture_output=True, text=True).returncode

    check("no records blocks", run_check(), 1)

    import hashlib
    def sha(p):
        return hashlib.sha256(open(p, "rb").read()).hexdigest()

    def write_registry(decision_a, decision_b, sha_a):
        with open(os.path.join(media, "register.jsonl"), "w") as f:
            for name, dec, digest in (("a.jpg", decision_a, sha_a), ("b.jpg", decision_b, None)):
                rec = {"asset_key": "commons:" + name, "episode": "episodes/99-selftest",
                       "file": name, "decision": dec, "reason": "test", "licence": "CC0",
                       "depiction_review": {"decision": MP.APPROVED},
                       "integrity": {"sha256": digest or sha(os.path.join(ep, "photos", name))}}
                f.write(json.dumps(rec) + "\n")

    write_registry(MP.APPROVED, MP.APPROVED, None)
    check("all approved with matching sha passes", run_check(), 0)
    write_registry(MP.APPROVED, MP.MANUAL_REVIEW, None)
    check("a manual-review asset blocks", run_check(), 1)
    write_registry(MP.APPROVED, MP.REJECTED, None)
    check("a rejected asset blocks", run_check(), 1)
    write_registry(MP.APPROVED, MP.APPROVED, "0" * 64)
    check("a changed file blocks", run_check(), 1)

    print()
    if FAILS:
        print("SELFTEST FAILED: %d" % len(FAILS))
        return 1
    print("SELFTEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
