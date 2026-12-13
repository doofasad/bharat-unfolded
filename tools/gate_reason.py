"""One clause for a queue block reason, taken from the gate's own words.

mark-failed used to record the gate's name, so Tehri Dam's card said "gate quality failed" while
the gate itself had said which two photographs were share-alike. The specific words existed and
were thrown away. This turns a gate's output into the one clause the queue keeps.

dashboard_status.py refuses a reason over 160 characters or holding more than one period, so the
file name is dropped (a photograph is the subject, not its name) and the text is cut to one clause.

Usage: python3 tools/gate_reason.py "$RUNNER_TEMP/gate_out.txt" quality
"""
import re
import sys

FILE = re.compile(r"(?:photograph\s+)?\S+\.(?:jpg|jpeg|png|webp|mp4|wav)\b", re.I)


def one_clause(text, gate="gate", limit=150):
    lines = [ln.strip() for ln in (text or "").splitlines()
             if any(w in ln.upper() for w in ("FAIL", "BLOCKED", "REFUSED"))]
    clause = lines[0] if lines else ""
    clause = re.sub(r"^(?:FAIL|BLOCKED|REFUSED)\s*:?\s*", "", clause, flags=re.I)
    clause = FILE.sub("a photograph", clause)
    clause = re.sub(r"\s+", " ", clause).strip(" .;:,")
    if clause.count(".") > 1:
        clause = clause[:clause.rindex(".")].strip(" .;:,")
    if len(clause) > limit:
        clause = clause[:limit].rsplit(" ", 1)[0].strip(" .;:,")
    return clause or "gate %s failed" % gate


def main(argv):
    if len(argv) < 2:
        print("usage: gate_reason.py GATE_OUTPUT_FILE [gate name]", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        text = ""
    print(one_clause(text, argv[2] if len(argv) > 2 else "gate"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
