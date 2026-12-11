#!/usr/bin/env python3
"""Read his Telegram replies and decide the day's episode from them.

The rule, and nothing looser than it: a reply that is an explicit approval approves that script, and
approving it is the only way it enters the production queue. Anything else that is not approval holds
it, and his words stay with the script. A message that is ambiguous is a hold, never a post, because
a wrong hold costs a day and a wrong post cannot be undone.

Several scripts can be waiting at once (content/review.json), each on its own five hour clock. A
script he never answers joins the production queue by itself when that clock runs out (silence
approves), so a script the pipeline approved that way is still read here: his next reply can approve
it again (no change) or hold it, which takes it back out of the queue. Approval is not tied to a slot. A reply that names one (by its slug words, for example "atal" or "tunnel") decides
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
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_loop as rl          # the queue admission rule lives in one place, not two

IST = timezone(timedelta(hours=5, minutes=30))
TOOLS = os.path.dirname(os.path.abspath(__file__))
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
    # Telegram drops connections now and then ("connection reset by peer"), and a run that gives up
    # on the first one neither reads his reply nor lets the expiry step's work be seen. One retry.
    last = ""
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            return None, f"getUpdates returned HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
        except Exception as e:
            last = str(e)
            if attempt == 1:
                print(f"getUpdates failed ({last}); retrying once")
                time.sleep(5)
    else:
        return None, f"getUpdates failed: {last}"
    if not data.get("ok"):
        return None, f"getUpdates said: {data.get('description')}"
    return data.get("result") or [], ""


def names_in(text, row):
    """The slug words of an episode that the message actually mentions."""
    words = [w for w in re.split(r"[-_/ ]+", os.path.basename(row.get("dir", "")).lower())
             if len(w) > 2 or w.isdigit()]
    said = tidy(text)
    return [w for w in words if w in said]


def answer_callback(tok, callback_id, text):
    """Stop the spinner on the button he tapped, and tell him what happened. Never fatal."""
    if not tok or not callback_id:
        return False
    body = json.dumps({"callback_query_id": callback_id, "text": text[:190]}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/answerCallbackQuery", data=body,
                                 method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return bool(json.load(r).get("ok"))
    except Exception as e:
        print(f"could not answer the button tap: {e}")
        return False


def edit_message(tok, chat, message_id, text, markup=None):
    """Edit the message the button sits on, so the chat does not fill with a second copy."""
    if not (tok and chat and message_id):
        return False
    body = {"chat_id": chat, "message_id": message_id, "text": text[:4000], "parse_mode": "HTML",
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


def dispatch_daily(episode=None):
    """Send the poster after a button tap. It goes through the normal path, so the guard and the
    day-claim still decide whether this run is the one that posts."""
    args = ["gh", "workflow", "run", "0-daily.yml", "-f", "post=yes", "-f", "force=no"]
    if episode:
        args += ["-f", "episode=" + episode]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        return False, (r.stderr or r.stdout or "").strip()[:200]
    return True, "the poster is queued; the day-claim decides whether it posts"


def dashboard_tap(tok, cb, verb, slug):
    """The dashboard and status-line buttons. Returns a one-line outcome for the message edit."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import credits_line
    cmsg = cb.get("message") or {}
    chat = str((cmsg.get("chat") or {}).get("id", ""))
    mid = cmsg.get("message_id")
    # stale: a button on a message from an earlier day must never act on today's state
    try:
        sent_day = datetime.fromtimestamp(int(cmsg.get("date", 0)), IST).date()
    except Exception:
        sent_day = None
    if sent_day and sent_day != now().date():
        answer_callback(tok, cb.get("id"), "That button is from %s, so it is stale" % sent_day.strftime("%-d %b"))
        return "stale button from %s, nothing done" % sent_day.strftime("%-d %b")

    if verb == "credits":
        answer_callback(tok, cb.get("id"), "Credits")
        text = credits_line.full_breakdown()
        edit_message(tok, chat, mid, text)
        return "showed the credit breakdown"
    if verb == "queue":
        answer_callback(tok, cb.get("id"), "Queue")
        q = rl.load_queue()
        rows = [e for e in q.get("episodes", []) if e.get("status") == "approved"]
        rows.sort(key=lambda e: str(e.get("approved_at") or ""))
        lines = ["<b>Queued for production, in post order</b>"]
        for i, e in enumerate(rows, 1):
            lines.append("%d. %s" % (i, os.path.basename(str(e.get("dir", "")).rstrip("/"))))
        if not rows:
            lines.append("nothing queued")
        edit_message(tok, chat, mid, "\n".join(lines))
        return "showed the queue"
    if verb == "next":
        answer_callback(tok, cb.get("id"), "Next up")
        q = rl.load_queue()
        rows = [e for e in q.get("episodes", []) if e.get("status") == "approved"]
        rows.sort(key=lambda e: str(e.get("approved_at") or ""))
        if rows:
            e = rows[0]
            title = str(e.get("title") or e.get("dir")).split("|")[0].strip()
            text = "<b>Next up</b>\n%s\nposts at the next 17:00 slot" % rl.esc(title)
        else:
            text = "<b>Next up</b>\nnothing queued"
        edit_message(tok, chat, mid, text)
        return "showed the next script"
    if verb == "logs":
        answer_callback(tok, cb.get("id"), "Logs")
        import steplog
        rows = steplog.recent(8)
        if not rows:
            text = "<b>Logs</b>\nnothing has failed in the last %d days" % steplog.KEEP_DAYS
        else:
            lines = ["<b>Last failures</b>"]
            for r in rows:
                lines.append("%s · %s · %s · %s" % (str(r.get("ts"))[5:16].replace("T", " "),
                                                    r.get("episode") or "-", r.get("step"),
                                                    (r.get("detail") or "")[:90]))
            text = "\n".join(lines)
        edit_message(tok, chat, mid, text)
        return "showed the last %d failure line(s)" % len(rows)
    if verb == "postnow":
        answer_callback(tok, cb.get("id"), "Posting now")
        edit_message(tok, chat, mid, "<b>Posting now</b>\nthe poster is starting; the day-claim decides whether this run posts")
        ok, detail = dispatch_daily()
        edit_message(tok, chat, mid, "<b>Posting now</b>\n%s" % rl.esc(detail))
        return "dispatched the poster: " + detail
    if verb == "retry":
        answer_callback(tok, cb.get("id"), "Retrying")
        ep = "episodes/" + slug if slug and not slug.startswith("episodes/") else slug
        edit_message(tok, chat, mid, "<b>Retrying</b>\n%s is going back through the normal path" % rl.esc(slug or "the day's post"))
        ok, detail = dispatch_daily(ep or None)
        edit_message(tok, chat, mid, "<b>Retry dispatched</b>\n%s" % rl.esc(detail))
        return "dispatched a retry: " + detail
    if verb == "skip":
        ep = "episodes/" + slug if slug and not slug.startswith("episodes/") else slug
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "queue.py"), "mark-skipped", ep,
                            "skipped from Telegram"], capture_output=True, text=True)
        detail = (r.stdout or r.stderr).strip()[:200]
        answer_callback(tok, cb.get("id"), "Skipped" if r.returncode == 0 else "Could not skip")
        edit_message(tok, chat, mid, "<b>Skipped</b>\n%s\nnothing else was approved by this" % rl.esc(detail))
        return detail
    answer_callback(tok, cb.get("id"), "Unknown button")
    return "unknown button %r" % verb


