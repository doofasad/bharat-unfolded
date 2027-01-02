"""The episode state and six completed milestones live in content/queue.json."""
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licence_policy
import photo_supply
import refusals

STAGES = ('proposed', 'written', 'reviewed', 'voiced', 'built', 'posted')
STATES = {'proposed', 'built', 'posted', 'blocked'}
TRANSITIONS = {'idea': 'proposed', 'pending': 'proposed', 'ready': 'proposed',
               'approved': 'proposed', 'held': 'blocked', 'failed': 'blocked', 'skipped': 'blocked'}
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def now():
    return datetime.datetime.now(IST).isoformat(timespec='seconds')


def path():
    return Path(os.environ.get('QUEUE_PATH', 'content/queue.json'))


# The queue is written whole, by several runs that may hold a copy minutes old. A run that writes
# its own stale copy silently reverts whatever another run changed in between: on 13 Dec 2026 that
# was 48's block, reverted seven times in a row by later "stage: written" commits. The snapshot
# below is what read() handed out, so save() can tell which rows this process actually touched.
_SNAPSHOT = {'rows': None, 'path': None}


def read():
    q = json.loads(path().read_text(encoding='utf-8'))
    _SNAPSHOT['rows'] = {e['dir']: json.dumps(e, sort_keys=True) for e in q.get('episodes', [])}
    _SNAPSHOT['path'] = str(path())
    return q


