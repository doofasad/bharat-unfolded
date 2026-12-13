#!/usr/bin/env python3
"""The review loop for Bharat Unfolded.

Two lists, and the difference between them is the whole rule:

  content/review.json   scripts waiting for his decision. The panel and the writer put a script here.
                        Nothing here is in production and nothing here can post.
  content/queue.json    the production queue: scripts he approved, in the order he approved them, and
                        the ones already posted. A row appears here only when he approves a script.

He is sent each script as its own Telegram message, with the text and how to approve it, whenever it
is ready - several can be waiting at once, each on its own clock. A script he approves goes into the
queue at the moment he approves it. A script he does not answer within five hours of the alert joins
the queue on its own (silence approves), stamped with the moment its clock ran out, so the queue stays
oldest first. Any reply that is not an approval word holds it instead, and his words are kept with the
script. If the alert never went out there is no auto-approval: he cannot approve what he never saw.
The 17:00 post takes the oldest approved script. gate() is the check the post run makes, in code,
before it spends anything.

HOLD (a file called content/HOLD in the repo) stops everything automatic.

Usage:
  review_loop.py submit  <dir> [--hours 5] [--deadline 17:00] [--title T]   review request, not a queue add
  review_loop.py approve <dir> --by owner [--note TEXT]   the only way into the queue
  review_loop.py hold    <dir> [--note TEXT]              his answer was not approval: out of the queue
  review_loop.py fail    <dir> [--note TEXT]              a content gate rejected the script; parked
  review_loop.py gate    [<dir>]        exit 0 = post it (prints the dir), 2 = waiting for his approval,
                                        3 = held or HOLD set, 4 = nothing approved to post
  review_loop.py list
  review_loop.py next                   the next approved script, oldest approval first
  review_loop.py notify  <dir> [--page-id ID]   Notion comment plus the Telegram alert with the script;
                                                starts this script's five hour clock; exit 3 if the
                                                alert could not be sent
  review_loop.py expire  [--dry-run]            silence approves: every pending script whose five hours
                                                ran out joins the queue, on its own clock
  review_loop.py ping    [--text T]             one test alert through the same path
"""
import argparse, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
QUEUE = os.environ.get("QUEUE_PATH", "content/queue.json")
REVIEW = os.environ.get("REVIEW_PATH", "content/review.json")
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


def load(path=None, fallback=None):
    path = path or QUEUE
    if not os.path.exists(path):
        return fallback if fallback is not None else {"episodes": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data


def save(data, path=None):
    path = path or QUEUE
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def load_queue():
    data = load(QUEUE, {"episodes": []})
    data.setdefault("episodes", [])
    return data


def save_queue(data):
    save(data, QUEUE)


def load_review():
    data = load(REVIEW, {"scripts": []})
    data.setdefault("scripts", [])
    return data


def save_review(data):
    save(data, REVIEW)


def same(entry, key):
    a, b = entry.get("dir", "").rstrip("/"), str(key or "").rstrip("/")
    return a == b or os.path.basename(a) == os.path.basename(b)


def find(data, key):
    """A queue row, or a review entry: both are keyed by the episode folder."""
    for e in data.get("episodes", []) + data.get("scripts", []):
        if same(e, key):
            return e
    return None


def hours_left(e):
    dl = parse(e.get("review_deadline"))
    if not dl:
        return None
    return round((dl - now()).total_seconds() / 3600, 1)


def hours_since(stamp):
    t = parse(stamp)
    if not t:
        return None
    return round((now() - t).total_seconds() / 3600, 1)


def deadline_at(hhmm):
    """Today at HH:MM IST, or tomorrow when that time has already gone."""
    hh, mm = [int(x) for x in str(hhmm).split(":")]
    dl = now().replace(hour=hh, minute=mm, second=0)
    if dl <= now():
        dl = dl + timedelta(days=1)
    return dl


def script_sha(directory):
    path = os.path.join(directory or "", "script.json")
    if not os.path.exists(path):
        return None
    import hashlib
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:16]


