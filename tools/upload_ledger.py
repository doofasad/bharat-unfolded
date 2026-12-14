"""Independent, append-only upload evidence on refs/bharat/upload-ledger.

It was a branch until 15 Dec 2026. Every write is two commits, and a branch push triggers a Vercel
preview build of this repository, whose Vercel project root is the dashboard folder. The ledger's tree
holds one file, uploads.json, and no dashboard at all, so every ledger write produced a preview build
that could not succeed and two "deployment failed" emails to the owner. A ref outside refs/heads is
not a branch, so Vercel does not deploy it, and the ledger's job (append-only, push as the lock) is
unchanged: the same fetch, the same commit, the same non-fast-forward refusal.

The commit is made using Git plumbing, so it never captures the working tree or
queue. A non-fast-forward push cannot win the same claim twice. No credentials,
resumable session URLs or video bytes are stored in the ledger.
"""
import datetime as dt
import json
import os
import sys
import re
import subprocess
import urllib.parse
import urllib.request

REF = 'refs/bharat/upload-ledger'
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def now():
    return dt.datetime.now(IST).isoformat(timespec='seconds')


def git(*args, data=None, allow=(0,)):
    r = subprocess.run(['git', *args], input=data, text=True, capture_output=True, timeout=45)
    if r.returncode not in allow:
        raise RuntimeError('upload ledger: git %s failed (exit %d)' % (args[0], r.returncode))
    return r


def read():
    # Initialize only when the production ref is explicitly provisioned. A missing/deleted
    # ref or unavailable remote is an error, never an empty ledger.
    git('fetch', '--no-tags', 'origin', REF)
    tip = git('rev-parse', 'FETCH_HEAD').stdout.strip()
    records = json.loads(git('show', tip + ':uploads.json').stdout)
    if not isinstance(records, dict):
        raise RuntimeError('upload ledger has an invalid record')
    return tip, records


def save(tip, records):
    oid = git('hash-object', '-w', '--stdin', data=json.dumps(records, sort_keys=True)+'\n').stdout.strip()
    tree = git('mktree', data=f'100644 blob {oid}\tuploads.json\n').stdout.strip()
    commit = git('-c', 'user.name=Bharat upload ledger', '-c', 'user.email=actions@github.com',
                 'commit-tree', tree, '-p', tip, data='Record upload state\n').stdout.strip()
    # Never force. Losing an intent push is a hard stop, even if our request may have landed.
    git('push', 'origin', f'{commit}:{REF}')


def episode_key(episode):
    m = re.fullmatch(r'(?:\./)?(episodes/[0-9]+-[a-z0-9-]+)/?', episode)
    if not m:
        raise RuntimeError('invalid episode folder')
    return m[1]


def queue_check(episode, day):
    # Read current origin/main, not the dispatch SHA. A stale green run is not authority.
    git('fetch', '--no-tags', 'origin', 'refs/heads/main')
    q = json.loads(git('show', 'FETCH_HEAD:content/queue.json').stdout)
    for row in q['episodes']:
        if row.get('status') == 'posted' and (row.get('dir') == episode or
                                              str(row.get('posted_at', '')).startswith(day)):
            raise RuntimeError('the current remote queue already records this episode or day as posted')


def begin(episode):
    ep = episode_key(episode)
    tip, records = read()
    existing = records.get(ep)
    if existing:
        if existing.get('video_id'):
            return existing
        raise RuntimeError('upload outcome unknown for %s; reconcile in YouTube Studio before retrying' % ep)
    if any(not r.get('video_id') for r in records.values()):
        raise RuntimeError('an earlier upload intent is unresolved; reconcile before any new upload')
    at = now()
    if any(r['intent_at'][:10] == at[:10] or str(r.get('uploaded_at', ''))[:10] == at[:10]
           for r in records.values()):
        raise RuntimeError('the durable upload ledger already covers today')
    queue_check(ep, at[:10])
    records[ep] = {'intent_at': at, 'run_id': os.environ.get('GITHUB_RUN_ID', 'manual')}
    save(tip, records)
    print('Durable upload intent recorded for ' + ep, flush=True)
    return None