def save(q):
    """Write the queue, merging only the rows this process changed.

    Every other row keeps whatever is on disk at the moment of writing, so a run working from a
    stale checkout can no longer revert another run's block, receipt or posted_at.
    """
    dest = path()
    fresh = None
    if _SNAPSHOT['rows'] is not None and _SNAPSHOT['path'] == str(dest):
        try:
            fresh = json.loads(dest.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            fresh = None
    if fresh is not None and isinstance(fresh.get('episodes'), list):
        before = _SNAPSHOT['rows']
        mine = {e['dir']: e for e in q.get('episodes', [])}

        def changed(row):
            return json.dumps(row, sort_keys=True) != before.get(row['dir'])

        merged, seen = [], set()
        for row in fresh['episodes']:
            keep = mine.get(row.get('dir'))
            merged.append(keep if keep is not None and changed(keep) else row)
            seen.add(row.get('dir'))
        for d, row in mine.items():
            if d not in seen and changed(row):
                merged.append(row)
        fresh['episodes'] = merged
        q = fresh
    temp = dest.with_suffix('.tmp')
    temp.write_text(json.dumps(q, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    temp.replace(dest)


def key(value):
    slug = str(value).removeprefix('episodes/').rstrip('/')
    if not re.fullmatch(r'[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*', slug):
        raise ValueError('invalid episode slug')
    return 'episodes/' + slug


def find(q, directory):
    return next((row for row in q['episodes'] if row['dir'] == key(directory)), None)


def post_hold(directory):
    """The reason this episode's post is held, or None. Same file tools/post.py refuses on."""
    path = Path('content/post-hold.json')
    if not path.is_file():
        return None
    try:
        rows = json.loads(path.read_text(encoding='utf-8')).get('episodes', {})
    except ValueError:
        return None
    slug = Path(directory).name
    return rows.get(slug) or rows.get('episodes/' + slug)


def digest(directory):
    return hashlib.sha256((Path(key(directory)) / 'script.json').read_bytes()).hexdigest()


def eligible(row):
    return row.get('status') in ('proposed', 'built') and bool(row.get('stages', {}).get('reviewed'))


def stage(directory, milestone):
    if milestone not in STAGES[:-1]:
        raise ValueError('invalid milestone; posted is set only by the upload receipt')
    q = read()
    e = find(q, directory)
    if not e or e['status'] in ('blocked', 'posted'):
        raise ValueError('episode missing, immutable, or blocked')
    marks = e.setdefault('stages', {})
    if milestone in ('voiced', 'built') and not marks.get('reviewed'):
        raise ValueError('episode has no completed review')
    if milestone in ('written', 'reviewed'):
        marks[milestone] = now()
    else:
        marks.setdefault(milestone, now())
    if milestone == 'reviewed':
        e['approved_script_sha256'] = digest(directory)
    if milestone == 'built':
        e['status'] = 'built'
    save(q)


def photo_problem(directory):
    """The first reason the frame gate would refuse one of this episode's photographs, or None.

    Same rule the gate applies, run at the pick so a refused episode costs nothing and the next
    candidate gets the slot.
    """
    import shot_rank
    scenes = Path(directory) / "scenes.json"
    if not scenes.is_file():
        return None
    try:
        plan = json.loads(scenes.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fixed = False
    for sc in plan:
        ph = sc.get("photo")
        if not ph:
            continue
        path = Path(directory) / "photos" / ph
        if not path.is_file():
            return "%s: photograph missing" % ph
        try:
            r = shot_rank.analyse(str(path))
        except Exception:                      # noqa: BLE001 - an unreadable photo is a refusal
            return "%s: photograph could not be read" % ph
        if not r.get("usable"):
            return "%s: %s" % (ph, "; ".join(r.get("why") or ["unusable"]))
        if r.get("crop") and not sc.get("crop"):
            # shot_rank has already worked out the crop that removes the paper edge, so record it
            # here rather than refusing the episode over a number nobody wrote down. On 22 Dec 2026
            # 13 of the 24 refused photographs in the repo were this exact case, and they sank three
            # of the four remaining episodes.
            sc["crop"] = r["crop"]
            fixed = True
    if fixed:
        try:
            (Path(directory) / "scenes.json").write_text(
                json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print("%s: recorded the crop shot_rank found for its photographs" % directory,
                  file=sys.stderr)
        except OSError as exc:
            return "could not record the crops: %s" % exc
    return None


def one_clause(reason, limit=150):
    """The one clause a blocked row keeps, safe for the dashboard's contract.

    dashboard_status.py refuses a reason that holds more than one sentence end or runs past its
    limit, and then status.json is not written at all: the row is blocked, the page is stale and the
    run goes red. On 2 Jan 2027 two reasons carrying dotted spec versions did exactly that. Every
    writer of a reason comes through here now, so a block cannot make the page unwritable again.
    """
    text = " ".join(str(reason or "").split()).strip(" .;:,")
    if not text:
        return "blocked"
    parts = re.split(r"(?<=[.!?])\s+", text)
    text = parts[0].strip(" .;:,")
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].strip(" .;:,")
    return text or "blocked"


def block(directory, reason, stage=None):
    q = read()
    e = find(q, directory)
    if not e or e['status'] == 'posted':
        raise ValueError('cannot block a missing or posted episode')
    e.update(status='blocked', reason=one_clause(reason), blocked_at=now())
    if stage in STAGES:
        e['blocked_stage'] = stage
    save(q)


def unblock(directory, note):
    """Lift a block on a row whose own reason for it has gone.

    A row blocked because its seed could not compile has to come back the moment the seed
    compiles again. Without this the compiler's re-propose call hits the block it is meant to
    lift, the row stays blocked for good, and the subject silently never returns.
    """
    q = read()
    e = find(q, directory)
    if not e or e['status'] != 'blocked':
        return False
    e['status'] = 'proposed'
    e['unblocked'] = ' '.join((note or '').split())
    for k in ('reason', 'blocked_at', 'blocked_stage'):
        e.pop(k, None)
    save(q)
    return True


def cli():
    args = sys.argv[1:]
    cmd = args[0]
    q = read()
    if cmd == 'stage':
        stage(args[1], args[2])
    elif cmd == 'block':
        block(args[1], args[2], args[3] if len(args) > 3 else None)
    elif cmd == 'next-draft':
        # A shelved row is not blocked and not in the intake: it stays in the queue with its reason,
        # and the daily draft does not pick it up until someone puts it back.
        # A shell is a queue row with nothing behind it - no seed file, no topic file, no script.
        # It is not a candidate and the picker must not see it: on 27 Dec 2026 a dispatch over eight
        # shells picked nothing at all and the run still looked as if it had supply to choose from.
        rows = [e for e in q['episodes'] if e['status'] == 'proposed'
                and not e.get('stages', {}).get('reviewed') and not e.get('shelved')
                and not e.get('shell')]
        named = len(args) > 1
        # The trend input (owner's mandate, 26 Dec 2026): a subject of ours that is spiking in Google
        # Trends India this week moves above one nobody is searching for. It is a reorder and nothing
        # else - every gate below still runs, and a parked or topic-less row is still skipped.
        if not named:
            try:
                import trends
                rows = trends.order(rows)
            except Exception as exc:
                print('trend input skipped: %s' % type(exc).__name__, file=sys.stderr)
        if named:
            rows = [e for e in rows if e['dir'] == key(args[1])]
        skipped = []
        for e in rows:
            if not (Path('content/topics') / (Path(e['dir']).name + '.json')).is_file():
                continue
            slug = Path(e['dir']).name
            # A subject parked by tools/refusals.py has been refused three times by the writer, or
            # once by its own seed. Drafting it again buys the same refusal and spends a Gemini call
            # to get it. Naming one explicitly (a manual dispatch) overrides the park: that is a
            # person asking for this subject, not a cron working down a list.
            if not named and refusals.is_parked(slug):
                skipped.append('%s: parked after %d refusal(s)' % (e['dir'], refusals.attempts(slug)))
                continue
            if skipped:
                note = '\n'.join('Skipped: ' + s for s in skipped)
                print(note, file=sys.stderr)
                summary = os.environ.get('GITHUB_STEP_SUMMARY')
                if summary:
                    with open(summary, 'a', encoding='utf-8') as fh:
                        fh.write('\n' + note + '\n')
            print(e['dir'])
            return 0
        if skipped:
            note = '\n'.join('Skipped: ' + s for s in skipped)
            print(note, file=sys.stderr)
            summary = os.environ.get('GITHUB_STEP_SUMMARY')
            if summary:
                with open(summary, 'a', encoding='utf-8') as fh:
                    fh.write('\n' + note + '\n')
        return 4
    elif cmd == 'assert-build':
        e = find(q, args[1])
        if not e or not eligible(e) or digest(e['dir']) != e.get('approved_script_sha256'):
            raise ValueError('current script is not eligible to publish')
    elif cmd == 'next-build':
        rows = [e for e in q['episodes'] if eligible(e)]
        rows.sort(key=lambda e: e['stages']['reviewed'])
        # content/next-episode pins the next build to one slug, for the times a particular episode
        # has to go out tonight rather than whichever is oldest. It only reorders the pick: every
        # gate still runs, and a pinned row that is not eligible, clean, unheld or SHA-matching is
        # ignored rather than forced.
        pin = Path('content/next-episode')
        if pin.is_file():
            wanted = pin.read_text(encoding='utf-8').strip()
            if wanted:
                rows.sort(key=lambda e: 0 if e['dir'] == key(wanted) else 1)

        if len(args) > 1:
            rows = [e for e in rows if e['dir'] == key(args[1])]
        refused = []
        for e in rows:
            try:
                match = digest(e['dir']) == e.get('approved_script_sha256')
            except OSError:
                match = False
            if not match:
                # A block needs a stage: dashboard_status.py refuses to publish a blocked row
                # without one, and the first such block used to break persist_git.sh instead.
                block(e['dir'], 'Current script bytes do not match their completed review', 'reviewed')
                continue
            # The licence check runs here, before any voice is bought. The stock an episode
            # already carries is what Gate 4 refuses, and that refusal used to arrive after the
            # spend (12 Tehri Dam, 13 Dec 2026). A refused episode is blocked with its own reason
            # rather than skipped quietly, and the next candidate is tried.
            held = post_hold(e['dir'])
            # A manual build-only dispatch (post=no, force=yes) may build a held episode: the hold
            # is about publishing, and reviewing a rebuild is how a hold gets lifted. Scheduled
            # runs never set this, so nothing that could post gains a way around a hold.
            if held and os.environ.get("ALLOW_HELD") == "1":
                print('%s: post held (%s), building anyway for review' % (e['dir'], held), file=sys.stderr)
                held = None
            if held:
                # A post hold is a decision about this episode's images or its owner's answer, so
                # building it would spend a voice and a render to arrive at a refused post.
                refused.append('%s: post held (%s)' % (e['dir'], held))
                continue
            dirty = licence_policy.block_reason(e['dir'])
            if dirty:
                block(e['dir'], dirty, 'voiced')
                refused.append('%s: %s' % (e['dir'], dirty))
                continue
            # A photograph the frame gate would refuse is refused here, before a voice is bought and
            # a render spent. On 22 Dec 2026 four of the four remaining candidates carried photos the
            # gate rejects (too small, a border on an edge, a visible paper edge with no crop), and
            # every one of them would have been discovered only at Gate 4, after the spend, with the
            # day's post lost if it happened at the last fire. The pick walks past them instead.
            ugly = photo_problem(e['dir'])
            if ugly:
                block(e['dir'], ugly, 'voiced')
                refused.append('%s: %s' % (e['dir'], ugly))
                continue
            if refused:
                note = '\n'.join('Refused before voice: ' + r for r in refused)
                print(note, file=sys.stderr)
                summary = os.environ.get('GITHUB_STEP_SUMMARY')
                if summary:
                    with open(summary, 'a', encoding='utf-8') as fh:
                        fh.write('\n' + note + '\n')
            print(e['dir'])
            return 0
        if refused:
            note = '\n'.join('Refused before voice: ' + r for r in refused)
            print(note, file=sys.stderr)
            summary = os.environ.get('GITHUB_STEP_SUMMARY')
            if summary:
                with open(summary, 'a', encoding='utf-8') as fh:
                    fh.write('\n' + note + '\n')
        return 4
    elif cmd == 'propose':
        if find(q, args[1]):
            raise ValueError('episode already in queue')
        # A story arrives with the photographs to build it, or it does not arrive. 26 proposed rows
        # that can never compile is what the old rule produced.
        _ok, _problems = photo_supply.clears(key(args[1]).split('/')[-1])
        if not _ok:
            raise ValueError('not proposed, its photograph set cannot build: ' + '; '.join(_problems))
        q['episodes'].append({'dir': key(args[1]), 'title': args[2], 'status': 'proposed',
                              'stages': {'proposed': now()}})
        save(q)
    else:
        return 2
    return 0


if __name__ == '__main__':
    try:
        sys.exit(cli())
    except (ValueError, OSError, IndexError) as e:
        sys.exit(str(e))
