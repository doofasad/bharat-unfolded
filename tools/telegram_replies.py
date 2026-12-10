#!/usr/bin/env python3
"""Read his Telegram replies and decide the day's episode from them.

The rule, and nothing looser than it: a reply that is an explicit approval approves that episode.
Anything else that is not approval holds it, and his words go in the queue note. A message that is
ambiguous is a hold, never a post, because a wrong hold costs a day and a wrong post cannot be
undone.

Only messages that arrived after the draft went into review count, and only from the chat the alert
went to, so an old "haan" can never approve a new draft. Each update is read once: the offset is kept
in content/telegram_state.json.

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

IST = timezone(timedelta(hours=5, minutes=30))
QUEUE = os.environ.get("QUEUE_PATH", "content/queue.json")
HOLD = os.environ.get("HOLD_PATH", "content/HOLD")
STATE = os.environ.get("TELEGRAM_STATE_PATH", "content/telegram_state.json")
CHAT_CACHE = os.environ.get("TELEGRAM_CHAT_PATH", "content/telegram.json")

# The only words that approve an episode. Exact matches after tidying, nothing else.
APPROVE = ("post it", "approved", "haan", "haan post karo", "हाँ", "ok post")
WINDOW_START, WINDOW_END = 12, 17          # he reviews between 12:00 and 17:00 IST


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


def main():
    dry = "--dry-run" in sys.argv
    clock = now()
    if not (WINDOW_START <= clock.hour < WINDOW_END):
        print(f"{iso(clock)}: outside the review window ({WINDOW_START}:00-{WINDOW_END}:00 IST), nothing to read")
        return 0
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); replies are not read")
        return 0

    data = load(QUEUE, {"episodes": []})
    rows = [e for e in data.get("episodes", []) if e.get("status") == "review"]
    if not rows:
        print("no episode is in review: today's row is already decided, nothing to read")
        return 0
    rows.sort(key=lambda e: parse(e.get("review_started_at")) or clock)
    episode = rows[0]
    started = parse(episode.get("review_started_at")) or clock
    print(f"reading replies for {episode['dir']} (in review since {iso(started)})")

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
            print(f"ignored a message from chat {chat} (the alert goes to {want})")
            continue
        if not text.strip():
            print("ignored a message with no text")
            continue
        sent_at = datetime.fromtimestamp(stamp, IST) if isinstance(stamp, int) else None
        if sent_at and sent_at < started:
            print(f"ignored a message from {iso(sent_at)}, before this draft went into review")
            continue
        what = verdict(text)
        print(f"reply at {iso(sent_at) if sent_at else '?'}: {what.upper()} - {text.strip()[:120]!r}")
        if acted:
            print("already decided on an earlier message in this batch; this one is recorded only")
            break
        if dry:
            print(f"would {'approve' if what == 'approve' else 'hold'} {episode['dir']}")
            acted = what
            continue
        if what == "approve":
            episode["status"] = "approved"
            episode["approved_at"] = iso(now())
            episode["approved_by"] = "owner-telegram"
            episode["note"] = f"approved in Telegram at {iso(sent_at) if sent_at else iso(now())}: {text.strip()[:200]}"
            meta = os.path.join(episode.get("dir", ""), "meta.json")
            if os.path.exists(meta):
                episode["approved_mtime"] = os.path.getmtime(meta)
        else:
            episode["status"] = "ready"
            episode["note"] = f"held in Telegram at {iso(sent_at) if sent_at else iso(now())}: {text.strip()[:200]}"
            episode["held_at"] = iso(now())
            episode.pop("review_deadline", None)
            episode.pop("approved_at", None)
            episode.pop("approved_by", None)
        acted = what
    if acted and not dry:
        save(QUEUE, data)
        print(f"{episode['dir']}: {episode['status']}")
    state["offset"] = offset
    state["last_read_at"] = iso(now())
    if not dry:
        save(STATE, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
