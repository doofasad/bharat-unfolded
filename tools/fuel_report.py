#!/usr/bin/env python3
"""One line a day, and only when the fuel tank added a batch or failed.

His ask: no noise. The engine writes content/fuel/report.log on a run that added seeds or failed,
and this script puts the same line on Telegram when the bot secrets are present. Without the
secrets it still writes the log line, so the record exists either way.

Usage:
  python3 tools/fuel_report.py --log /tmp/fuel.log --status success
"""
import datetime
import json
import os
import sys
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "content", "fuel", "report.log")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def parse(text):
    wrote = re.findall(r"fuel: wrote (\d+), discarded (\d+)", text)
    top = re.findall(r"fuel: top reason: (.+?) \(\d+\)", text)
    written = int(wrote[-1][0]) if wrote else 0
    discarded = int(wrote[-1][1]) if wrote else 0
    return written, discarded, (top[-1] if top else "")


def send(line):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    # TELEGRAM_CHAT_ID is not set in this repository. The other tools already know where the chat is:
    # review_loop.telegram_chat_id reads the environment, then content/telegram.json, then the last
    # chat that spoke to the bot. Reuse that instead of asking for a new secret.
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not chat and token:
        try:
            import review_loop
            chat, _how = review_loop.telegram_chat_id(token)
        except Exception as e:
            print("fuel: no chat id (%s)" % type(e).__name__, file=sys.stderr)
    if not token or not chat:
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": line, "disable_web_page_preview": "true"}).encode()
    try:
        with urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % token, data=data,
                                    timeout=25) as r:
            return json.load(r).get("ok", False)
    except Exception:                              # noqa: BLE001 - a report never fails a run
        return False


def main(argv):
    path = argv[argv.index("--log") + 1] if "--log" in argv else ""
    status = argv[argv.index("--status") + 1] if "--status" in argv else "success"
    text = ""
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    written, discarded, top = parse(text)
    if not written and status == "success":
        print("fuel report: nothing added, no line")
        return 0
    day = datetime.datetime.now(IST).strftime("%d %b")
    if status != "success":
        line = "%s - fuel tank failed - %s" % (day, (top or "see the run log")[:80])
    else:
        line = "%s - fuel tank added %d seed(s), discarded %d%s" % (
            day, written, discarded, (" - top reason: " + top[:70]) if top else "")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)
    print("telegram: %s" % ("sent" if send(line) else "no bot configured"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
