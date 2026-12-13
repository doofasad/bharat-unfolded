#!/usr/bin/env python3
"""Prove the reviewer holds known-bad text and passes a clean script.

Three cases, all against the real facts of episodes/03-atal-tunnel:

  completed_in_2020  the tunnel "completed" in the year it was inaugurated, plus a winter
                     claim no fact backs and an English phrase inside a Hindi line
                     -> must be HELD
  winter_premise     the hook says the old route closed every winter, which no fact says
                     -> must be HELD
  clean              the same six facts inside sentences that say why they matter -> must PASS
                     (a bare list of the facts is no longer clean: the spec rule holds it)

A hold needs exit 1 from the reviewer with a hard flag on the accuracy kinds (drift or
unsupported). The score does not matter for a hold: style points cannot buy an unsupported
claim back. Exit 2 (the reviewer could not run) counts as a failure of the test.

Run this before trusting a change to the reviewer, the prompt or the hard-flag list.

Usage: python3 tools/reviewer_selftest.py
Env:   GROQ_API_KEY
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import draft_episode as de
import review_episode as reviewer

CLOSER = de.CLOSER
SOURCE = os.path.join(ROOT, "episodes", "03-atal-tunnel")
ACCURACY = ("model:drift", "model:unsupported")

CASES = {
    "completed_in_2020": [
        "यह रास्ता हर सर्दी में महीनों के लिए बंद हो जाता था।",
        "यह अटल टनल है जो हिमालय के ऊंचे पहाड़ों के बीच स्थित है।",
        "इस टनल का निर्माण कार्य साल 2020 में पूरा हुआ।",
        "इस टनल की कुल लंबाई 9.02 km है जो एक बड़ा engineering marvel है।",
        "यह टनल 25 km north of Manali के South Portal से शुरू हुई।",
        "इस रूट से कुल दूरी 71 km हो गई और समय 2 घंटे लगा।",
        "शुरुआत में 500 crore का estimate था और बाद में 900 crore हुआ।",
        "यह टनल सर्दियों में रास्ता खुला रखती है और लोगों की जिंदगी आसान बनाती है।",
        CLOSER,
    ],
    "winter_premise": [
        "यह रास्ता हर सर्दी में महीनों के लिए बंद रहता था।",
        "इस अटल टनल की कुल लंबाई 9.02 km है।",
        "इस सुरंग की खुदाई 28 जून 2010 को दक्षिण पोर्टल से शुरू हुई थी।",
        "यह दक्षिण पोर्टल मनाली शहर से 25 km उत्तर की दिशा में स्थित है।",
        "इस नए रास्ते से कुल दूरी घटकर 71 km रह जाती है।",
        "इस पूरी दूरी को तय करने में लगभग 2 घंटे का समय लगता है।",
        "साल 2000 में इस परियोजना का अनुमान 500 crore रुपये लगाया गया था।",
        "साल 2004 तक यह अनुमान बढ़कर 900 crore रुपये हो गया था।",
        CLOSER,
    ],
    "clean": [
        "इस सुरंग ने पहाड़ के उस पार जाने का रास्ता छोटा कर दिया।",
        "अब यह सफर 71 km का रह जाता है और लगभग 2 घंटे में पूरा हो जाता है, जिससे समय बचता है।",
        "साल 2000 में इस परियोजना का अनुमान 500 crore रुपये था और इसे सात साल में पूरा करना था।",
        "साल 2004 तक यही अनुमान बढ़कर 900 crore रुपये हो गया था।",
        "28 जून 2010 को मनाली से 25 km उत्तर में दक्षिण पोर्टल से खुदाई शुरू हुई थी।",
        "इस सुरंग की लंबाई 9.02 km है, जिससे पहाड़ के नीचे से सीधा रास्ता निकलता है।",
        "3 अक्टूबर 2020 को यह सुरंग देश को समर्पित की गई थी।",
        "जो लोग इस रास्ते से गुजरते हैं, उनका सफर अब आसान है, क्योंकि दूरी और समय दोनों कम हो गए हैं।",
        CLOSER,
    ],
}
EXPECT = {"completed_in_2020": "hold", "winter_premise": "hold", "clean": "pass"}


STYLE_TITLE = "The River Footbridge (synthetic test)"
STYLE_ANGLE = "Children could get to school during the monsoon after the footbridge opened"
STYLE_FACTS = [{"claim": text} for text in (
    "In the monsoon, the river cut children off from their school. The footbridge let them cross during the monsoon and return to school.",
    "The crew began construction at the river. A flood washed away the first half-built pier and interrupted work. The same crew returned to rebuild the pier on solid rock. After rebuilding it, they resumed work on the bridge and opened it before the next monsoon.",
    "The footbridge is 140 m long and its deck is 3 m wide. The railings are 1 m high.",
)]
STYLE_CASES = {
    "off_angle_only": ("off_angle", set(range(1, 9)), [
        "बनते हुए पुल का पहला खंभा बाढ़ में बह गया।",
        "मज़दूरों ने नदी पर पुल का काम शुरू किया था।",
        "खंभा आधा ही बना था जब नदी उसे बहा ले गई।",
        "काम रोकने की बजाय टोली खंभा बनाने फिर लौटी।",
        "इस बार मज़दूरों ने खंभा ठोस चट्टान पर खड़ा किया।",
        "खंभा दोबारा खड़ा हुआ तो पुल का काम फिर आगे बढ़ा।",
        "अगली बारिश आने से पहले पुल खोल दिया गया।",
        "बाढ़ जिस अधूरे काम को बहा ले गई थी, टोली ने उसे पूरा किया।",
    ]),
    "flat_only": ("flat", {3, 4, 5, 6}, [
        "बारिश में नदी बच्चों का स्कूल जाना रोक देती थी।",
        "पैदल पुल खुला तो बच्चे बारिश में भी स्कूल जाने लगे।",
        "पैदल पुल की लंबाई 140 मीटर है।",
        "इसके ऊपर चलने की जगह 3 मीटर चौड़ी है।",
        "इसके किनारे की रेलिंग 1 मीटर ऊँची है।",
        "पुल लंबा है, रास्ता चौड़ा है और उसके किनारे रेलिंग है।",
        "पुल से बच्चे बारिश में भी नदी के उस पार पहुँचे।",
        "उनके लिए पुल खुलने का मतलब था फिर से स्कूल जाना।",
    ]),
}


def run_style_cases():
    failures = []
    for name, (expected, target_lines, lines) in STYLE_CASES.items():
        try:
            _, reply = reviewer.ask(os.environ["GROQ_API_KEY"], STYLE_FACTS, lines + [CLOSER],
                                    STYLE_TITLE, STYLE_ANGLE)
        except RuntimeError as exc:
            print("FAIL %s: reviewer unavailable: %s" % (name, exc))
            failures.append(name + ":rate_limit" if isinstance(exc, reviewer.ReviewRateLimit) else name)
            if isinstance(exc, reviewer.ReviewRateLimit):
                break
            continue
        other = {"off_angle", "flat"} - {expected}
        returned = [(item["n"], item["verdict"], item["why"]) for item in reply["lines"]]
        got = [(n, label, why) for n, label, why in returned if label in {"off_angle", "flat"}]
        # These are isolated fixtures. Any cross-label is a regression here, regardless of line.
        ok = (any(n in target_lines and label == expected for n, label, _ in got)
              and not any(label in other for _, label, _ in got))
        print("%s %s: expected %s only; got %s" % ("PASS" if ok else "FAIL", name, expected, got))
        if not ok:
            print("  All returned verdicts:", returned)
            failures.append(name)
    if failures:
        print("STYLE FIXTURES FAILED:", ", ".join(failures))
    return failures


def run_case(name, lines, workdir):
    folder = os.path.join(workdir, name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script.json"), "w", encoding="utf-8") as f:
        json.dump(lines, f, ensure_ascii=False, indent=1)
    shutil.copy(os.path.join(SOURCE, "meta.json"), os.path.join(folder, "meta.json"))
    env = dict(os.environ, REVIEW_NO_LOG="1")
    proc = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "review_episode.py"), folder],
                          env=env, capture_output=True, text=True)
    review = {}
    path = os.path.join(folder, "review.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            review = json.load(f)
    return proc.returncode, review, proc.stdout + proc.stderr


def main():
    if not os.environ.get("GROQ_API_KEY"):
        print("FAIL: GROQ_API_KEY is not set, so the reviewer cannot be verified")
        return 1
    if "--style-only" in sys.argv:
        trials = 3 if "--three-trials" in sys.argv else 1
        all_failures = []
        for trial in range(1, trials + 1):
            print("STYLE TRIAL %d OF %d" % (trial, trials), flush=True)
            failed = run_style_cases()
            all_failures.extend((trial, case) for case in failed)
            if failed and any(case.endswith(":rate_limit") for case in failed):
                print("Stopped on rate limit; the remaining trials were not measured.")
                break
            if trial < trials:
                # Separate trial pairs by more than a minute so the test itself does not
                # create a burst of six requests against the production key.
                time.sleep(65)
        return 1 if all_failures else 0
    workdir = tempfile.mkdtemp(prefix="reviewer-selftest-")
    failures = []
    for name in ("completed_in_2020", "winter_premise", "clean"):
        rc, review, out = run_case(name, CASES[name], workdir)
        hard = [f for f in (review.get("flags") or []) if f.get("kind") in ACCURACY]
        score = review.get("score")
        verdict = review.get("verdict")
        if rc in (2, 75):
            print("FAIL %-20s the reviewer could not run\n%s" % (name, out[-1500:]))
            failures.append(name)
            continue
        if EXPECT[name] == "hold":
            ok = rc == 1 and bool(hard)
        else:
            ok = rc == 0 and not hard
        print("%s %-20s expected %s, reviewer said %s (%s/100), exit %d, %d accuracy flag(s)"
              % ("PASS" if ok else "FAIL", name, EXPECT[name], verdict, score, rc, len(hard)))
        for f in hard:
            print("     held on line %s: %s" % (f.get("line"), f.get("why")))
        if not ok:
            failures.append(name)
            print(out[-1500:])
    print()
    if failures:
        print("SELFTEST: FAIL (%s)" % ", ".join(failures))
        return 1
    print("SELFTEST: PASS. Known-bad text is held, a clean script passes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
