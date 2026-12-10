#!/usr/bin/env python3
"""The review loop for Bharat Unfolded.

A script that passes the gates goes into review instead of straight to posting. The owner sees it
on the Notion queue page and can edit the text there. The window is five hours, same day: the draft
goes up by 12:00 IST and the deadline is 17:00 IST. If he says nothing, the deadline passes and the
item is approved automatically, so the queue stays first in, first out and nothing waits on him
forever. Anything that is not approval - an explicit hold, or an edit to the script - stops the
episode posting that day: it goes back to the queue for the revision and takes the next day's slot.
Nothing posts without either his approval or the deadline passing; gate() is the check the post run
makes, in code, before it builds anything.

States: review -> approved -> posted. HOLD (a file called content/HOLD in the repo) stops every
automatic approval, the same way it stops the daily build.

Usage:
  review_loop.py submit  <dir> [--deadline 17:00] [--hours 5] [--title T]
  review_loop.py gate    [<dir>]        exit 0 = post it (prints the dir), 2 = not approved yet,
                                        3 = held or HOLD set, 4 = nothing to post
  review_loop.py hold    <dir> [--note TEXT]   his answer was not approval: back to the queue
  review_loop.py list
  review_loop.py approve <dir> --by owner|auto [--note TEXT]
  review_loop.py auto    [--dry-run]
  review_loop.py next
  review_loop.py notify  <dir> [--page-id ID]   Notion comment plus a Telegram alert; exit 3 if the
                                                alert could not be sent
  review_loop.py ping    [--text T]             one test alert through the same path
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


def deadline_at(hhmm):
    """Today at HH:MM IST, or tomorrow when that time has already gone."""
    hh, mm = [int(x) for x in str(hhmm).split(":")]
    dl = now().replace(hour=hh, minute=mm, second=0)
    if dl <= now():
        dl = dl + timedelta(days=1)
    return dl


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
    dl = deadline_at(a.deadline) if a.deadline else now() + timedelta(hours=a.hours)
    e["review_deadline"] = iso(dl)
    e["approved_at"] = None
    e["approved_by"] = None
    e.pop("note", None)
    save(data)
    left = round((dl - now()).total_seconds() / 3600, 1)
    print(f"{e['dir']}: in review until {e['review_deadline']} ({left}h)")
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
    meta = os.path.join(e.get("dir", ""), "meta.json")
    if os.path.exists(meta):
        e["approved_mtime"] = os.path.getmtime(meta)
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
        if owner_edited_since_review(e):
            continue
        if e.get("no_alert"):
            print(f"skipped {e['dir']}: its alert never reached him, so the deadline default does not apply")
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
        e["note"] = f"no feedback by {iso(dl)}, approved on the five-hour default"
        print(f"{'would approve' if a.dry_run else 'approved'} {e['dir']} (deadline was {iso(dl)})")
    if not a.dry_run:
        save(data)
    return 0


def owner_edited_since_review(e):
    """An edit to the script on the page is an answer, and it is not approval: the words changed.
    After an explicit approval only a later edit counts, so approving the version he just edited
    still posts."""
    started = parse(e.get("review_started_at"))
    if not started:
        return False
    meta = os.path.join(e.get("dir", ""), "meta.json")
    if not os.path.exists(meta):
        return False
    try:
        with open(meta, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return False
    if not m.get("owner_edited"):
        return False
    edited = os.path.getmtime(meta)
    approved_mtime = e.get("approved_mtime")
    if e.get("status") == "approved" and approved_mtime is not None:
        return edited > float(approved_mtime) + 1
    return datetime.fromtimestamp(edited, IST) >= started


def cmd_gate(a):
    """The check the post run makes before it spends anything. Exit 0 means: build and post this
    episode. Anything else means nothing posts today, and the reason is printed."""
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); nothing posts")
        return 3
    data = load()
    if a.dir:
        row = find(data, a.dir)
        if row is None:
            print(f"no queue row for {a.dir}")
            return 4
        rows = [row]
    else:
        approved = [e for e in data["episodes"] if e.get("status") == "approved"]
        approved.sort(key=lambda e: parse(e.get("approved_at")) or now())
        if approved:
            rows = [approved[0]]
        else:
            waiting = [e for e in data["episodes"] if e.get("status") == "review" and not e.get("no_alert")]
            silent = [e for e in data["episodes"] if e.get("status") == "review" and e.get("no_alert")]
            if not waiting and silent:
                print(f"{silent[0]['dir']}: the alert never reached him ({silent[0].get('no_alert')}), so "
                      "the deadline default does not apply; it posts only if he approves it")
                return 2
            if not waiting:
                print("nothing approved and nothing in review: nothing posts today")
                return 4
            rows = sorted(waiting, key=lambda e: parse(e.get("review_deadline")) or now())[:1]
    e = rows[0]
    if e.get("status") == "posted":
        print(f"{e['dir']} is already posted")
        return 4
    if owner_edited_since_review(e):
        e["status"] = "ready"
        e["note"] = "held for revision: the script was edited on the page after the review began"
        e["held_at"] = iso(now())
        e.pop("review_deadline", None)
        save(data)
        print(f"{e['dir']}: the script was edited on the page and not approved since, so it is held, "
              "not posted")
        return 3
    if e.get("status") == "approved":
        print(e["dir"])
        return 0
    if e.get("status") == "review" and e.get("no_alert"):
        print(f"{e['dir']}: the alert never reached him ({e.get('no_alert')}), so the deadline default "
              "does not apply; it posts only if he approves it")
        return 2
    if e.get("status") == "review":
        dl = parse(e.get("review_deadline")) or now()
        if dl <= now():
            e["status"] = "approved"
            e["approved_at"] = iso(now())
            e["approved_by"] = "auto"
            e["note"] = f"no reply by {iso(dl)}, approved on the five-hour default"
            save(data)
            print(e["dir"])
            return 0
        print(f"{e['dir']} is in review until {iso(dl)}; not approved and the deadline has not passed")
        return 2
    print(f"{e['dir']} is {e.get('status')}; not approved")
    return 3


def cmd_hold(a):
    data = load()
    e = find(data, a.dir)
    if not e:
        print(f"no queue row for {a.dir}", file=sys.stderr)
        return 1
    if e.get("status") == "posted":
        print(f"{e['dir']} is already posted")
        return 0
    e["status"] = "ready"
    e["note"] = "held for revision: " + (a.note or "his answer was not approval")
    e["held_at"] = iso(now())
    e.pop("review_deadline", None)
    e.pop("approved_at", None)
    e.pop("approved_by", None)
    save(data)
    print(f"{e['dir']}: held for revision, back in the queue for the next slot")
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


CHAT_CACHE = os.environ.get("TELEGRAM_CHAT_PATH", "content/telegram.json")


def telegram_chat_id(tok):
    """The chat to alert: TELEGRAM_CHAT_ID if it is set, else the one found before, else the last chat
    that ever messaged the bot. Only the token has to be set by hand."""
    env = os.environ.get("TELEGRAM_CHAT_ID")
    if env:
        return str(env), "TELEGRAM_CHAT_ID"
    if os.path.exists(CHAT_CACHE):
        try:
            with open(CHAT_CACHE, encoding="utf-8") as f:
                cached = json.load(f).get("chat_id")
        except (OSError, ValueError):
            cached = None
        if cached:
            return str(cached), "the chat id saved in " + CHAT_CACHE
    try:
        with urllib.request.urlopen(
                f"https://api.telegram.org/bot{tok}/getUpdates?limit=100&allowed_updates=%5B%22message%22%5D",
                timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:200]
        return None, f"getUpdates returned HTTP {e.code}: {detail}"
    except Exception as e:
        return None, f"getUpdates failed: {e}"
    if not data.get("ok"):
        return None, f"getUpdates said: {data.get('description')}"
    for update in reversed(data.get("result") or []):
        chat = ((update.get("message") or update.get("edited_message") or {}).get("chat") or {})
        if chat.get("id"):
            who = chat.get("username") or chat.get("first_name") or chat.get("title") or "no name"
            try:
                os.makedirs(os.path.dirname(CHAT_CACHE) or ".", exist_ok=True)
                with open(CHAT_CACHE, "w", encoding="utf-8") as f:
                    json.dump({"chat_id": chat["id"], "who": who, "type": chat.get("type"),
                               "found_at": iso(now())}, f, ensure_ascii=False, indent=1)
                    f.write("\n")
            except OSError:
                pass
            return str(chat["id"]), f"getUpdates (chat {who}, {chat.get('type')})"
    return None, ("getUpdates has no message from anyone: send the bot any message once "
                  "(Telegram only keeps updates for 24 hours)")


def telegram(text, tok=None, chat=None):
    """Send one alert. Returns (ok, detail) and never hides why it failed."""
    tok = tok or os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        return False, "TELEGRAM_BOT_TOKEN is not set, so no alert can be sent"
    if not chat:
        chat, how = telegram_chat_id(tok)
        if not chat:
            if "HTTP 401" in how:
                return False, "the bot token was rejected by Telegram (" + how + ")"
            return False, "no chat to send to: " + how
    body = json.dumps({"chat_id": chat, "text": text[:4000], "disable_web_page_preview": False}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            got = json.load(r)
    except urllib.error.HTTPError as e:
        return False, f"sendMessage returned HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
    except Exception as e:
        return False, f"sendMessage failed: {e}"
    if not got.get("ok"):
        return False, f"sendMessage said: {got.get('description')}"
    msg = (got.get("result") or {}).get("message_id")
    return True, f"chat {chat}, message {msg}, sent at {iso(now())}"


QUEUE_PAGE_URL = os.environ.get(
    "NOTION_QUEUE_URL", "https://app.notion.com/p/Bharat-Unfolded-queue-4327b83d09cc8148bb96d39e11ecf932")


def episode_page_url(e):
    """The episode's own Notion page when it has one, else the queue page. A row that gains
    notion_url or notion_page_id gets the deeper link with no other change here."""
    url = str(e.get("notion_url") or "").strip()
    if url.startswith("http"):
        return url
    pid = str(e.get("notion_page_id") or "").replace("-", "").strip()
    if len(pid) == 32:
        return "https://app.notion.com/p/" + pid
    return QUEUE_PAGE_URL


def deadline_text(e):
    """The deadline the way a person says it, not as a raw timestamp."""
    dl = parse(e.get("review_deadline"))
    if not dl:
        return "the deadline"
    today = now().date()
    if dl.date() == today:
        return dl.strftime("%H:%M IST today")
    if dl.date() == today + timedelta(days=1):
        return dl.strftime("%H:%M IST tomorrow")
    return dl.strftime("%H:%M IST on %-d %b")


def cmd_notify(a):
    data = load()
    e = find(data, a.dir)
    if not e:
        print(f"no queue row for {a.dir}", file=sys.stderr)
        return 1
    page = a.page_id or os.environ.get("NOTION_PAGE_ID", "")
    title = e.get("title") or os.path.basename(e["dir"])
    left = hours_left(e)
    tail = (f'Reply "post it" to approve it for the 17:00 post. Any other reply holds it for tomorrow, '
            f"and your words go on the queue note.\n"
            f"No reply by {deadline_text(e)} and it posts on the five-hour default"
            + (f" ({left}h left)." if left else "."))
    url = episode_page_url(e)
    # the Notion comment is short: the script is already on that page
    text = f"Script ready for review: {title}\n{url}\n{tail}"
    # the Telegram alert carries the whole script, so he can read it and answer without opening Notion
    body = script_text(e)
    full = (f"Script ready for review: {title}\n\n{body}\n\n{url}\n{tail}" if body
            else f"Script ready for review: {title}\n\n(the script file is missing)\n\n{url}\n{tail}")
    sent = []
    if notion_comment(page, text):
        sent.append("notion")
    parts = split_message(full)
    ok, detail, ids = True, "", []
    for i, part in enumerate(parts, 1):
        one_ok, one_detail = telegram(part)
        if not one_ok:
            ok, detail = False, one_detail + (" (part %d of %d)" % (i, len(parts)) if len(parts) > 1 else "")
            break
        ids.append(one_detail)
    if ok:
        sent.append("telegram %d message(s): %s" % (len(parts), "; ".join(ids)))
    print("notified via " + (", ".join(sent) if sent else "nothing: no NOTION_API_KEY and no working Telegram"))
    if not ok:
        # Loud on purpose: a draft nobody is told about is the failure this window exists to avoid,
        # so the run goes red rather than reporting a quiet success. It also blocks the silent
        # auto-approval: he cannot be asked for an answer he was never told to give.
        e["no_alert"] = detail
        save(data)
        print("ALERT NOT SENT: " + detail, file=sys.stderr)
        print("The draft is on the page, but the deadline default will not approve it without an "
              "alert. It needs his explicit approval, or a working alert and a fresh deadline.")
        return 3
    e.pop("no_alert", None)
    save(data)
    return 0


TELEGRAM_LIMIT = 4000          # Telegram's own cap is 4096; leave room for the counter line


def split_message(text, limit=TELEGRAM_LIMIT):
    """One message, or as many as it takes. Nothing is ever cut off: a script that does not fit is
    continued in the next message."""
    if len(text) <= limit:
        return [text]
    parts, cur = [], ""
    for line in text.split("\n"):
        while len(line) > limit:
            if cur.strip():
                parts.append(cur.rstrip("\n"))
                cur = ""
            parts.append(line[:limit])
            line = line[limit:]
        if len(cur) + len(line) + 1 > limit:
            parts.append(cur.rstrip("\n"))
            cur = line + "\n"
        else:
            cur += line + "\n"
    if cur.strip():
        parts.append(cur.rstrip("\n"))
    return parts


def script_text(e):
    """The script as he will read it: numbered, so a reply can say 'line 3'."""
    path = os.path.join(e.get("dir", ""), "script.json")
    if not os.path.exists(path):
        return ""
    try:
        with open(path, encoding="utf-8") as f:
            lines = json.load(f)
    except (OSError, ValueError):
        return ""
    if not isinstance(lines, list) or not lines:
        return ""
    return "\n".join("%d. %s" % (i, str(l).strip()) for i, l in enumerate(lines, 1))


def cmd_ping(a):
    text = a.text or ("Bharat Unfolded test alert. If you can read this on your phone, the review "
                      "alert path works. Nothing was posted.")
    ok, detail = telegram(text)
    print(("sent: " + detail) if ok else ("ALERT NOT SENT: " + detail))
    return 0 if ok else 3


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit"); s.add_argument("dir"); s.add_argument("--hours", type=float, default=5); s.add_argument("--deadline"); s.add_argument("--title"); s.set_defaults(fn=cmd_submit)
    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("approve"); s.add_argument("dir"); s.add_argument("--by", default="owner"); s.add_argument("--note"); s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("auto"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_auto)
    s = sub.add_parser("gate"); s.add_argument("dir", nargs="?", default=""); s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("hold"); s.add_argument("dir"); s.add_argument("--note"); s.set_defaults(fn=cmd_hold)
    s = sub.add_parser("next"); s.set_defaults(fn=cmd_next)
    s = sub.add_parser("notify"); s.add_argument("dir"); s.add_argument("--page-id"); s.set_defaults(fn=cmd_notify)
    s = sub.add_parser("ping"); s.add_argument("--text"); s.set_defaults(fn=cmd_ping)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