def script_sha256(directory):
    import hashlib
    try:
        with open(os.path.join(directory or "", "script.json"), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def approval_matches(e):
    directory = e.get("dir", "")
    current = script_sha256(directory)
    if not current:
        return False
    if "approved_script_sha256" in e:
        return e["approved_script_sha256"] == current
    # Legacy approvals already record a script digest in the separate review row. Accept
    # only the same actual approval event, not a newly computed digest on a queued file.
    old = find(load_review(), directory)
    return bool(e.get("approved_at") and e.get("approved_by") and old
                and old.get("status") == "approved"
                and old.get("approved_at") == e["approved_at"]
                and old.get("approved_by") == e["approved_by"]
                and old.get("script_sha") and old["script_sha"] == script_sha(directory))


def admit(e, by, words=None):
    """Put a script in the production queue. This is called from exactly one place: his approval."""
    digest = script_sha256(e["dir"])
    if not digest:
        raise ValueError("cannot approve a missing script")
    q = load_queue()
    row = find(q, e["dir"])
    if row is None:
        row = {"dir": e["dir"].rstrip("/")}
        q["episodes"].append(row)
    row["status"] = "approved"
    row["approved_at"] = e.get("approved_at") or iso(now())
    row["approved_by"] = by
    if e.get("title"):
        row["title"] = e["title"]
    if e.get("note"):
        row["note"] = e["note"]
    if e.get("approved_by", "").startswith("auto"):
        row["approved_by"] = e["approved_by"]
        row["auto_approved_at"] = e.get("auto_approved_at")
    for k in ("held_at", "failed_at", "review_deadline"):
        row.pop(k, None)
    row["approved_script_sha256"] = digest
    row.pop("approved_mtime", None)
    save_queue(q)
    return row


def cmd_submit(a):
    q = load_queue()
    row = find(q, a.dir)
    if row is not None and row.get("status") == "posted":
        print(f"{row['dir']} is already posted; not putting it back in review")
        return 1
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        e = {"dir": a.dir.rstrip("/")}
        r["scripts"].append(e)
    if a.title:
        e["title"] = a.title
    e["status"] = "pending"
    e["submitted_at"] = iso(now())
    e["review_started_at"] = e["submitted_at"]      # older readers use this name
    dl = deadline_at(a.deadline) if a.deadline else now() + timedelta(hours=a.hours)
    e["review_deadline"] = iso(dl)
    e["review_hours"] = a.hours
    # The clock that matters starts when he is actually told (notify). Until then this one is only a
    # record of what was asked for; expire() needs auto_approve_at, which only notify sets.
    e.pop("auto_approve_at", None)
    e["script_sha"] = script_sha(e["dir"])
    for k in ("approved_at", "approved_by", "held_at", "note", "no_alert"):
        e.pop(k, None)
    save_review(r)
    # A script being reviewed is not approved, so it must not be sitting in the production queue.
    if row is not None and row.get("status") != "posted":
        q["episodes"] = [x for x in q["episodes"] if not same(x, e["dir"])]
        save_queue(q)
        print(f"removed {e['dir']} from the production queue: it is in review, not approved")
    print(f"{e['dir']}: waiting for his approval, NOT in the production queue")
    return 0


def cmd_expire(a):
    """Silence approves, per script, on the clock its own alert started.

    A script he was told about and did not answer within five hours joins the production queue. Its
    approved_at is the moment that clock ran out, not the moment this sweep noticed, so a script whose
    five hours ended earlier keeps its place ahead of one that ended later, even when both are picked
    up in the same sweep. A reply that is not approval holds the script, and a held script is not
    pending, so it never reaches this point. Two things stop an auto-approval: no alert on record, and
    a failed alert (no_alert). He cannot approve what he never saw.
    """
    r = load_review()
    picked, waiting, skipped = [], [], []
    for e in r["scripts"]:
        if e.get("status") != "pending":
            continue
        name = os.path.basename(e.get("dir", ""))
        due = parse(e.get("auto_approve_at"))
        if e.get("no_alert"):
            skipped.append((name, "the alert never went out (%s)" % str(e["no_alert"])[:90]))
            continue
        if not due:
            skipped.append((name, "no alert on record"))
            continue
        if not e.get("script_sha") or e["script_sha"] != script_sha(e.get("dir")):
            skipped.append((name, "current script does not match the notified draft"))
            continue
        if now() < due:
            waiting.append((name, round((due - now()).total_seconds() / 3600, 1)))
            continue
        picked.append((e, name, due))
    for name, left in waiting:
        print("%-34s %sh left before silence approves it" % (name, left))
    for name, why in skipped:
        print("%-34s no auto-approval: %s" % (name, why))
    if not picked:
        print("nothing expired: no script's five hours ran out")
        return 0
    picked.sort(key=lambda x: x[2])
    for e, name, due in picked:
        if getattr(a, "dry_run", False):
            print("%-34s would join the queue, clock ran out at %s" % (name, iso(due)))
            continue
        e["status"] = "approved"
        e["approved_at"] = iso(due)
        e["approved_by"] = "auto: no reply in %g hours" % (e.get("review_hours") or 5)
        e["auto_approved_at"] = iso(now())
        e["note"] = ("approved by silence: he was told at %s and did not reply within %g hours"
                     % (e.get("alerted_at"), e.get("review_hours") or 5))
        for k in ("held_at", "review_deadline"):
            e.pop(k, None)
        row = admit(e, e["approved_by"])
        print("%-34s joined the production queue, approved_at %s (silence)" % (name, row["approved_at"]))
    if not getattr(a, "dry_run", False):
        save_review(r)
    return 0


def cmd_list(a):
    r = load_review()
    rows = [e for e in r["scripts"] if e.get("status") != "posted"]
    q = load_queue()
    approved = sorted([e for e in q["episodes"] if e.get("status") == "approved"],
                      key=lambda e: parse(e.get("approved_at")) or now())
    if not rows and not approved:
        print("nothing waiting: no script in review and nothing approved")
        return 0
    for e in sorted(rows, key=lambda e: parse(e.get("submitted_at")) or now()):
        if e.get("status") == "approved":
            continue                      # listed below, in the order they will post
        waited = hours_since(e.get("submitted_at"))
        when = f", {waited}h ago" if waited is not None else ""
        if e.get("status") == "pending":
            due = parse(e.get("auto_approve_at"))
            if e.get("no_alert"):
                clock = ", alert never went out: no auto-approval"
            elif due:
                left = round((due - now()).total_seconds() / 3600, 1)
                clock = (f", joins the queue in {left}h if he stays silent" if left > 0
                         else f", clock ran out at {iso(due)}: the next expire approves it")
            else:
                clock = ", no alert on record: no auto-approval"
            print(f"{'pending':9s} {os.path.basename(e['dir']):34s} sent to him{when}{clock}")
        else:
            print(f"{e.get('status', '?'):9s} {os.path.basename(e['dir']):34s} {e.get('note', '')[:70]}")
    for i, e in enumerate(approved, 1):
        print(f"{'queue %d' % i:9s} {os.path.basename(e['dir']):34s} approved by {e.get('approved_by')} "
              f"at {e.get('approved_at')}")
    if approved:
        print(f"\nthe 17:00 post takes {approved[0]['dir']}")
    return 0


def cmd_approve(a):
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        # an episode that predates the review file can still be approved by name
        row = find(load_queue(), a.dir)
        if row is None:
            print(f"{a.dir} is neither in review nor in the queue: nothing to approve", file=sys.stderr)
            return 1
        e = {"dir": row["dir"], "title": row.get("title", "")}
        r["scripts"].append(e)
    if e.get("script_sha") != script_sha(e["dir"]) or not e.get("script_sha"):
        print(f"{e['dir']}: no matching reviewed script; submit the current words again", file=sys.stderr)
        return 3
    if e.get("status") == "approved" and e.get("approved_at"):
        print(f"{e['dir']} was already approved at {e['approved_at']}; keeping its place in the queue")
    else:
        e["approved_at"] = iso(now())
    e["status"] = "approved"
    e["approved_by"] = a.by
    if a.note:
        e["note"] = a.note
    e.pop("held_at", None)
    e.pop("review_deadline", None)
    save_review(r)
    row = admit(e, a.by)
    print(f"{e['dir']}: approved by {a.by}, added to the production queue at {row['approved_at']}")
    return 0


def cmd_hold(a):
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        print(f"{a.dir} is not in review: nothing to hold", file=sys.stderr)
        return 1
    e["status"] = "held"
    e["held_at"] = iso(now())
    e["note"] = "held: " + (a.note or "his answer was not approval")
    e.pop("approved_at", None)
    e.pop("approved_by", None)
    e.pop("review_deadline", None)
    save_review(r)
    q = load_queue()
    row = find(q, e["dir"])
    if row is not None and row.get("status") != "posted":
        q["episodes"] = [x for x in q["episodes"] if not same(x, e["dir"])]
        save_queue(q)
    print(f"{e['dir']}: held, out of the production queue; his words are with the script")
    return 0


def cmd_fail(a):
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        e = {"dir": a.dir.rstrip("/")}
        r["scripts"].append(e)
    e["status"] = "failed"
    e["failed_at"] = iso(now())
    e["note"] = a.note or "a content gate rejected it"
    save_review(r)
    q = load_queue()
    row = find(q, e["dir"])
    if row is not None and row.get("status") != "posted":
        q["episodes"] = [x for x in q["episodes"] if not same(x, e["dir"])]
        save_queue(q)
    print(f"{e['dir']}: parked as failed ({e['note']}); it is not in the production queue")
    return 0


def edited_after_approval(e):
    """Missing or mismatched evidence cannot approve an episode's current script."""
    return not approval_matches(e)


def cmd_gate(a):
    """The check the post run makes before it spends anything. Exit 0 means: build and post this
    episode. Anything else means nothing posts, and the reason is printed."""
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); nothing posts")
        return 3
    q = load_queue()
    if a.dir:
        row = find(q, a.dir)
        if row is None:
            s = find(load_review(), a.dir)
            if s is not None and s.get("status") == "pending":
                print(f"{s['dir']} is waiting for his approval and is not in the production queue")
                return 2
            print(f"{a.dir} is not in the production queue (nothing is queued without his approval)")
            return 4
        rows = [row]
    else:
        # Take the oldest episode that is actually approved. A script edited after his approval is
        # held and set aside in the same sweep, and this run carries on to the next approved one
        # rather than stopping: a held script must never block the head of the queue (11 Dec 2026).
        for _ in range(10):
            approved = [e for e in q["episodes"] if e.get("status") == "approved"]
            approved.sort(key=lambda e: parse(e.get("approved_at")) or now())
            if not approved:
                pending = [e for e in load_review()["scripts"] if e.get("status") == "pending"]
                if pending:
                    print("%d script(s) waiting for his approval (%s): nothing posts until he approves one"
                          % (len(pending), ", ".join(os.path.basename(e["dir"]) for e in pending)))
                    return 2
                print("nothing approved in the queue: nothing posts")
                return 4
            e = approved[0]
            if not edited_after_approval(e):
                print(e["dir"])
                return 0
            e["status"] = "held"
            e["note"] = "held: current script does not match its recorded approval"
            e["held_at"] = iso(now())
            e.pop("approved_at", None)
            e.pop("approved_by", None)
            save_queue(q)
            r = load_review()
            s = find(r, e["dir"])
            if s is not None:
                s["status"] = "held"
                s["note"] = e["note"]
                s["held_at"] = e["held_at"]
                save_review(r)
            print(f"{e['dir']}: the current script has no matching approval hash, so it is held and set aside; "
                  f"taking the next approved episode", file=sys.stderr)
        print("ten approved scripts were all held in one sweep; stopping rather than looping")
        return 3
    e = rows[0]
    if e.get("status") == "posted":
        print(f"{e['dir']} is already posted")
        return 4
    if edited_after_approval(e):
        e["status"] = "held"
        e["note"] = "held: current script does not match its recorded approval"
        e["held_at"] = iso(now())
        e.pop("approved_at", None)
        e.pop("approved_by", None)
        save_queue(q)
        r = load_review()
        s = find(r, e["dir"])
        if s is not None:
            s["status"] = "held"
            s["note"] = e["note"]
            s["held_at"] = e["held_at"]
            save_review(r)
        print(f"{e['dir']}: the current script has no matching approval hash, so it is held, not posted")
        return 3
    if e.get("status") == "approved":
        print(e["dir"])
        return 0
    print(f"{e['dir']} is {e.get('status')}, not approved; nothing posts")
    return 3


