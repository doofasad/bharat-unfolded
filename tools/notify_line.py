#!/usr/bin/env python3
"""One Telegram line per pipeline event: posted, failed, queued, missed, retried.

His spec, 11 Dec 2026: one line each, date, title, status, and the time where it matters. No
paragraphs and no diagnostics. A failure carries a short reason in the same line. A miss (a cron that
never fired) is a different event from a failure (something broke), and a queued script is neither.

  11 Dec · Atal Tunnel · posted 5:56pm
  11 Dec · Anji Khad Bridge · failed, video did not render
  11 Dec · Signature Bridge · queued, posts 12 Dec
  11 Dec · no post went out, GitHub skipped both fires
  11 Dec · Atal Tunnel · retry 2 of 3, upload timed out
  11 Dec · Atal Tunnel · posted 6:04pm, after 1 retry

Retries: a retry line is sent when the wait before it is 20 seconds or more, which is the pipeline's
retry gap. An attempt that succeeds a second after the first failed one sends nothing, because there
was no delay for him to care about.

Usage:
  python3 tools/notify_line.py --status posted --dir episodes/03-atal-tunnel [--retries 1]
  python3 tools/notify_line.py --status failed --dir episodes/XX --reason "video did not render"
  python3 tools/notify_line.py --status queued --dir episodes/XX [--posts-on 2026-12-12]
  python3 tools/notify_line.py --status miss --reason "GitHub skipped both fires"
  python3 tools/notify_line.py --status retry --dir episodes/XX --attempt 2 --max 3 --reason "upload timed out"
Env: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (or the chat the bot already knows)
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import review_loop as rl

IST = timezone(timedelta(hours=5, minutes=30))
ICON = {"posted": "\u2705", "failed": "\u274c", "queued": "\u23f3", "miss": "\u26a0\ufe0f",
        "retry": "\U0001f501"}


def now():
    return datetime.now(IST).replace(microsecond=0)


def arg(name, default=""):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def short_title(directory):
    """The part of the title before the colon: 'Atal Tunnel', not the whole YouTube title."""
    for path in (os.path.join(directory, "meta.json"),):
        try:
            with open(path, encoding="utf-8") as f:
                title = str(json.load(f).get("title") or "")
        except (OSError, ValueError):
            title = ""
        if title:
            head = title.split("|")[0].split(":")[0].strip()
            return head or title
    # fall back to the folder slug: 03-atal-tunnel -> Atal Tunnel
    slug = os.path.basename(str(directory).rstrip("/")).split("-", 1)[-1]
    return " ".join(w.capitalize() for w in slug.replace("_", "-").split("-"))


def short_reason(reason):
    """Four or five words, enough to know what broke. Longer text is cut at a word boundary."""
    words = str(reason or "").replace("\n", " ").split()
    return " ".join(words[:5]).rstrip(",.;:")


def line_for(status, directory, reason, attempt, maximum, retries, posts_on):
    day = now().strftime("%-d %b")
    title = short_title(directory) if directory else ""
    icon = ICON.get(status, "")
    if status == "posted":
        text = "%s \u00b7 %s \u00b7 %s posted %s" % (day, title, icon, now().strftime("%-I:%M%p").lower())
        if retries:
            text += ", after %d retr%s" % (retries, "y" if retries == 1 else "ies")
        return text
    if status == "failed":
        return "%s \u00b7 %s \u00b7 %s failed, %s" % (day, title, icon, short_reason(reason) or "see the run log")
    if status == "queued":
        when = posts_on or (now() + timedelta(days=1)).strftime("%-d %b")
        return "%s \u00b7 %s \u00b7 %s queued, posts %s" % (day, title, icon, when)
    if status == "retry":
        return "%s \u00b7 %s \u00b7 %s retry %s of %s, %s" % (
            day, title, icon, attempt or "?", maximum or "?", short_reason(reason) or "trying again")
    if status == "miss":
        return "%s \u00b7 %s no post went out, %s" % (day, icon, short_reason(reason) or "no run was created")
    raise SystemExit("unknown status %r" % status)


def main():
    status = arg("--status")
    if status not in ICON:
        print(__doc__)
        return 2
    text = line_for(status, arg("--dir"), arg("--reason"),
                    arg("--attempt"), arg("--max"), int(arg("--retries", "0") or 0), arg("--posts-on"))
    print(text)
    if "--dry-run" in sys.argv:
        return 0
    ok, detail = rl.telegram(text)
    if not ok:
        print("line not sent: " + detail, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
