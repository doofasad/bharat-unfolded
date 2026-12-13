"""Approved posting entry point. All uploads use the durable YouTube ledger.

A slug listed in content/post-hold.json does not post, whatever the run asks for. The hold is a
file in the repo rather than a flag in a run, because the reason a video is held usually arrives
after the run that built it has started: an outstanding owner question about its images cannot be
answered by editing a workflow that is already running. Remove the row and the next run posts.
"""
import json
import os
import sys

import post_youtube

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLD = os.path.join(ROOT, "content", "post-hold.json")


def held(episode):
    """The reason this episode's post is held, or None."""
    if not os.path.exists(HOLD):
        return None
    with open(HOLD, encoding="utf-8") as f:
        rows = json.load(f).get("episodes", {})
    slug = os.path.basename(str(episode).rstrip("/"))
    return rows.get(slug) or rows.get("episodes/" + slug)


if os.environ.get('CONFIRM_POST') != 'yes':
    sys.exit('FAIL: post gate not confirmed (CONFIRM_POST=yes)')

episode = sys.argv[1] if len(sys.argv) > 1 else ''
why = held(episode)
if why:
    sys.exit('HOLD: %s is not posted: %s (content/post-hold.json)' % (os.path.basename(episode), why))

try:
    sys.exit(post_youtube.main())
except Exception as exc:
    sys.exit('FAIL: ' + str(exc))