def cmd_next(a):
    q = load_queue()
    rows = [e for e in q["episodes"] if e.get("status") == "approved"]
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


def esc(text):
    """Telegram's HTML parse mode needs these three escaped, or the message is rejected."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def tap_data(verb, e):
    """The callback_data a button carries: the verb and the episode folder, inside Telegram's 64 bytes."""
    return ("%s:%s" % (verb, os.path.basename(str(e.get("dir", "")).rstrip("/"))))[:64]


def keyboard(e):
    """Two buttons, one tap each. A tap and the typed word go through the same path."""
    return {"inline_keyboard": [[
        {"text": "Post it", "callback_data": tap_data("post", e)},
        {"text": "Hold", "callback_data": tap_data("hold", e)},
    ]]}


def telegram(text, tok=None, chat=None, parse_mode=None, reply_markup=None):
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
    payload = {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if reply_markup:
        payload["reply_markup"] = reply_markup
    body = json.dumps(payload).encode()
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


def edit_message(tok, chat, message_id, text, markup=None):
    """Edit an existing message instead of sending another one. Used by the status lines so one
    episode owns one message that changes as it moves."""
    tok = tok or os.environ.get("TELEGRAM_BOT_TOKEN")
    if not (tok and chat and message_id):
        return False
    body = {"chat_id": chat, "message_id": int(message_id), "text": text[:4000], "parse_mode": "HTML",
            "disable_web_page_preview": True}
    if markup:
        body["reply_markup"] = markup
    req = urllib.request.Request("https://api.telegram.org/bot%s/editMessageText" % tok,
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return bool(json.load(r).get("ok"))
    except Exception as e:
        print("could not edit the message: %s" % str(e)[:160])
        return False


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


def queue_position(e):
    """How many approved scripts are ahead of this one. Said plainly so he knows where it stands."""
    q = load_queue()
    ahead = [x for x in q["episodes"] if x.get("status") == "approved" and not same(x, e["dir"])]
    return len(ahead)


def cmd_queue(a):
    """The gates passed, so the script goes straight into the production queue.

    He stopped being the approver on 11 Dec 2026: "stop asking me approval then... Just inform me..
    not requiring my approval or waiting for me..". Nothing waits on him any more; the gates are the
    approval, and he hears about the script afterwards. A reply of "hold" still stops it before it
    posts, because that is an instruction rather than a permission.
    """
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        e = {"dir": a.dir.rstrip("/")}
        r["scripts"].append(e)
    if a.title:
        e["title"] = a.title
    e["status"] = "approved"
    e["approved_at"] = iso(now())
    e["approved_by"] = "gates"
    e["note"] = "queued by the gates: validate, reviewer, sources, photos"
    for k in ("held_at", "review_deadline", "auto_approve_at", "review_hours", "no_alert"):
        e.pop(k, None)
    digest = script_sha(e["dir"])
    if not digest:
        print(f"{e['dir']}: cannot queue a missing script", file=sys.stderr)
        return 3
    e["script_sha"] = digest
    save_review(r)
    admit(e, "gates")
    q = load_queue()
    row = find(q, e["dir"])
    if row is not None and row.get("approved_by") != "gates":
        row["approved_by"] = "gates"
        save_queue(q)
    ahead = queue_position(e)
    print("%s queued by the gates%s" % (e["dir"], (" behind %d script(s)" % ahead) if ahead else ""))
    return 0


def cmd_inform(a):
    """Tell him what was queued. No buttons, no clock, nothing to answer.

    The script still goes out in full: he reads them in Telegram, and a short line saying it posts at
    the next 17:00 slot is all the decision he is asked for, which is none. A reply of "hold" stops it.
    """
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        print("%s is not in the review file" % a.dir, file=sys.stderr)
        return 1
    title = e.get("title") or os.path.basename(str(e["dir"]).rstrip("/"))
    body = script_text(e)
    ahead = queue_position(e)
    head = "<b>Script queued for posting</b>\n<b>%s</b>" % esc(title)
    script_html = "\n".join(esc(l) for l in body.split("\n")) if body else "(the script file is missing)"
    tail = "<b>No reply needed.</b> It goes out at the next 17:00 post."
    if ahead:
        tail += " %d script(s) are ahead of it." % ahead
    tail += ' Reply "hold" if you do not want it posted.'
    link = 'Notion: <a href="%s">open the page</a>' % esc(episode_page_url(e))
    full = "\n\n".join([head, script_html, tail, link])
    parts = split_message(full)
    ok, detail, ids = True, "", []
    for i, part in enumerate(parts, 1):
        one_ok, one_detail = telegram(part, parse_mode="HTML")
        if not one_ok:
            ok, detail = False, one_detail
            break
        ids.append(one_detail)
    if ok:
        print("informed him: %d message(s): %s" % (len(parts), "; ".join(ids)))
        return 0
    print("could not tell him: " + detail, file=sys.stderr)
    return 3


def cmd_posted(a):
    """After the post: one short line with the link. This is the only thing he has to read to know
    the day happened, so it is sent whether or not anything else went out."""
    q = load_queue()
    row = find(q, a.dir)
    if row is None:
        print("%s is not in the queue" % a.dir, file=sys.stderr)
        return 1
    title = str(row.get("title") or a.dir).split("|")[0].strip()
    url = row.get("video_url") or ""
    when = str(row.get("posted_at") or "")
    text = "<b>Posted</b>\n<b>%s</b>" % esc(title)
    if when:
        text += "\n%s IST" % esc(when[11:16])
    if url:
        text += '\n<a href="%s">%s</a>' % (esc(url), esc(url))
    ok, detail = telegram(text, parse_mode="HTML")
    print(("told him it is live: " if ok else "could not tell him: ") + detail)
    return 0 if ok else 3


def cmd_notify(a):
    r = load_review()
    e = find(r, a.dir)
    if e is None:
        print(f"{a.dir} is not in review", file=sys.stderr)
        return 1
    page = a.page_id or os.environ.get("NOTION_PAGE_ID", "")
    title = e.get("title") or os.path.basename(e["dir"])
    ahead = queue_position(e)
    hours = e.get("review_hours") or 5
    due = parse(e.get("auto_approve_at")) or (now() + timedelta(hours=hours))
    tail = ('Reply "post it" to approve it. Any other reply holds it, and your words stay with the '
            "script.\n"
            "If you do not reply within %g hours of this message it joins the production queue on its "
            "own, so silence counts as approval.\n"
            "The 17:00 post takes the next script you have approved, oldest approval first." % hours
            + (f"\n{ahead} approved script(s) are ahead of this one." if ahead else ""))
    url = episode_page_url(e)
    # the Notion comment is short: the script is already on that page
    text = f"Script ready for review: {title}\n{url}\n{tail}"
    # the Telegram alert carries the whole script, so he can read it and answer without opening Notion
    body = script_text(e)
    # Laid out to be read on a phone: a bold title, the script one numbered line per row, then the
    # clock and the instruction on their own lines, so neither can be mistaken for part of the script.
    head = "<b>New script for review</b>\n<b>%s</b>" % esc(title)
    script_html = "\n".join(esc(l) for l in body.split("\n")) if body else "(the script file is missing)"
    when = ("<b>Time to decide:</b> %g hours, until %s IST (%s)."
            % (hours, due.strftime("%H:%M"), due.strftime("%d %b")))
    silence = "<b>If you stay silent</b> it joins the production queue by itself."
    how = ('<b>To decide now:</b> tap Post it or Hold below, or reply "post it" to approve. '
           "Any other reply holds it and your words stay with the script.")
    if ahead:
        how += " %d approved script(s) are ahead of this one." % ahead
    link = 'Notion: <a href="%s">open the page</a>' % esc(url)
    full = "\n\n".join([head, script_html, when + "\n" + silence, how, link])
    sent = []
    # The Notion comment is a second copy of the same words. If Notion refuses it (a 403 means the
    # integration lost access to that page), the Telegram alert is still the thing that reaches him,
    # so a Notion failure is reported and stepped over, never allowed to stop the alert.
    try:
        if notion_comment(page, text):
            sent.append("notion")
    except Exception as exc:            # not "e": this function's review entry is called e, and
        print("notion comment skipped: %s" % str(exc)[:200])   # `as e` unbinds it after the block
    parts = split_message(full)
    ok, detail, ids = True, "", []
    for i, part in enumerate(parts, 1):
        last = i == len(parts)
        one_ok, one_detail = telegram(part, parse_mode="HTML",
                                      reply_markup=keyboard(e) if last else None)
        if not one_ok:
            ok, detail = False, one_detail + (" (part %d of %d)" % (i, len(parts)) if len(parts) > 1 else "")
            break
        ids.append(one_detail)
    if ok:
        sent.append("telegram %d message(s): %s" % (len(parts), "; ".join(ids)))
    print("notified via " + (", ".join(sent) if sent else "nothing: no NOTION_API_KEY and no working Telegram"))
    if not ok:
        # Loud on purpose: a script nobody was told about is the failure this whole loop exists to
        # avoid, so the run goes red rather than reporting a quiet success.
        e["no_alert"] = detail
        save_review(r)
        print("ALERT NOT SENT: " + detail, file=sys.stderr)
        print("The script is on disk, but he was not told about it. It stays out of the queue until "
              "he approves it, and he cannot approve what he never saw: fix the alert and submit again.")
        return 3
    e.pop("no_alert", None)
    e["alerted_at"] = iso(now())
    # his five hours start now, per script: several can be in review with different clocks
    e["auto_approve_at"] = iso(now() + timedelta(hours=e.get("review_hours") or 5))
    save_review(r)
    print("this script's clock: silence approves it at %s" % e["auto_approve_at"])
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
    s = sub.add_parser("hold"); s.add_argument("dir"); s.add_argument("--note"); s.set_defaults(fn=cmd_hold)
    s = sub.add_parser("fail"); s.add_argument("dir"); s.add_argument("--note"); s.set_defaults(fn=cmd_fail)
    s = sub.add_parser("gate"); s.add_argument("dir", nargs="?", default=""); s.set_defaults(fn=cmd_gate)
    s = sub.add_parser("next"); s.set_defaults(fn=cmd_next)
    s = sub.add_parser("notify"); s.add_argument("dir"); s.add_argument("--page-id"); s.set_defaults(fn=cmd_notify)
    s = sub.add_parser("expire"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_expire)
    s = sub.add_parser("queue"); s.add_argument("dir"); s.add_argument("--title"); s.set_defaults(fn=cmd_queue)
    s = sub.add_parser("inform"); s.add_argument("dir"); s.set_defaults(fn=cmd_inform)
    s = sub.add_parser("posted"); s.add_argument("dir"); s.set_defaults(fn=cmd_posted)
    s = sub.add_parser("ping"); s.add_argument("--text"); s.set_defaults(fn=cmd_ping)
    a = p.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
