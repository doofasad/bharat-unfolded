#!/usr/bin/env python3
"""Read Telegram commands. Credits and status buttons never approve scripts."""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_state as episode_state
import review_loop as rl          # the queue admission rule lives in one place, not two

IST = timezone(timedelta(hours=5, minutes=30))
TOOLS = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.environ.get("QUEUE_PATH", "content/queue.json")
HOLD = os.environ.get("HOLD_PATH", "content/HOLD")
STATE = os.environ.get("TELEGRAM_STATE_PATH", "content/telegram_state.json")
CHAT_CACHE = os.environ.get("TELEGRAM_CHAT_PATH", "content/telegram.json")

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
                print("Telegram read failed; retrying once")
                time.sleep(5)
    else:
        return None, f"getUpdates failed: {last}"
    if not data.get("ok"):
        return None, f"getUpdates said: {data.get('description')}"
    return data.get("result") or [], ""


def bot_identity(tok):
    """Which bot this token belongs to.

    The stored offset is only meaningful for the bot that issued it. Swap the token for a different
    bot and the old offset survives: Telegram then treats every new update as one it has already
    handed over and drops it, with no error on either side. The queue simply looks empty, which is
    what a run of two taps and an empty queue looks like from the outside."""
    try:
        with urllib.request.urlopen("https://api.telegram.org/bot%s/getMe" % tok, timeout=20) as r:
            data = json.load(r)
    except Exception:
        return None
    if not data.get("ok"):
        return None
    return str((data.get("result") or {}).get("id") or "") or None


def injected_update():
    """An update handed in instead of polled for.

    This is the shape Telegram posts to a webhook, and the shape the proof in
    9-approval-proof.yml drives through this same handler, so the whole path after the tap is
    proved without a thumb."""
    raw = os.environ.get("TELEGRAM_UPDATE_JSON")
    if not raw:
        return None
    try:
        obj = json.loads(raw)
    except ValueError as e:
        print("TELEGRAM_UPDATE_JSON is not JSON: %s" % e)
        return None
    return obj if isinstance(obj, dict) else None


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
        rows = [e for e in q.get("episodes", []) if episode_state.eligible(e)]
        rows.sort(key=lambda e: str(e.get("stages", {}).get("reviewed") or ""))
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
        rows = [e for e in q.get("episodes", []) if episode_state.eligible(e)]
        rows.sort(key=lambda e: str(e.get("stages", {}).get("reviewed") or ""))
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


def SA_note(msg):
    """A note he sends after Improve is the rewrite note, not a command."""
    try:
        import script_approval as SA
    except Exception:
        return False
    text = str((msg or {}).get("text") or "").strip()
    slug = SA.awaiting_note()
    if not text or not slug:
        return False
    ok, said = SA.act("improve", slug, note=text)
    rl.say("<b>Improve</b>\n%s" % rl.esc(said))
    print("improve note for %s: %s" % (slug, said))
    return True


def text_answer(raw):
    """The four answers as typed words: yes, no, park, improve <one line>.

    The buttons on the message carry the same four answers, but a client that never delivers a
    button tap must not leave him without a way to answer. Case and a leading slash are ignored,
    because a phone keyboard adds both and a slash is how every other bot command is typed."""
    text = str(raw or "").strip()
    if text.startswith("/"):
        text = text[1:]
    parts = text.split(None, 1)
    if not parts:
        return None, ""
    verb = parts[0].lower()
    if verb not in ("yes", "no", "park", "improve"):
        return None, ""
    return verb, (parts[1].strip() if len(parts) > 1 else "")


def answer_by_text(msg, verb, rest, tok):
    """Run a typed answer through the same handler the buttons use, and say what happened."""
    import script_approval as SA
    waiting = SA.pending_slugs()
    said_raw = str((msg or {}).get("text") or "")
    target = None
    if len(waiting) == 1:
        target = waiting[0]
    elif len(waiting) > 1:
        named = [s for s in waiting if s and s in said_raw]
        if len(named) == 1:
            target = named[0]
        else:
            rl.say("<b>%s</b>\nMore than one script is waiting: %s.\nReply: %s %s"
                        % (verb.title(), ", ".join(waiting[:6]), verb, waiting[0]))
            print("ambiguous answer %r with %d waiting; asked which" % (verb, len(waiting)))
            return
    else:
        rl.say("<b>%s</b>\nNo script is waiting for an answer, so nothing changed."
                    % verb.title())
        print("typed answer with nothing pending: %s" % verb)
        return
    note = rest if verb == "improve" else ""
    ok, said = SA.act(verb, target, note=note)
    rl.say("<b>%s</b>\n%s" % (verb.title(), rl.esc(said)))
    # Only now, once his one word has been acted on, does the next script get its question.
    nxt = SA.ask_next()
    if nxt:
        rl.telegram(nxt, parse_mode="HTML")
        print("asked about the next script in line")
    print("%s %s by text: %s" % (verb, target, said))


