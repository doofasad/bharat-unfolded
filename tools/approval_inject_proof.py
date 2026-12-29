#!/usr/bin/env python3
"""Prove the whole path after the tap, without a thumb.

Telegram does not let anyone forge a callback from a real finger, so the last centimetre has to be
real. Everything after it does not: this sends the four-button message through the real sender, then
builds the callback_query Telegram would deliver if he pressed Yes on that exact message, and prints
it for 9-approval-proof.yml to hand to the real poller as an update.

What it proves: the update travels the real handler, the message on his phone is edited in place,
content/approvals.json gains the answer, and the commit lands on main.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import review_loop as rl          # noqa: E402
import script_approval as SA      # noqa: E402

SLUG = os.environ.get("PROOF_SLUG", "test-injected-proof")
# When PROOF_TEXT is set, the proof feeds a typed answer instead of a button press: the same four
# answers have to work when a client never delivers a callback.
PROOF_TEXT = os.environ.get("PROOF_TEXT", "").strip()


def main():
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        print("TELEGRAM_BOT_TOKEN is not set", file=sys.stderr)
        return 3
    chat, how = rl.telegram_chat_id(tok)
    if not chat:
        print("no chat to send to: " + how, file=sys.stderr)
        return 3

    text, markup, slug = SA.request(SLUG, test=True)
    ok, detail = rl.telegram(text, parse_mode="HTML", reply_markup=markup)
    print("send: %s (%s)" % ("ok" if ok else "FAILED", detail))
    if not ok:
        return 3
    m = re.search(r"message (\d+)", detail)
    if not m:
        print("the send did not say which message it made", file=sys.stderr)
        return 3
    mid = int(m.group(1))

    try:
        chat_id = int(chat)
    except ValueError:
        print("the chat id is not a number: %r" % chat, file=sys.stderr)
        return 3

    if PROOF_TEXT:
        update = {
            "update_id": 900000002,
            "message": {
                "message_id": mid,
                "date": 0,
                "chat": {"id": chat_id, "type": "private"},
                "text": PROOF_TEXT,
            },
        }
        print("typed answer %r, sent to the chat ending %s" % (PROOF_TEXT, str(chat)[-4:]))
        print("UPDATE_JSON=" + json.dumps(update))
        return 0

    update = {
        "update_id": 900000001,
        "callback_query": {
            "id": "proof-callback",
            "from": {"id": chat_id, "is_bot": False, "first_name": "proof"},
            "chat_instance": "proof",
            "data": "yes:" + slug,
            "message": {
                "message_id": mid,
                "date": 0,
                "chat": {"id": chat_id, "type": "private"},
                "text": "TEST",
            },
        },
    }
    print("sent message %d to the chat ending %s" % (mid, str(chat)[-4:]))
    print("UPDATE_JSON=" + json.dumps(update))
    return 0


if __name__ == "__main__":
    sys.exit(main())
