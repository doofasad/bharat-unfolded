"""Export only fields the restricted dashboard needs. No credentials or source files."""
import json
from pathlib import Path
from datetime import datetime
from episode_state import STAGES, read

records = []
for e in read()['episodes']:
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
path = Path('dashboard/public/status.json')
path.write_text(json.dumps({'episodes':[p[1] for p in records]},ensure_ascii=False,indent=2)+'\n')