def record(episode, vid):
    if not isinstance(vid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
        raise RuntimeError('YouTube returned no valid video ID; intent stays unresolved')
    # Capture before any push, notification or queue write. A failed receipt push still
    # leaves the ID in the Actions log and the independent intent blocks all retries.
    print('YOUTUBE_UPLOAD_ID=' + vid, flush=True)
    ep = episode_key(episode)
    tip, records = read()
    row = records[ep]
    if row.get('video_id') not in (None, vid):
        raise RuntimeError('upload receipt already records a different ID')
    if not row.get('video_id'):
        row.update(video_id=vid, uploaded_at=now())
        save(tip, records)
    return row


def public_check(vid):
    url = 'https://youtu.be/' + vid
    probe = 'https://www.youtube.com/oembed?' + urllib.parse.urlencode({'url': url, 'format': 'json'})
    with urllib.request.urlopen(probe, timeout=15) as r:
        if json.load(r).get('type') != 'video':
            raise RuntimeError('YouTube did not confirm the recorded video ID')
    return url


def repair():
    """Apply remote receipts to the local queue, preserving the real upload timestamp."""
    from pathlib import Path
    _, records = read()
    # Read and write through episode_state, whose save() re-reads the queue at the moment of writing
    # and takes only the rows this repair changed. repair() runs in 0-daily's guard job, which every
    # post run passes through while other workflows are writing the queue: a whole-file write here
    # could drop another run's block, and in the worst case a posted_at, which means a duplicate
    # upload.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import episode_state
    q = episode_state.read()
    changed = False
    for ep, record in sorted(records.items(), key=lambda item: item[1].get('uploaded_at', '')):
        vid = record.get('video_id')
        if not vid:
            continue
        url = 'https://youtu.be/' + vid
        row = next((e for e in q['episodes'] if e['dir'] == ep), None)
        if row and row.get('status') == 'posted' and row.get('video_url') == url:
            continue
        if row is None or (row.get('status') == 'posted' and row.get('video_url') not in ('', url)):
            raise RuntimeError('queue conflicts with upload receipt for ' + ep)
        row.update(status='posted', posted_at=record['uploaded_at'], video_url=url)
        row.setdefault('stages', {})['posted'] = record['uploaded_at']
        row.pop('reason', None)
        row.pop('blocked_stage', None)
        changed = True
        print('Recovered confirmed upload from durable receipt: ' + ep + ' ' + url)
    if changed:
        episode_state.save(q)
    if any(not r.get('video_id') for r in records.values()):
        raise RuntimeError('upload outcome unknown; reconcile in YouTube Studio, no new upload attempted')


def check_video(episode):
    ep = episode_key(episode)
    _, records = read()
    row = records.get(ep) or {}
    if not row.get('video_id'):
        # Include pre-ledger uploads already recorded on main.
        git('fetch', '--no-tags', 'origin', 'refs/heads/main')
        q = json.loads(git('show', 'FETCH_HEAD:content/queue.json').stdout)
        prior = next((r for r in q['episodes'] if r.get('dir') == ep and r.get('status') == 'posted'), None)
        if prior:
            match = re.fullmatch(r'https://youtu\.be/([A-Za-z0-9_-]{11})', prior.get('video_url', ''))
            if not match:
                raise RuntimeError('queue says posted, but no verifiable video ID is recorded; do not upload again')
            row = {'video_id': match[1]}
    if row.get('video_id'):
        public_check(row['video_id'])
        print('exists=yes')
    elif ep in records:
        raise RuntimeError('an earlier upload may exist without a recorded ID; check YouTube Studio')
    else:
        raise RuntimeError('5b cannot verify an untracked prior outcome. Check YouTube Studio; use the daily workflow for a new upload.')


if __name__ == '__main__':
    import sys
    try:
        if sys.argv[1:] == ['repair']:
            repair()
        elif len(sys.argv) == 3 and sys.argv[1] == 'check-video':
            check_video(sys.argv[2])
        else:
            raise RuntimeError('usage: upload_ledger.py repair | check-video EPISODE')
    except Exception as exc:
        sys.exit('FAIL: ' + str(exc))
