"""Isolated state/phone bar proof; never sends, publishes, or mutates the production queue."""
import json
import os
import pathlib
import tempfile
from unittest.mock import patch

import episode_state as s
import timeline_notion as t

root = pathlib.Path.cwd()
q = json.loads((root / 'content/queue.json').read_text())
assert len({r['dir'] for r in q['episodes']}) == len(q['episodes'])
assert all(r['status'] in s.STATES for r in q['episodes'])
assert all(bool(r.get('reason')) == (r['status'] == 'blocked') for r in q['episodes'])
assert all(s.digest(r['dir']) == r['approved_script_sha256'] for r in q['episodes'] if s.eligible(r))
assert len([r for r in q['episodes'] if r['status'] == 'posted']) >= 5
with tempfile.TemporaryDirectory() as scratch, patch.dict(os.environ, {'QUEUE_PATH': scratch + '/queue.json'}):
    directory = 'episodes/fixture'
    row = {'dir': directory, 'title': 'Synthetic fixture', 'status': 'proposed', 'stages': {'proposed': s.now()}}
    pathlib.Path(os.environ['QUEUE_PATH']).write_text(json.dumps({'episodes':[row]}))
    try:
        os.chdir(scratch)
        pathlib.Path(directory).mkdir(parents=True)
        pathlib.Path(directory, 'script.json').write_text('["fixture"]')
        s.stage(directory, 'written'); s.stage(directory, 'reviewed'); s.stage(directory, 'voiced'); s.stage(directory, 'built')
        row = s.read()['episodes'][0]
        assert row['status'] == 'built' and s.eligible(row)
        assert row['approved_script_sha256'] == s.digest(directory)
        assert all(len(line) <= 39 for line in t.bar(row).splitlines())
        s.block(directory, 'Synthetic block')
        row = s.read()['episodes'][0]
        assert not s.eligible(row) and 'Synthetic block' in t.bar(row)
        with patch.object(s.sys, 'argv', ['', 'next-build']):
            assert s.cli() == 4
    finally:
        os.chdir(root)
# A run working from a stale copy must not revert another run's row. 13 Dec 2026: 48's block was
# reverted seven times by later "stage: written" commits that rewrote the whole file.
with tempfile.TemporaryDirectory() as merge_dir, patch.dict(os.environ, {'QUEUE_PATH': merge_dir + '/queue.json'}):
    merge_path = os.environ['QUEUE_PATH']
    pathlib.Path(merge_path).write_text(json.dumps({'episodes': [
        {'dir': 'episodes/a', 'status': 'proposed', 'stages': {}},
        {'dir': 'episodes/b', 'status': 'proposed', 'stages': {}}]}))
    stale = s.read()
    disk = json.loads(pathlib.Path(merge_path).read_text())
    disk['episodes'][1]['status'] = 'blocked'
    disk['episodes'][1]['reason'] = 'another run'
    pathlib.Path(merge_path).write_text(json.dumps(disk))
    stale['episodes'][0]['status'] = 'built'
    s.save(stale)
    after = json.loads(pathlib.Path(merge_path).read_text())
    assert after['episodes'][0]['status'] == 'built', 'this run lost its own change'
    assert after['episodes'][1]['status'] == 'blocked', 'this run reverted another run'

# upload_ledger.repair runs in 0-daily's guard job and writes the queue too. Same rule: a receipt it
# applies must not carry away another run's block, and a receipt must never be lost.
import upload_ledger
with tempfile.TemporaryDirectory() as receipt_dir, patch.dict(os.environ, {'QUEUE_PATH': receipt_dir + '/queue.json'}):
    receipt_path = os.environ['QUEUE_PATH']
    pathlib.Path(receipt_path).write_text(json.dumps({'episodes': [
        {'dir': 'episodes/a', 'status': 'proposed', 'stages': {}},
        {'dir': 'episodes/b', 'status': 'proposed', 'stages': {}}]}))
    real_read = s.read
    seen = {'n': 0}

    def read_then_other_run_writes():
        snapshot = real_read()
        if seen['n'] == 0:
            disk = json.loads(pathlib.Path(receipt_path).read_text())
            disk['episodes'][1]['status'] = 'blocked'
            disk['episodes'][1]['reason'] = 'another run'
            pathlib.Path(receipt_path).write_text(json.dumps(disk))
        seen['n'] += 1
        return snapshot

    upload_ledger.read = lambda: ('refs/heads/bharat-upload-ledger',
                                  {'episodes/a': {'video_id': 'abcdefghijk',
                                                  'uploaded_at': '2026-12-13T21:00:00+05:30'}})
    s.read = read_then_other_run_writes
    try:
        upload_ledger.repair()
    finally:
        s.read = real_read
    after_receipt = json.loads(pathlib.Path(receipt_path).read_text())
    assert after_receipt['episodes'][0]['status'] == 'posted', 'the receipt was not applied'
    assert after_receipt['episodes'][0]['video_url'] == 'https://youtu.be/abcdefghijk'
    assert after_receipt['episodes'][1]['status'] == 'blocked', 'the receipt write carried away another run'

print('PASS: state snapshots, approval bytes, transitions, reason preservation, compact six-stage progress bar')
