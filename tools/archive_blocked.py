#!/usr/bin/env python3
"""Archive the blocked backlog without deleting it or lowering a gate.

A blocked row is a decision: this subject cannot be built, and why. Archiving keeps every one of
those decisions in content/queue.json, with its own one-clause reason untouched, and adds three
fields that take it out of the live list:

  archived        the archive's name, e.g. "pre-pivot"
  archived_at     when it went in
  archive_reason  why the backlog moved

Nothing here can touch a posted or built row, and nothing here changes a status: an archived row
stays blocked, so the picker still refuses it, tools/episode_state.py propose still refuses to add
the same subject twice, and one line in the queue brings it back.

  python3 tools/archive_blocked.py --name pre-pivot --reason "..." [--until 2026-12-15] [--dry-run]
  python3 tools/archive_blocked.py --unarchive pre-pivot
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='pre-pivot')
    ap.add_argument('--reason', default='pre-pivot backlog, cleared from the live list')
    ap.add_argument('--until', default='', help='only rows blocked on or before this date (YYYY-MM-DD)')
    ap.add_argument('--unarchive', default='')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    q = episode_state.read()
    rows = q['episodes']
    if a.unarchive:
        picked = [e for e in rows if e.get('archived') == a.unarchive]
        for e in picked:
            e.pop('archived', None)
            e.pop('archived_at', None)
            e.pop('archive_reason', None)
        print('unarchived %d rows from %s' % (len(picked), a.unarchive))
    else:
        picked = [e for e in rows if e['status'] == 'blocked' and not e.get('archived')]
        if a.until:
            picked = [e for e in picked if str(e.get('blocked_at') or '')[:10] <= a.until]
        for e in picked:
            e['archived'] = a.name
            e['archived_at'] = episode_state.now()
            e['archive_reason'] = a.reason
        print('archived %d blocked rows as %s' % (len(picked), a.name))
    for e in picked:
        print('  %s | %s' % (e['dir'], (e.get('reason') or '')[:70]))
    blocked = [e for e in rows if e['status'] == 'blocked']
    live = [e for e in blocked if not e.get('archived')]
    print('blocked total %d, archived %d, still live %d' % (
        len(blocked), len(blocked) - len(live), len(live)))
    if a.dry_run or not picked:
        return 0
    episode_state.save(q)
    return 0


if __name__ == '__main__':
    sys.exit(main())
