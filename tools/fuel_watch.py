#!/usr/bin/env python3
"""Did today's fuel fire actually run? Dispatch it if GitHub dropped it.

On 26 Dec 2026 the 06:30 IST fuel fire produced no run at all, while the fire the day before arrived
51 minutes late. A late fire still fills the shelf; a dropped one does not, and the day then starts
with nothing to write at 09:37. The posting side has had 0b-daily watchdog for exactly this since 13
Dec. This is the same idea for the fuel line, and it is deliberately a separate workflow with its own
schedule, so a drop in one cron is not a drop in the other.

The decision is one function so both branches can be proved without waiting for a dropped fire:

  python3 tools/fuel_watch.py            print the decision and do nothing
  python3 tools/fuel_watch.py --dispatch dispatch fuel-daily when the decision says so
"""
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def today():
    return datetime.datetime.now(IST).strftime("%Y-%m-%d")


def ist_date(stamp):
    """A GitHub run timestamp (UTC, Z) as the IST date it belongs to."""
    if not stamp:
        return ""
    s = stamp.replace("Z", "+00:00")
    try:
        return datetime.datetime.fromisoformat(s).astimezone(IST).strftime("%Y-%m-%d")
    except ValueError:
        return stamp[:10]


def decide(today_date, last_run, run_dates):
    """(should_dispatch, why). Two independent reasons to stand down, and one to act.

    last_run may be None for a workflow that keeps no engine state (the credits line): then only the
    run list can answer, and a day with no run is a dropped fire.
    """
    if last_run and last_run == today_date:
        return False, "the engine already ran today (%s)" % last_run
    if run_dates is None:
        return False, "the run list could not be read, so a dispatch would be a guess"
    if today_date in run_dates:
        return False, "a fuel run was created today (%s)" % today_date
    return True, ("no run today and the engine has not run since %s: the fire was dropped"
                  % (last_run or "never"))


def arg(name, default=""):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def run_dates(limit=20):
    out = subprocess.run(["gh", "run", "list", "--workflow", arg("--workflow", "fuel-daily.yml"),
                          "--limit", str(limit),
                          "--json", "createdAt,status"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        print("run list failed: %s" % out.stderr.strip()[:200])
        return None
    rows = json.loads(out.stdout or "[]")
    return [ist_date(r.get("createdAt")) for r in rows]


def last_run():
    path = arg("--state", os.path.join(ROOT, "content", "fuel", "state.json"))
    if path == "none":
        return None
    try:
        return (json.load(open(path, encoding="utf-8")).get("last_run") or "")[:10]
    except (OSError, ValueError):
        return ""


def main():
    d = today()
    last = last_run()
    runs = run_dates()
    go, why = decide(d, last, runs)
    print("today %s, %s last ran %s, %d recent run(s)"
          % (d, arg("--workflow", "fuel-daily.yml"), last or "never", len(runs)))
    print(("DISPATCH: " if go else "STAND DOWN: ") + why)
    if go and "--dispatch" in sys.argv:
        rc = subprocess.run(["gh", "workflow", "run", arg("--workflow", "fuel-daily.yml")]).returncode
        print("dispatch rc %d" % rc)
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
