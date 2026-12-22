#!/usr/bin/env python3
"""Re-run today's rules over the blocked rows, and unblock the ones that only failed a retired rule.

Two rules changed after most of the blocks were written:
  - share-alike photographs are used with credit since 15/18 Dec 2026 (licence_policy.reason returns
    None for CC BY-SA, and photo_supply.assess flags it as an obligation rather than a refusal);
  - the photograph minimum is one since 15 Dec 2026 ("relax on rights and accuracy bar by 50%").
So a row blocked on 11-14 Dec for "2 of 4 photographs fail the licence policy: CC BY-SA" is blocked by
a rule that no longer exists. Those are unblocked here. A row blocked because the subject itself has no
source, no change over time or no human stakes stays blocked, and this says which and why.

Nothing is deleted and no gate is relaxed: the assessment is photo_supply.assess, the same call the
compile gate makes.

  python3 tools/recheck_blocks.py [--dry-run]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_state as es
import photo_supply

# Only a block whose reason is one of these retired rules is reconsidered. Everything else is a
# decision about the subject or a real media fault, and it stands.
RETIRED = ("photographs fail the licence policy", "share-alike, which the build gate refuses",
           "needs at least 6 photographs")


def photos_for(slug):
    rows = photo_supply.sheet(slug)
    if rows:
        return rows
    meta = os.path.join('episodes', slug, 'meta.json')
    if os.path.exists(meta):
        try:
            return json.load(open(meta, encoding='utf-8')).get('photos') or []
        except (OSError, ValueError):
            return []
    return []


def main():
    dry = '--dry-run' in sys.argv
    q = es.read()
    blocked = [e for e in q['episodes'] if e['status'] == 'blocked']
    freed, kept = [], []
    for e in blocked:
        slug = os.path.basename(e['dir'])
        reason = (e.get('reason') or '')
        low = reason.lower()
        ok, problems, flags = photo_supply.assess(photos_for(slug))
        retired = any(k in low for k in RETIRED)
        if ok and retired:
            freed.append((e, reason, flags))
        else:
            why = ('; '.join(problems) if problems else
                   ('not a retired rule: ' if not retired else 'still fails: ') + reason[:70])
            kept.append((e, why))
    print('blocked %d, unblocked by today\'s rules %d, still blocked %d' % (len(blocked), len(freed), len(kept)))
    for e, reason, flags in freed:
        print('  FREE %-44s was: %s' % (os.path.basename(e['dir']), reason[:70]))
        for f in flags:
            print('       note: %s' % f[:100])
    for e, why in kept:
        print('  KEEP %-44s %s' % (os.path.basename(e['dir']), why[:80]))
    if dry or not freed:
        return 0
    for e, reason, _ in freed:
        e['status'] = 'proposed'
        e.pop('reason', None)
        e.pop('blocked_at', None)
        e.pop('blocked_stage', None)
        e.pop('archived', None)
        e.pop('archived_at', None)
        e.pop('archive_reason', None)
        e.setdefault('stages', {})['proposed'] = es.now()
        e['unblocked'] = 'the rule it failed was retired on 15-18 Dec 2026: ' + reason[:90]
        # Unblocked is not the same as back in the daily draft queue. The channel's intake moved to
        # the book register on 21 Dec 2026, so an old-slate subject is shelved: it is no longer
        # blocked by a rule that does not exist, and it is not drafted until the owner puts it back.
        e['shelved'] = 'retired slate: the intake is the book register since 21 Dec 2026'
    es.save(q)
    print('unblocked %d row(s) in the queue' % len(freed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
