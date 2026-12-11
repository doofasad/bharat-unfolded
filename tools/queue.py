#!/usr/bin/env python3
"""Queue for the Bharat Unfolded daily automation.

content/queue.json is the one list the daily job reads. An episode folder holds
script.json, meta.json and scenes.json; the job fetches the photos, makes the
voice, renders, runs every gate and posts the result.

Status values
  approved he approved the script in review; this is the production queue, oldest approval first
  posted   already public, with the YouTube link recorded
  failed   a content gate rejected it after it was approved; needs a fix before it runs again

A row appears here only when he approves a script (tools/review_loop.py approve, or his Telegram
reply). Drafting a script does NOT queue it: it goes to content/review.json and waits for him.

Commands
  next                     print the folder of the next approved episode
  draft-next               draft the next unused topic seed; prints the folder, queues nothing
  mark-posted DIR [URL]    record a published episode (also stamps today's slot)
  mark-failed DIR [NOTE]   park an episode after a content gate rejected it
  add DIR TITLE            queue an episode
  status                   one line per episode
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# QUEUE_PATH and STATE_PATH exist so a test can never write the real queue: on 11 Dec 2026 a local
# test of the skip path marked a live episode skipped because this file ignored the variable the rest
# of the tools honour. If the variable names a file that is not there, this exits loudly instead of
# quietly falling back to production state.
QUEUE = os.environ.get("QUEUE_PATH") or os.path.join(ROOT, "content", "queue.json")
STATE = os.environ.get("STATE_PATH") or os.path.join(ROOT, "content", "state.json")
TOPICS = os.environ.get("TOPICS_PATH") or os.path.join(ROOT, "content", "topics")
if os.environ.get("QUEUE_PATH") and not os.path.exists(QUEUE):
    raise SystemExit("FAIL: QUEUE_PATH is set to %s but that file does not exist; refusing to touch "
                     "the real queue" % QUEUE)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
FILES = ("script.json", "meta.json", "scenes.json")


def load(path, fallback):
    if not os.path.exists(path):
        return fallback
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def today():
    return datetime.datetime.now(IST).strftime("%Y-%m-%d")


def find(queue, directory):
    for entry in queue["episodes"]:
        if entry["dir"].rstrip("/") == directory.rstrip("/"):
            return entry
    return None


def cmd_next(queue, state):
    if state.get("last_post_date") == today():
        print("today's slot is already used by %s" % state.get("last_dir", "an episode"), file=sys.stderr)
        return 3
    for entry in queue["episodes"]:
        if entry.get("status") != "approved":
            continue
        folder = os.path.join(ROOT, entry["dir"])
        missing = [f for f in FILES if not os.path.exists(os.path.join(folder, f))]
        if missing:
            print("skip %s: missing %s" % (entry["dir"], ", ".join(missing)), file=sys.stderr)
            continue
        print(entry["dir"])
        return 0
    print("no approved episode in the queue", file=sys.stderr)
    return 3


def cmd_draft_next():
    """Draft one script from the next unused seed. The folder goes to stdout, the writer's own output
    to stderr, so the caller can capture the one line it needs. Nothing is queued here: a new script
    waits in content/review.json until he approves it."""
    seeds = sorted(f for f in os.listdir(TOPICS) if f.endswith(".json")) if os.path.isdir(TOPICS) else []
    for name in seeds:
        path = os.path.join(TOPICS, name)
        seed = load(path, {})
        if seed.get("used"):
            continue
        print("drafting from %s" % path, file=sys.stderr)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "draft_episode.py"), path],
                           capture_output=True, text=True)
        sys.stderr.write(r.stdout or "")
        sys.stderr.write(r.stderr or "")
        if r.returncode != 0:
            return r.returncode
        m = re.search(r"^drafted (\S+) ", r.stdout or "", re.M)
        if not m:
            print("the writer reported success but named no folder", file=sys.stderr)
            return 1
        print(m.group(1))
        return 0
    print("no unused topic seed left in content/topics", file=sys.stderr)
    return 4


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    queue = load(QUEUE, {"episodes": []})
    state = load(STATE, {})

    if cmd == "next":
        return cmd_next(queue, state)

    if cmd == "draft-next":
        return cmd_draft_next()

    if cmd == "mark-posted":
        if len(sys.argv) < 3:
            print("usage: queue.py mark-posted DIR [URL]", file=sys.stderr)
            return 2
        directory = sys.argv[2]
        url = sys.argv[3] if len(sys.argv) > 3 else ""
        entry = find(queue, directory)
        if entry is None:
            entry = {"dir": directory, "title": "", "status": "ready"}
            queue["episodes"].append(entry)
        entry["status"] = "posted"
        entry["posted_at"] = datetime.datetime.now(IST).isoformat(timespec="seconds")
        entry["video_url"] = url or entry.get("video_url", "")
        state["last_post_date"] = today()
        state["last_dir"] = directory
        state["last_video_url"] = entry["video_url"]
        save(QUEUE, queue)
        save(STATE, state)
        print("posted: %s %s" % (directory, entry["video_url"]))
        return 0

    if cmd == "mark-failed":
        if len(sys.argv) < 3:
            print("usage: queue.py mark-failed DIR [NOTE]", file=sys.stderr)
            return 2
        entry = find(queue, sys.argv[2])
        if entry is None:
            print("not in the queue: %s" % sys.argv[2], file=sys.stderr)
            return 1
        entry["status"] = "failed"
        entry["note"] = sys.argv[3] if len(sys.argv) > 3 else ""
        entry["failed_at"] = datetime.datetime.now(IST).isoformat(timespec="seconds")
        save(QUEUE, queue)
        print("failed: %s %s" % (entry["dir"], entry.get("note", "")))
        return 0

    if cmd == "mark-skipped":
        # A skipped row is not approved any more: the day moves on to the next script and nothing
        # else is approved by this action.
        if len(sys.argv) < 3:
            print("usage: queue.py mark-skipped DIR [NOTE]", file=sys.stderr)
            return 2
        entry = find(queue, sys.argv[2])
        if entry is None:
            print("not in the queue: %s" % sys.argv[2], file=sys.stderr)
            return 1
        if entry.get("status") == "posted":
            print("already posted, not skipping: %s" % entry["dir"])
            return 1
        entry["status"] = "skipped"
        entry["note"] = sys.argv[3] if len(sys.argv) > 3 else "skipped from Telegram"
        entry["skipped_at"] = datetime.datetime.now(IST).isoformat(timespec="seconds")
        save(QUEUE, queue)
        print("skipped: %s" % entry["dir"])
        return 0

    if cmd == "add":
        if len(sys.argv) < 3:
            print("usage: queue.py add DIR [TITLE]", file=sys.stderr)
            return 2
        if find(queue, sys.argv[2]) is None:
            queue["episodes"].append({"dir": sys.argv[2], "title": sys.argv[3] if len(sys.argv) > 3 else "", "status": "ready"})
            save(QUEUE, queue)
        print("queued: %s" % sys.argv[2])
        return 0

    if cmd == "status":
        for entry in queue["episodes"]:
            print("%-9s %-28s %-12s %s" % (entry.get("status"), entry["dir"], entry.get("posted_at", ""), entry.get("video_url", "") or entry.get("note", "")))
        print("last post: %s %s" % (state.get("last_post_date", "-"), state.get("last_video_url", "")))
        approved = sum(1 for e in queue["episodes"] if e.get("status") == "approved")
        waiting = 0
        review = load(os.path.join(ROOT, "content", "review.json"), {"scripts": []})
        waiting = sum(1 for e in review.get("scripts", []) if e.get("status") == "pending")
        seeds = 0
        if os.path.isdir(TOPICS):
            seeds = sum(1 for f in os.listdir(TOPICS) if f.endswith(".json") and not load(os.path.join(TOPICS, f), {}).get("used"))
        print("approved and waiting to post: %d, scripts waiting for his approval: %d, unused topic seeds: %d"
              % (approved, waiting, seeds))
        return 0

    print("unknown command: %s" % cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
