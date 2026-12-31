#!/usr/bin/env python3
"""Fixtures for tools/slot_health.py: the classification and the signal, with no network and no repo.

The point of the file is to be believed when it says "the 18:32 fire never ran and the 20:32 fire
posted it", so the cases below are the ones that actually happened on 13 and 14 Dec 2026 plus the
shapes that must not be confused with them.

Usage: python3 tools/slot_health_selftest.py
"""
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["SLOT_HEALTH_SILENT"] = "1"   # a fixture may never send a line to his chat
sys.path.insert(0, os.path.join(ROOT, "tools"))
import slot_health as sh

IST = timezone(timedelta(hours=5, minutes=30))
FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append("%s: got %r, wanted %r" % (name, got, want))
        print("FAIL %s: got %r, wanted %r" % (name, got, want))
    else:
        print("ok   %s" % name)


def ist(day, hhmm):
    h, m = hhmm.split(":")
    return datetime(day.year, day.month, day.day, int(h), int(m), tzinfo=IST)


def run(day, hhmm, event="schedule", rid=1, conclusion="success"):
    return {"id": rid, "at": ist(day, hhmm), "event": event, "status": "completed",
            "conclusion": conclusion}


def fires(day, times):
    return [ist(day, t) for t in times]


DAY = datetime(2026, 12, 14, tzinfo=IST)
SLOTS = ["18:10", "18:55", "19:40", "20:25", "20:50"]

# 1. The declared schedule is read out of the workflow, not duplicated here.
crons = sh.parse_crons(open(sh.WORKFLOW, encoding="utf-8").read())
# The count and the times follow 0-daily's own cron block. Since the owner's window rule of 29 Dec
# 2026 the block is several fires across 17:00 to 19:00 IST rather than one fixed minute, so what
# matters now is that every fire lands inside that window, that none sits on a quarter hour (where
# GitHub's scheduler drops fires), and that they are far enough apart to cover a dropped one. The
# window itself is read from tools/post_window.py, the same file the post run and the watchdog use.
import post_window as _pw
check("0-daily declares five fires", len(crons), 5)
mins = sorted((h * 60 + m + 330) % 1440 for h, m, _dows in crons)          # UTC cron to IST minutes
check("every fire lands inside the posting window",
      [x for x in mins if not (_pw.OPEN.hour * 60 + _pw.OPEN.minute) <= x < (_pw.CLOSE.hour * 60 + _pw.CLOSE.minute)],
      [])
check("no fire sits on a quarter hour", [x for x in mins if x % 60 in (0, 15, 30, 45)], [])
check("fires are at least 20 minutes apart", min(b - a for a, b in zip(mins, mins[1:])) >= 20, True)

# 2. A fire that ran on time, one that arrived early (14 Dec's 15:02 UTC fire ran at 14:55),
#    one that arrived late, and one that was dropped.
rows = sh.classify(fires(DAY, SLOTS), [
    run(DAY, "18:10", rid=1),
    run(DAY, "20:20", rid=2),          # 5 minutes early for the 20:25 fire
    run(DAY, "22:30", rid=3),          # 2h05 late for the 20:50 fire
])
check("on time counts as ran", rows[0]["state"], "ran")
check("a fire with no run is dropped", rows[1]["state"], "dropped")
check("a five-minute-early run is the fire's own", rows[3]["state"], "ran")
check("a two-hour-late run is late, not the fire's", rows[4]["state"], "late")

# 3. 14 Dec 2026 exactly: the 18:10 and 18:55 fires dropped, the 20:25 fire posted Chand Baori.
posted = {"dir": "episodes/42-chand-baori", "posted_at": "2026-12-14T20:31:43+05:30",
          "video_url": "https://youtu.be/FRwgWxFtff8"}
health = sh.build_health(DAY, fires(DAY, SLOTS),
                         [run(DAY, "18:05", rid=9), run(DAY, "20:20", rid=10)],
                         posted)
# The 20:50 fire also had no run: the day posted at 20:31, nineteen minutes before it. A fire that
# was never needed is still a fire that never ran, so it is listed, and only the misses that came
# before the post count as the ones the recovery covered.
check("missed slots are named", health["missed"], ["18:55", "19:40", "20:50"])
check("only the misses before the post are the recovery",
      health["missed_before_post"], ["18:55", "19:40"])
check("a miss before the post is a recovery", health["recovered"], True)
check("the day is not lost when it posted", health["day_lost"], False)
check("the post is attributed to the run that made it", health["posted_by_run"]["id"], 10)
check("the recovered line names the missed fire", "18:55" in sh.render(health), True)

# 4. A build-only run is not a post: nothing posted, past the last fire plus the grace.
lost = sh.build_health(DAY, fires(DAY, SLOTS), [run(DAY, "18:05", rid=9), run(DAY, "20:20", rid=10)],
                       None)
check("no post past the grace is a lost day", lost["day_lost"], True)
check("a lost day is not a recovery", lost["recovered"], False)

# 5. Every fire ran and the day posted: no miss, so nothing is said.
clean = sh.build_health(DAY, fires(DAY, SLOTS),
                        [run(DAY, "18:10", rid=1), run(DAY, "18:55", rid=2), run(DAY, "19:40", rid=3),
                         run(DAY, "20:25", rid=4), run(DAY, "20:50", rid=5)],
                        {"dir": "episodes/42-chand-baori", "posted_at": "2026-12-14T20:31:43+05:30"})
check("a clean day has no misses", clean["missed"], [])
check("a clean day says nothing", sh.notify(clean, {}), 0)

# 6. The same miss is said once, not on every later watch.
check("the line is sent once per day", sh.notify(health, {"notified_for": "2026-12-14"}), 0)

# 6b. A fire that is not due yet is pending, not dropped, and never announced.
future = [sh.now().replace(hour=23, minute=59, second=0, microsecond=0)]
check("a fire later today is pending", sh.classify(future, [])[0]["state"], "pending")
soon = sh.build_health(sh.now(), future, [], None)
check("a pending fire is not a missed one", soon["missed"], [])
check("nothing is said about a fire that has not happened", sh.notify(soon, {}), 0)

# 7. While the day is still in play, nothing is said: a miss at 18:55 is not news at 19:25.
open_day = {"date": "2026-12-14", "missed": ["18:55"], "posted": None, "day_lost": False}
check("no line while the day can still go out", sh.notify(open_day, {}), 0)

print()
if FAILS:
    print("%d failure(s)" % len(FAILS))
    sys.exit(1)
print("all slot health fixtures pass")
