#!/usr/bin/env python3
"""The posting window: 17:00 to 19:00 IST, and nothing outside it.

The owner's rule of 29 Dec 2026, in his words: "Just upload as soon a video is ready
perfectly. But within 5pm to 7pm IST only." So an episode ready at 2pm waits for the window, an
episode ready at 8pm waits for the next day's window, and inside the window the first episode
that clears every gate posts at once rather than at a fixed minute.

One definition, used by the post run, the watchdog and the window probe, so the boundary cannot
drift between them. A post that starts at 19:00 finishes after the window, so 19:00 is closed:
open is 17:00 up to but not including 19:00.

Usage: python3 tools/post_window.py check   (exit 0 open, 3 closed)
       python3 tools/post_window.py --selftest
"""
import datetime, sys, zoneinfo

IST = zoneinfo.ZoneInfo("Asia/Kolkata")
OPEN = datetime.time(17, 0)
CLOSE = datetime.time(19, 0)


def is_open(when=None):
    t = (when or datetime.datetime.now(IST)).astimezone(IST).time()
    return OPEN <= t < CLOSE


def bounds():
    return "%s to %s IST" % (OPEN.strftime("%H:%M"), CLOSE.strftime("%H:%M"))


def main(argv):
    if "--selftest" in argv:
        day = datetime.date(2026, 12, 29)
        def at(hh, mm):
            return datetime.datetime.combine(day, datetime.time(hh, mm), IST)
        cases = [(16, 59, False), (17, 0, True), (17, 4, True), (18, 59, True),
                 (19, 0, False), (19, 30, False), (20, 0, False), (0, 5, False), (9, 0, False)]
        for hh, mm, want in cases:
            got = is_open(at(hh, mm))
            assert got is want, "%02d:%02d IST should be %s, got %s" % (hh, mm, "open" if want else "closed", got)
        # the same instant in UTC is read in IST, not in the runner's zone
        assert is_open(datetime.datetime(2026, 12, 29, 11, 30, tzinfo=datetime.timezone.utc)) is True
        assert is_open(datetime.datetime(2026, 12, 29, 13, 30, tzinfo=datetime.timezone.utc)) is False
        print("posting window selftest: %s, %d boundaries hold, UTC is read in IST" % (bounds(), len(cases) + 2))
        return 0
    if argv and argv[0] == "check":
        now = datetime.datetime.now(IST)
        if is_open(now):
            print("inside the posting window (%s, %s)" % (now.strftime("%H:%M"), bounds()))
            return 0
        print("outside the posting window (%s, %s): built, not posted" % (now.strftime("%H:%M"), bounds()))
        return 3
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
