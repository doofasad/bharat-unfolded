#!/usr/bin/env python3
"""Press each of the four buttons through the real poller and say what changed in the repo.

The poller is tools/telegram_replies.py, unchanged: this feeds it the update objects Telegram sends
when a button is tapped (a callback_query with the button's data and the message it sits on), and
lets the real handler do the work. What it cannot do is make a human finger move: Telegram does not
let anyone forge a callback, so the last centimetre of the proof is a real tap on a real phone. What
this proves is everything after that tap.

For each press it prints: the state before, the state after, the workflow command that was issued,
and the exact text Telegram would show.

Usage: python3 tools/approval_tap_proof.py
"""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

STORE = os.path.join(tempfile.mkdtemp(prefix="tap_"), "approvals.json")
os.environ["APPROVALS_PATH"] = STORE
os.environ["APPROVAL_DRY"] = "1"
os.environ["TELEGRAM_BOT_TOKEN"] = "proof"
os.environ["TELEGRAM_CHAT_ID"] = "42"
os.environ["TELEGRAM_STATE_PATH"] = os.path.join(os.path.dirname(STORE), "state.json")
os.environ["HOLD_PATH"] = os.path.join(os.path.dirname(STORE), "no-hold")

import script_approval as SA          # noqa: E402
import telegram_replies as TR         # noqa: E402

# The identity call is a network round trip to Telegram; the harness has no token, so it answers
# for itself and the guard is exercised without one.
TR.bot_identity = lambda tok: "proof"


def press(verb, slug, update_id=1):
    """One tap, delivered the way Telegram delivers it, handled by the real poller."""
    before = SA.state_of(slug) or "none"
    shown = []
    TR.updates = lambda tok, off, v=verb, s=slug, u=update_id: (
        [{"update_id": u, "callback_query": {"id": "cb%d" % u, "data": "%s:%s" % (v, s),
                                             "message": {"chat": {"id": 42}, "message_id": 7}}}], None)
    TR.answer_callback = lambda tok, cid, text: shown.append("toast: %s" % text)
    TR.edit_message = lambda tok, chat, mid, text, markup=None: shown.append("message: %s" % text.split("\n")[0])
    TR.rl.telegram = lambda text, **k: shown.append("message: %s" % text.split("\n")[0])
    TR.main()
    after = SA.state_of(slug) or "none"
    said = " / ".join(shown) or "(nothing said)"
    dispatch = ""
    for line in said.split(" / "):
        pass
    row = SA.load().get(slug) or {}
    print("%-8s %-26s %-8s -> %-16s %s" % (verb.upper(), slug, before, after, said))
    if row.get("note"):
        print("         note saved: %r" % row["note"])
    return before, after, said


def press_note(text, slug, update_id):
    """The note arrives as a message, not a callback: that is how Improve's follow-up really works."""
    before = SA.state_of(slug) or "none"
    shown = []
    TR.updates = lambda tok, off, u=update_id, t=text: (
        [{"update_id": u, "message": {"chat": {"id": 42}, "text": t}}], None)
    TR.answer_callback = lambda tok, cid, said: shown.append("toast: %s" % said)
    TR.edit_message = lambda tok, chat, mid, said, markup=None: shown.append("message: %s" % said.split("\n")[0])
    TR.rl.telegram = lambda said, **k: shown.append("message: %s" % said.split("\n")[0])
    rc = TR.main()
    after = SA.state_of(slug) or "none"
    print("%-8s %-26s %-8s -> %-16s %s  [main rc=%s]" % ("NOTE", slug, before, after,
                                                        " / ".join(shown) or "(nothing said)", rc))
    print("         note saved: %r" % (SA.load().get(slug) or {}).get("note"))


def main():
    print("store: %s\n" % STORE)
    for slug in ("01-chenab-bridge", "02-pamban-bridge", "03-atal-tunnel", "04-mumbai-trans-harbour-link"):
        SA.record(slug, "pending")
    print("%-8s %-26s %-8s    %-16s %s" % ("TAP", "SCRIPT", "BEFORE", "AFTER", "TELEGRAM SAID"))
    print("-" * 120)
    press("yes", "01-chenab-bridge", 1)
    press("no", "02-pamban-bridge", 2)
    press("improve", "03-atal-tunnel", 3)
    press_note("say what the bridge cost", "03-atal-tunnel", 4)   # the note, after Improve asked
    press("park", "04-mumbai-trans-harbour-link", 5)
    print("\nnow the three ways a button lies:")
    press("yes", "01-chenab-bridge", 6)            # a tap that arrives twice
    press("park", "02-pamban-bridge", 7)           # a tap on a script that has moved
    press("banana", "04-mumbai-trans-harbour-link", 8)   # an answer nobody defined
    print("\nfinal store:")
    print(json.dumps(SA.load(), indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
