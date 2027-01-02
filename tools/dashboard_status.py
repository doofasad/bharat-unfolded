"""Export only fields the restricted dashboard needs. No credentials or source files."""
import json
import re
from pathlib import Path
from datetime import datetime
from episode_state import STAGES, read

records = []
for e in read()['episodes']:
    # An archived row is a decision that still stands and a card the page no longer needs: the
    # pre-pivot backlog was cleared on 21 Dec 2026 by the owner's word. The row stays in the queue
    # with its one-clause reason, so nothing is lost and nothing can be re-proposed unnoticed; it
    # just stops crowding the list of what is live.
    if e.get('archived'):
        continue
    times = {stage: e.get('stages', {}).get(stage) for stage in STAGES}
    for value in times.values():
        if value:
            datetime.fromisoformat(value.replace('Z','+00:00'))
    out = {'slug':e['dir'].split('/')[-1], 'title':(e.get('title') or '').split('|')[0].strip(),
           'status':e['status'], 'stages':times}
    if e['status'] == 'blocked':
        out['reason'] = e['reason']
        out['blocked_stage'] = e.get('blocked_stage')
    activity = max([x for x in times.values() if x] + [e.get('blocked_at') or ''])
    records.append((activity,out))
records.sort(key=lambda p:p[0], reverse=True)

# The page reads a blocked row's stage and reason to draw the card, and it now trusts the data
# instead of papering over it: an episode marked blocked with no valid stage or no reason would
# render a card that says nothing true. Refuse to write such a record.
problems = []
for _, out in records:
    if out['status'] == 'blocked':
        if out.get('blocked_stage') not in STAGES:
            problems.append("%s: blocked with blocked_stage=%r" % (out['slug'], out.get('blocked_stage')))
        reason = (out.get('reason') or '').strip()
        if not reason:
            problems.append("%s: blocked with no reason" % out['slug'])
        elif reason.count('.') > 1 or len(reason) > 160:
            # A period between digits is part of a version or a figure, not the end of a clause:
            # 2 Jan 2027, "2026-12-24.1 and the current spec is 2026-12-31.1" was read as three
            # clauses and stopped status.json from being written at all.
            ends = len(re.findall(r'\.(?:\s|$)', reason))
            if ends > 1 or len(reason) > 160:
                problems.append("%s: blocked reason is not one clause (%r)" % (out['slug'], reason[:80]))
if problems:
    raise SystemExit("status.json not written, the queue does not satisfy the dashboard's contract:\n  "
                     + "\n  ".join(problems))
try:
    import credit_report as _cr
    _credits = _cr.summary()
except Exception:
    _credits = None
path = Path('dashboard/public/status.json')
path.write_text(json.dumps({'episodes':[p[1] for p in records], 'sarvam_credits': _credits},ensure_ascii=False,indent=2)+'\n')
