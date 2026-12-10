#!/usr/bin/env python3
"""The review loop for Bharat Unfolded.

A script that passes the gates goes into review instead of straight to posting. The owner sees it
on the Notion queue page and can edit the text there (his words win). If he says nothing for
24 hours, the deadline passes and the item is approved automatically, oldest first, so the queue
stays first in, first out and nothing waits on him forever.

States: review -> approved -> posted. HOLD (a file called content/HOLD in the repo) stops every
automatic approval, the same way it stops the daily build.

Usage:
  review_loop.py submit  <dir> [--hours 24] [--title T]
  review_loop.py list
  review_loop.py approve <dir> --by owner|auto [--note TEXT]
  review_loop.py auto    [--dry-run]
  review_loop.py next
  review_loop.py notify  <dir> [--page-id ID]
"""
import argparse, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
QUEUE = os.environ.get("QUEUE_PATH", "content/queue.json")
HOLD = os.environ.get("HOLD_PATH", "content/HOLD")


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


def load():
    if not os.path.exists(QUEUE):
        return {"episodes": []}
    with open(QUEUE, encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("episodes", [])
    return data


def save(data):
    with open(QUEUE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def find(data, key):
    key = key.rstrip("/")
    for e in data["episodes"]:
        if e.get("dir", "").rstrip("/") == key or os.path.basename(e.get("dir", "")) == os.path.basename(key):
            return e
    return None


def hours_left(e):
    dl = parse(e.get("review_deadline"))
    if not dl:
        return None
    return round((dl - now()).total_seconds() / 3600, 1)


def cmd_submit(a):
    data = load()
    e = find(data, a.dir) or {}
    if e.get("status") == "posted":
        print(f"{e['dir']} is already posted; not putting it back in review")
        return 1
    if not e:
        e = {"dir": a.dir.rstrip("/")}
        data["episodes"].append(e)
    if a.title:
        e["title"] = a.title
    e["status"] = "review"
    e["review_started_at"] = iso(now())
    e["review_deadline"] = iso(now() + timedelta(hours=a.hours))
    e["approved_at"] = None
    e["approved_by"] = None
    e.pop("note", None)
    save(data)
    print(f"{e['dir']}: in review until {e['review_deadline']} ({a.hours}h)")
    return 0


def cmd_list(a):
    data = load()
    rows = [e for e in data["episodes"] if e.get("status") in ("review", "approved")]
    if not rows:
        print("nothing waiting: no scripts in review and none approved")
        return 0
    for e in rows:
        left = hours_left(e)
        if e["status"] == "review":
            when = f"{left}h left" if left is not None and left > 0 else "deadline passed, waiting for auto-approve"
        else:
            when = f"approved by {e.get('approved_by')} at {e.get('approved_at')}"
        print(f"{e['status']:9s} {os.path.basename(e['dir']):32s} {when}")
    return 0


def cmd_approve(a):
    data = load()
    e = find(data, a.dir)
    if not e:
        print(f"no queue row for {a.dir}", file=sys.stderr)
        return 1
    if e.get("status") == "posted":
        print(f"{e['dir']} is already posted")
        return 0
    e["status"] = "approved"
    e["approved_at"] = iso(now())
    e["approved_by"] = a.by
    if a.note:
        e["note"] = a.note
    save(data)
    print(f"{e['dir']}: approved by {a.by}")
    return 0


def cmd_auto(a):
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); nothing is approved automatically")
        return 0
    data = load()
    due = []
    for e in data["episodes"]:
        if e.get("status") != "review":
            continue
        dl = parse(e.get("review_deadline"))
        if dl and dl <= now():
            due.append((dl, e))
    due.sort(key=lambda x: x[0])          # oldest deadline first: first in, first out
    if not due:
        print("nothing past its review deadline")
        return 0
    for dl, e in due:
        e["status"] = "approved"
        e["approved_at"] = iso(now())
        e["approved_by"] = "auto"
        e["note"] = f"no feedback by {iso(dl)}, approved on the 24-hour default"
        print(f"{'would approve' if a.dry_run else 'approved'} {e['dir']} (deadline was {iso(dl)})")
    if not a.dry_run:
        save(data)
    return 0


def cmd_next(a):
    data = load()
    rows = [e for e in data["episodes"] if e.get("status") == "approved"]
    if not rows:
        print("")
        return 0
    rows.sort(key=lambda e: parse(e.get("approved_at")) or now())
    print(rows[0]["dir"])
    return 0


def notion_comment(page_id, text):
    key = os.environ.get("NOTION_API_KEY")
    if not key or not page_id:
        return None
    body = {"parent": {"page_id": page_id}, "rich_text": [{"type": "text", "text": {"content": text[:1900]}}]}
    req = urllib.request.Request("https://api.notion.com/v1/comments", data=json.dumps(body).encode(),
                                 method="POST", headers={"Authorization": f"Bearer {key}",
                                 "Notion-Version": "2022-06-28", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("id")


def telegram(text):
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return None
    body = json.dumps({"chat_id": chat, "text": text[:4000], "disable_web_page_preview": False}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("ok")


def cmd_notify(a):
    data = load()
    e = find(data, a.dir)
    if not e:
        print(f"no queue row for {a.dir}", file=sys.stderr)
        return 1
    page = a.page_id or os.environ.get("NOTION_PAGE_ID", "")
    title = e.get("title") or os.path.basename(e["dir"])
    left = hours_left(e)
    text = (f"Script ready for review: {title}\n"
            f"{e['dir']}\n"
            f"Edit the script text on this page if you want changes; your words are used as written. "
            f"No reply by {e.get('review_deadline', 'the deadline')} and it is approved automatically"
            + (f" ({left}h left)." if left else "."))
    sent = []
    if notion_comment(page, text):
        sent.append("notion")
    if telegram(text):
        sent.append("telegram")
    print("notified via " + (", ".join(sent) if sent else "nothing: no NOTION_API_KEY or TELEGRAM_BOT_TOKEN"))
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit"); s.add_argument("dir"); s.add_argument("--hours", type=float, default=24); s.add_argument("--title"); s.set_defaults(fn=cmd_submit)
    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("approve"); s.add_argument("dir"); s.add_argument("--by", default="owner"); s.add_argument("--note"); s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("auto"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_auto)
    s = sub.add_parser("next"); s.set_defaults(fn=cmd_next)
    s = sub.add_parser("notify"); s.add_argument("dir"); s.add_argument("--page-id"); s.set_defaults(fn=cmd_notify)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
