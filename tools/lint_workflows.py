"""Refuse a workflow whose shell does not parse.

On 25 Dec 2026 the 09:37 draft went red on a morning when it had nothing to draft: a REASON string was
written as 'The writer\\'s title...' inside a YAML block, which bash reads as an unterminated quote. The
run had done nothing wrong up to that point and nothing after it could run.

Text, not YAML: the draft job installs pillow and numpy and nothing else, and a guard that needs a new
dependency is a guard that fails on the runner instead of on the code. Every `run:` block is lifted by
its indentation and handed to bash -n, which is the same parser the runner uses.

  python3 tools/lint_workflows.py
"""
import glob
import os
import re
import subprocess
import sys
import tempfile

bad = 0
checked = 0
for path in sorted(glob.glob(os.path.join(".github", "workflows", "*.yml"))):
    lines = open(path, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(\||>)?\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        indent = len(m.group(1))
        style = m.group(2)
        inline = m.group(3).strip()
        if style:                                        # a block: take every deeper line
            block = []
            j = i + 1
            while j < len(lines):
                ln = lines[j]
                if ln.strip() and (len(ln) - len(ln.lstrip())) <= indent:
                    break
                block.append(ln)
                j += 1
            script = "\n".join(ln for ln in block)
            i = j
        else:
            script = inline
            i += 1
        if not script.strip():
            continue
        checked += 1
        tmp = os.path.join(tempfile.mkdtemp(prefix="wf-lint-"), "s.sh")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(script)
        r = subprocess.run(["bash", "-n", tmp], capture_output=True, text=True)
        if r.returncode != 0:
            bad += 1
            print("%s line %d: does not parse:\n%s" % (path, i, r.stderr.strip()[:300]))
print("WORKFLOW SHELL: %s (%d run block(s) checked)" % ("FAIL" if bad else "PASS", checked))
sys.exit(1 if bad else 0)