def main():
    dry = "--dry-run" in sys.argv
    clock = now()
    if os.path.exists(HOLD):
        print(f"HOLD is set ({HOLD}); replies are not read")
        return 0

    data = load(REVIEW, {"scripts": []})
    # A script that is waiting or queued but not yet posted is still his to stop: he is told, not
    # asked, but "hold" is an instruction and it must land. Once it has posted, nothing here touches it.
    q = rl.load_queue()
    posted = {str(x.get("dir", "")).rstrip("/") for x in q.get("episodes", [])
              if x.get("status") == "posted"}
    rows = [e for e in data.get("scripts", [])
            if (e.get("status") in ("pending", "approved")
                and str(e.get("dir", "")).rstrip("/") not in posted)]
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        print("TELEGRAM_BOT_TOKEN is not set, so no reply can be read", file=sys.stderr)
        return 3
    want = chat_id()

    if not rows:
        # Nothing to decide. A typed "credits" must still be answered without anyone in the loop, so
        # the updates are read for that word alone and nothing else is acted on.
        if not want:
            print("no script is waiting and no chat id is known: nothing to read")
            return 0
        state = load(STATE, {})
        got, err = updates(tok, state.get("offset"))
        if got is None:
            print(err, file=sys.stderr)
            return 3
        answered = 0
        for update in got:
            msg = update.get("message") or {}
            if str((msg.get("chat") or {}).get("id", "")) != want:
                continue
            if str(msg.get("text") or "").strip().lower() in ("credits", "credit", "credit?", "credits?"):
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import credits_line
                text = credits_line.full_breakdown()
                ok, detail = rl.telegram(text, parse_mode="HTML")
                print(("sent the credit breakdown: " if ok else "could not send the breakdown: ") + detail)
                answered += 1
            state["offset"] = max(state.get("offset") or 0, int(update.get("update_id", 0)) + 1)
        if got:
            state["last_read_at"] = iso(now())
            rl.save(state, STATE)
        if not answered:
            print("no script is waiting for his approval: nothing to decide, nothing to read")
        return 0
    rows.sort(key=lambda e: parse(e.get("submitted_at") or e.get("review_started_at")) or clock)
    print("in review: " + ", ".join(e.get("dir", "?") for e in rows))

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

    def apply_decision(target, what, text, sent_at):
        """The one place a reply or a button tap changes a script: same approval path, same words."""
        words = f"in Telegram at {iso(sent_at) if sent_at else iso(now())}: {text.strip()[:200]}"
        if what == "approve" and target.get("status") == "approved":
            print(f"{target.get('dir')} is already in the production queue; his approval is on record")
        elif what == "approve":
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
            if target.get("status") == "approved":
                print(f"{target.get('dir')} was approved by silence; his reply takes it back out")
            target["status"] = "held"
            target["note"] = "held " + words
            target["held_at"] = iso(now())
            target.pop("review_deadline", None)
            target.pop("approved_at", None)
            target.pop("approved_by", None)
            drop_from_queue(target.get("dir", ""))
            print(f"held, not queued: {target.get('dir')}")

    for update in got:
        offset = max(offset or 0, int(update.get("update_id", 0)) + 1)

        # A button tap. The button carries the script it belongs to, so a tap never falls back to the
        # oldest script the way a plain reply does, and the "not before review started" guard is not
        # needed: he can only tap a message the pipeline sent him about that script.
        cb = update.get("callback_query")
        if cb:
            cb_data = str(cb.get("data") or "")      # not "data": that name holds the review file
            cmsg = cb.get("message") or {}
            cchat = str((cmsg.get("chat") or {}).get("id", ""))
            if cchat != want:
                print(f"ignored a button tap from chat {cchat} (the alerts go to {want})")
                continue
            verb, _, slug = cb_data.partition(":")
            if verb in ("credits", "queue", "next", "postnow", "retry", "skip", "logs"):
                print("dashboard tap: %s -> %s" % (verb, dashboard_tap(tok, cb, verb, slug)))
                continue
            named = [e for e in rows
                     if os.path.basename(str(e.get("dir", "")).rstrip("/")) == slug]
            if verb not in ("post", "hold") or not named:
                print(f"ignored a tap {cb_data!r}: no script in review matches it")
                answer_callback(tok, cb.get("id"), "That script is not in review")
                continue
            target = named[0]
            what = "approve" if verb == "post" else "hold"
            label = "Post it" if what == "approve" else "Hold"
            print(f"button tap: {label} -> {target.get('dir')}")
            if acted:
                print("already decided on an earlier update in this batch; this one is recorded only")
                break
            if dry:
                print(f"would {'approve' if what == 'approve' else 'hold'} {target.get('dir')}")
            else:
                apply_decision(target, what, "button: " + label, now())
                answer_callback(tok, cb.get("id"), "Approved" if what == "approve" else "Held")
            acted = what
            continue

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
        apply_decision(target, what, text, sent_at)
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
