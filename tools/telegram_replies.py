#!/usr/bin/env python3
"""Read his Telegram replies and decide the day's episode from them.

The rule, and nothing looser than it: a reply that is an explicit approval approves that script, and
approving it is the only way it enters the production queue. Anything else that is not approval holds
it, and his words stay with the script. A message that is ambiguous is a hold, never a post, because
a wrong hold costs a day and a wrong post cannot be undone.

Several scripts can be waiting at once (content/review.json), and none of them expires: approval is
not tied to a slot. A reply that names one (by its slug words, for example "atal" or "tunnel") decides
that one; a reply that names none applies to the oldest, which is the order they were sent to him. Only messages that arrived after that script went into review count,
and only from the chat the alerts go to, so an old "haan" can never approve a new script. Each
update is read once: the offset is kept in content/telegram_state.json.

Usage:
  telegram_replies.py            read new replies and act
  telegram_replies.py --dry-run  say what it would do, change nothing
Env: TELEGRAM_BOT_TOKEN (required), TELEGRAM_CHAT_ID optional, TELEGRAM_CHAT_PATH optional
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_loop as rl          # the queue admission rule lives in one place, not two

IST = timezone(timedelta(hours=5, minutes=30))
QUEUE = os.environ.get("QUEUE_PATH", "content/queue.json")
REVIEW = os.environ.get("REVIEW_PATH", "content/review.json")
HOLD = os.environ.get("HOLD_PATH", "content/HOLD")
STATE = os.environ.get("TELEGRAM_STATE_PATH", "content/telegram_state.json")
CHAT_CACHE = os.environ.get("TELEGRAM_CHAT_PATH", "content/telegram.json")

# The only words that approve an episode. Exact matches after tidying, nothing else.
APPROVE = ("post it", "approved", "haan", "haan post karo", "हाँ", "ok post")
# He approves whenever a script reaches him, so replies are read all day. The workflow only runs
# between 08:00 and midnight IST, which is when he is awake to send them.


def now():
    return datetime.now(IST).replace(microsecond=0)


def iso(dt):
    return dt.isoformat()


def parse(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def load(path, fallback):
    if not os.path.exists(path):
        return fallback
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return fallback


def save(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def tidy(text):
    t = str(text or "").strip().lower()
    t = re.sub(r"[।.,!?\"'`]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def verdict(text):
    """approve, or hold. Nothing in between: an unclear message is a hold."""
    return "approve" if tidy(text) in APPROVE else "hold"


def drop_from_queue(directory):
    """A script that is not approved is not in the production queue."""
    if not directory:
        return
    q = rl.load_queue()
    keep = [e for e in q["episodes"] if not rl.same(e, directory) or e.get("status") == "posted"]
    if len(keep) != len(q["episodes"]):
        q["episodes"] = keep
        rl.save_queue(q)


def chat_id():
    env = os.environ.get("TELEGRAM_CHAT_ID")
    if env:
        return str(env)
    cached = load(CHAT_CACHE, {}).get("chat_id")
    return str(cached) if cached else None


def updates(tok, offset):
    url = f"https://api.telegram.org/bot{tok}/getUpdates?limit=100&timeout=0"
    if offset:
        url += f"&offset={offset}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        return None, f"getUpdates returned HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
    except Exception as e:
        return None, f"getUpdates failed: {e}"
    if not data.get("ok"):
        return None, f"getUpdates said: {data.get('description')}"
    return data.get("result") or [], ""


def names_in(text, row):
    """The slug words of an episode that the message actually mentions."""
    words = [w for w in re.split(r"[-_/ ]+", os.path.basename(row.get("dir", "")).lower())
             if len(w) > 2 or w.isdigit()]
    said = tidy(text)
    return [w for w in words if w in said]


def main():
    dry = "--dry-run" in sys.argv
    clock = now()
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); replies are not read")
        return 0

    data = load(REVIEW, {"scripts": []})
    rows = [e for e in data.get("scripts", []) if e.get("status") == "pending"]
    if not rows:
        print("no script is waiting for his approval: nothing to decide, nothing to read")
        return 0
    rows.sort(key=lambda e: parse(e.get("submitted_at") or e.get("review_started_at")) or clock)
    print("in review: " + ", ".join(e.get("dir", "?") for e in rows))

    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        print("TELEGRAM_BOT_TOKEN is not set, so no reply can be read", file=sys.stderr)
        return 3
    want = chat_id()
    if not want:
        print("no chat id known yet: the alert has not been sent from this repo", file=sys.stderr)
        return 3

    state = load(STATE, {})
    offset = state.get("offset")
    got, err = updates(tok, offset)
    if got is None:
        print(err, file=sys.stderr)
        return 3
    if not got:
        print("no new messages")
        return 0

    acted = None
    for update in got:
        offset = max(offset or 0, int(update.get("update_id", 0)) + 1)
        msg = update.get("message") or update.get("edited_message") or {}
        chat = str((msg.get("chat") or {}).get("id", ""))
        text = msg.get("text") or msg.get("caption") or ""
        stamp = msg.get("date")
        if chat != want:
            print(f"ignored a message from chat {chat} (the alerts go to {want})")
            continue
        if not text.strip():
            print("ignored a message with no text")
            continue
        sent_at = datetime.fromtimestamp(stamp, IST) if isinstance(stamp, int) else None

        # which script is he talking about
        target = rows[0]
        if len(rows) > 1:
            named = [e for e in rows if names_in(text, e)]
            if named:
                target = named[0]
                print(f"{len(rows)} scripts in review; the reply names {target.get('dir')}")
            else:
                print(f"{len(rows)} scripts in review; the reply does not name one, so it applies to "
                      f"the oldest, {target.get('dir')}")

        started = parse(target.get("review_started_at")) or clock
        if sent_at and sent_at < started:
            print(f"ignored a message from {iso(sent_at)}, before {target.get('dir')} went into review")
            continue
        # The name he used to pick the script is removed before the approval words are matched, so
        # "atal post it" approves the Atal script while the approval phrase itself stays exact.
        said = tidy(text)
        for w in names_in(text, target):
            said = re.sub(r"(?<![^\s])%s(?![^\s])" % re.escape(w), " ", said)
        said = re.sub(r"\s+", " ", said).strip()
        what = verdict(said)
        print(f"reply at {iso(sent_at) if sent_at else '?'}: {what.upper()} -> {target.get('dir')} - "
              f"{text.strip()[:120]!r}")
        if acted:
            print("already decided on an earlier message in this batch; this one is recorded only")
            break
        if dry:
            print(f"would {'approve' if what == 'approve' else 'hold'} {target.get('dir')}")
            acted = what
            continue
        words = f"in Telegram at {iso(sent_at) if sent_at else iso(now())}: {text.strip()[:200]}"
        if what == "approve":
            target["status"] = "approved"
            target["approved_at"] = iso(now())
            target["approved_by"] = "owner-telegram"
            target["note"] = "approved " + words
            for k in ("held_at", "review_deadline"):
                target.pop(k, None)
            # the one place a script joins the production queue: his approval
            rl.admit(target, "owner-telegram")
            print(f"approved and queued: {target.get('dir')}")
        else:
            target["status"] = "held"
            target["note"] = "held " + words
            target["held_at"] = iso(now())
            target.pop("review_deadline", None)
            target.pop("approved_at", None)
            target.pop("approved_by", None)
            drop_from_queue(target.get("dir", ""))
            print(f"held, not queued: {target.get('dir')}")
        acted = what
    if acted and not dry:
        save(REVIEW, data)
    state["offset"] = offset
    state["last_read_at"] = iso(now())
    if not dry:
        save(STATE, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