def main():
    if os.path.exists(HOLD):
        return 0
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    want = chat_id()
    if not tok or not want:
        return 3
    state = load(STATE, {})
    before = (state.get("offset"), state.get("bot_id"))
    injected = injected_update()
    if injected is not None:
        got, err = [injected], ""
        print("Telegram read: one update handed in, not polled for")
    else:
        ident = bot_identity(tok)
        if ident and str(state.get("bot_id") or "") != ident:
            if state.get("offset"):
                print("the stored offset %s was issued for bot %s, not this one (%s); ignoring it, "
                      "because Telegram would drop every new update as already seen"
                      % (state.get("offset"), state.get("bot_id") or "unknown", ident))
            state["offset"] = 0
        if ident:
            state["bot_id"] = ident
        got, err = updates(tok, state.get("offset"))
    if got is None:
        print(err, file=sys.stderr)
        return 3
    # Say what was read, every run. A run that found an empty queue and a run that silently failed
    # used to leave the same log, and on 29 Dec 2026 that cost a real tap's story: the tap was on his
    # phone, the queue was empty, and the log said nothing either way.
    if injected is None:
        print("Telegram read: %d update(s) waiting at offset %s" % (len(got), state.get("offset")))
    for update in got:
        if injected is None:
            state["offset"] = max(state.get("offset") or 0, int(update.get("update_id", 0)) + 1)
        if "--dry-run" in sys.argv:
            continue
        cb = update.get("callback_query") or {}
        msg = cb.get("message") if cb else (update.get("message") or {})
        if cb:
            print("update %s: button %r" % (update.get("update_id"), str(cb.get("data") or "")))
        if str(((msg or {}).get("chat") or {}).get("id", "")) != want:
            print("update %s came from a chat that is not the owner's; skipped" % update.get("update_id"))
            continue
        if cb:
            verb, _, slug = str(cb.get("data") or "").partition(":")
            if verb in ("yes", "no", "improve", "park") and slug:
                import script_approval as SA
                ok, said = SA.act(verb, slug)
                answer_callback(tok, cb.get("id"), ("Done" if ok else "Could not do that")[:190])
                edit_message(tok, want, msg.get("message_id"),
                             "<b>%s</b>\n%s" % (verb.title(), rl.esc(said)))
                print("%s %s: %s" % (verb, slug, said))
            elif verb in ("credits", "queue", "next", "postnow", "retry", "skip", "logs"):
                print(dashboard_tap(tok, cb, verb, slug))
            elif verb == "hold" and slug:
                try:
                    episode_state.block(slug, "Owner held this episode in Telegram")
                except ValueError:
                    answer_callback(tok, cb.get("id"), "Episode is no longer eligible to hold")
                else:
                    answer_callback(tok, cb.get("id"), "Held")
            elif slug:
                # A button we do not know, on a script: say so rather than pretending it did something.
                answer_callback(tok, cb.get("id"), "That button is not one I know; nothing changed")
                print("unknown button %r on %s" % (verb, slug))
            else:
                answer_callback(tok, cb.get("id"), "No episode approval required")
        elif text_answer(msg.get("text"))[0]:
            # The same four answers as a typed word, for when a tap never arrives.
            _verb, _rest = text_answer(msg.get("text"))
            answer_by_text(msg, _verb, _rest, tok)
        elif SA_note(msg):
            pass
        elif str(msg.get("text") or "").strip().lower() in ("credits", "credit", "credit?"):
            import credits_line
            rl.telegram(credits_line.full_breakdown(), parse_mode="HTML")
        elif str(msg.get("text") or "").strip():
            # Anything else he types gets one line back. Silence is the worst answer of all: it
            # reads the same whether the bot is fine and busy, or not reading him at all, and on
            # 29 Dec 2026 he had to report a silence because the bot said nothing either way.
            rl.say("<b>I heard you.</b>\nTo answer a script, type <b>yes</b>, <b>no</b>, "
                        "<b>park</b> or <b>improve &lt;what should change&gt;</b>. "
                        "Say <b>credits</b> for the breakdown.")
            print("replied to a plain message")
    if injected is None and "--dry-run" not in sys.argv:
        if got:
            state["last_read_at"] = iso(now())
        # Save when the offset moved, and also when the guard above reset it or learned the bot id.
        # Saving only on a non-empty read meant a reset never reached the repo: the guard fired on
        # every run, the file on main kept the stale offset, and the bot id was never recorded.
        if got or (state.get("offset"), state.get("bot_id")) != before:
            save(STATE, state)
    if not got:
        print("nothing was waiting on Telegram at this read")
    return 0


if __name__ == "__main__":
    sys.exit(main())
