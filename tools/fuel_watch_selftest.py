#!/usr/bin/env python3
"""Proves the fuel watchdog acts on a dropped fire and stands down otherwise.

Without this, a watchdog that always stands down looks exactly like a day when nothing went wrong.
Run: python3 tools/fuel_watch_selftest.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fuel_watch import decide, ist_date                                   # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%-62s %s%s" % (name, "ok" if ok else "FAIL", ("  " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


TODAY = "2026-12-26"

go, why = decide(TODAY, "2026-12-25", ["2026-12-24", "2026-12-25"])
check("a dropped fire is dispatched", go, why)

go, why = decide(TODAY, TODAY, [TODAY])
check("an engine run today stands the watch down", not go, why)

go, why = decide(TODAY, "2026-12-25", ["2026-12-25", TODAY])
check("a run created today stands the watch down even if the engine wrote nothing", not go, why)

check("a UTC run stamp is read as the IST day it belongs to",
      ist_date("2026-12-25T19:30:00Z") == "2026-12-26", ist_date("2026-12-25T19:30:00Z"))
go, why = decide(TODAY, "2026-12-25", None)
check("an unreadable run list stands the watch down instead of dispatching blind", not go, why)

go, why = decide(TODAY, None, ["2026-12-25"])
check("a workflow with no engine state is judged on its run list alone", go, why)

go, why = decide(TODAY, None, [TODAY])
check("a run today stands down even with no engine state", not go, why)

check("a morning UTC run stays on its own IST day",
      ist_date("2026-12-26T01:00:00Z") == "2026-12-26", ist_date("2026-12-26T01:00:00Z"))

print("FUEL WATCH SELFTEST: %s" % ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
