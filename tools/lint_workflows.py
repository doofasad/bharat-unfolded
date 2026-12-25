"""Refuse a workflow whose shell does not parse.

On 25 Dec 2026 the 09:37 draft went red on a morning when it had nothing to draft: a REASON string in
the block-recording step was written as 'The writer\\'s title...' inside a YAML block, which bash reads
as an unterminated quote. The run had done nothing wrong up to that point and nothing after it could
run. A one-line quoting slip cost a red build and a morning of doubt.

This parses every run: block in every workflow with bash -n, which needs no network and no runner.

  python3 tools/lint_workflows.py
"""
import glob
import os
import subprocess
import sys
import tempfile

import yaml

bad = 0
checked = 0
for path in sorted(glob.glob(os.path.join(".github", "workflows", "*.yml"))):
    try:
        doc = yaml.safe_load(open(path, encoding="utf-8"))
    except Exception as e:                                   # a broken YAML is a broken workflow
        print("%s: not valid YAML (%s)" % (path, type(e).__name__))
        bad += 1
        continue
    for job in (doc.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            script = step.get("run")
            if not script:
                continue
            checked += 1
            tmp = os.path.join(tempfile.mkdtemp(prefix="wf-lint-"), "s.sh")
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(script)
            r = subprocess.run(["bash", "-n", tmp], capture_output=True, text=True)
            if r.returncode != 0:
                bad += 1
                print("%s: step %r does not parse:\n%s"
                      % (path, step.get("name") or "(unnamed)", r.stderr.strip()[:400]))
print("WORKFLOW SHELL: %s (%d run block(s) checked)" % ("FAIL" if bad else "PASS", checked))
sys.exit(1 if bad else 0)
