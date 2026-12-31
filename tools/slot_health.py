#!/usr/bin/env python3
"""Slot health: which scheduled fires actually ran, what was missed, and whether it was recovered.

GitHub's scheduler drops fires and delivers others hours late. On 14 Dec 2026 the 18:32 IST post fire
produced no run at all, the watchdog's 18:52 fire never ran either, and the day was saved by the
20:32 fire. Reading that from run logs takes ten minutes and a log reader. This answers it in one
command, one committed file and one line in his chat.

  expected  the fires the workflow declares for today, read out of the workflow file itself so the
            list can never drift from the schedule
  covered   a scheduled run created within [-10, +40] minutes of a fire
  late      a scheduled run that arrived after that, up to 150 minutes
  dropped   no scheduled run anywhere near the fire

  record           write content/schedule_health.json and print the table
  record --notify  also send one line: a slot was missed, and whether the day was recovered
  dispatch-check   exit 0 when the evening post should be dispatched by hand, 3 when it should not

Usage:
  python3 tools/slot_health.py record [--notify] [--date YYYY-MM-DD] [--dry-run]
  python3 tools/slot_health.py dispatch-check
Env: GH_TOKEN or GITHUB_TOKEN, GITHUB_REPOSITORY
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEALTH = os.path.join(ROOT, "content", "schedule_health.json")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "0-daily.yml")
QUEUE = os.path.join(ROOT, "content", "queue.json")
API = "https://api.github.com"

COVERED_EARLY = 10       # a fire may arrive this many minutes early (14 Dec: 15:02 UTC ran at 14:55)
COVERED_LATE = 40        # ...and still count as the fire's own run up to here
LATE_MAX = 150           # beyond this a run is not the fire's, it is a different route
DAY_GRACE = 50           # after the last fire, this long with no post means the day is lost


def now():
    return datetime.now(IST).replace(microsecond=0)


def arg(name, default=""):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------- the schedule, read from the file

def expand(field, low, high):
    """A cron field into its values. Only what these workflows use: *, lists and ranges."""
    out = set()
    for part in str(field).split(","):
        part = part.strip()
        if part == "*":
            out.update(range(low, high + 1))
        elif "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return sorted(v for v in out if low <= v <= high)


def parse_crons(text):
    """Every `- cron: '...'` in a workflow, as UTC (hour, minute) pairs.

    Daily patterns and day-of-week patterns are both read: on 30 Dec 2026 the owner moved the channel to
    three fires a week (Monday, Wednesday, Friday), and a health check that refused the expression would
    have failed the build for a change he asked for. A day-of-month or month restriction is still
    refused, because the posting calendar is expressed as weekdays.
    """
    pairs = set()
    for expr in re.findall(r"-\s*cron:\s*['\"]([^'\"]+)['\"]", text):
        parts = expr.split()
        if len(parts) != 5 or parts[3] != "*" or parts[2] != "*":
            raise SystemExit("slot_health: cron %r is not a daily or weekday pattern" % expr)
        dows = None if parts[4] == "*" else set(expand(parts[4], 0, 7))
        if dows and 7 in dows:
            dows.add(0)                       # both 0 and 7 mean Sunday
        for h in expand(parts[1], 0, 23):
            for m in expand(parts[0], 0, 59):
                pairs.add((h, m, tuple(sorted(dows)) if dows else None))
    return sorted(pairs, key=lambda p: (p[0], p[1], p[2] or ()))


def expected_fires(day):
    """Today's declared fires, in IST, from the workflow file."""
    with open(WORKFLOW, encoding="utf-8") as f:
        crons = parse_crons(f.read())
    fires = []
    for h, m, dows in crons:
        at = datetime(day.year, day.month, day.day, h, m, tzinfo=UTC).astimezone(IST)
        if dows and at.isoweekday() % 7 not in dows:   # cron Sunday is 0, isoweekday Sunday is 7
            continue
        fires.append(at)
    return sorted(fires)


# ------------------------------------------------------------------------------- the runs, from API

def api(path):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    req = urllib.request.Request(API + path, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "bharat-unfolded-slot-health"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def runs_on(day, repo=None):
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
    if not repo:
        raise SystemExit("slot_health: GITHUB_REPOSITORY is not set")
    data = api("/repos/%s/actions/workflows/0-daily.yml/runs?per_page=100" % repo)
    out = []
    for r in data.get("workflow_runs", []):
        at = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).astimezone(IST)
        if at.date() == day.date():   # day may be a datetime; comparing date to datetime never matches
            out.append({"id": r["id"], "at": at, "event": r["event"],
                        "status": r["status"], "conclusion": r.get("conclusion")})
    return sorted(out, key=lambda r: r["at"])


# ------------------------------------------------------------------------------------ classification

def classify(fires, runs):
    """One row per declared fire: did its own scheduled run happen, late, or not at all.

    Each run belongs to at most one fire, the nearest one, so a single run can never be counted as
    covering two slots: on 14 Dec one 20:20 run would otherwise have "covered" the 18:55 fire it was
    85 minutes late for and the 20:25 fire it was 5 minutes early for, and the 18:55 drop would have
    disappeared from the record.
    """
    scheduled = [r for r in runs if r["event"] == "schedule"]
    assign = {}
    used = set()

    def candidates(lo, hi):
        out = []
        for i, fire in enumerate(fires):
            for r in scheduled:
                delta = (r["at"] - fire).total_seconds() / 60
                if lo <= delta <= hi:
                    out.append((abs(delta), i, r))
        return sorted(out, key=lambda x: x[0])

    for lo, hi, state in ((-COVERED_EARLY, COVERED_LATE, "ran"),
                          (COVERED_LATE, LATE_MAX, "late")):
        for _, i, r in candidates(lo, hi):
            if i in assign or r["id"] in used:
                continue
            assign[i] = (state, r)
            used.add(r["id"])
    rows = []
    moment = now()
    for i, fire in enumerate(fires):
        state, r = assign.get(i, ("dropped", None))
        if r is None and fire > moment:
            # A fire that is not due yet has not been dropped, it has not happened. Counting it as
            # dropped made every morning's record read "5 fires missed" and would have sent him a
            # false line claiming the evening's fires never ran, hours before they were due.
            state = "pending"
        rows.append({"fire": fire, "state": state,
                     "run": r["id"] if r else None, "run_at": r["at"] if r else None})
    return rows


def posted_row(day):
    q = load(QUEUE, {"episodes": []})
    for e in q.get("episodes", []):
        if str(e.get("posted_at", "")).startswith(day.strftime("%Y-%m-%d")):
            return e
    return None


def attribute(posted, runs):
    """Which run put the video out: the last run created at or before the post."""
    if not posted:
        return None
    at = datetime.fromisoformat(str(posted["posted_at"])).astimezone(IST)
    before = [r for r in runs if r["at"] <= at + timedelta(minutes=2)]
    if not before:
        return None
    run = before[-1]
    return {"id": run["id"], "at": run["at"].isoformat(), "event": run["event"]}


def build_health(day, fires, runs, posted):
    rows = classify(fires, runs)
    by_run = attribute(posted, runs)
    missed = [r for r in rows if r["state"] == "dropped"]
    missed_before_post = [r for r in missed
                          if by_run and r["fire"] < datetime.fromisoformat(by_run["at"])]
    last = fires[-1] if fires else None
    lost = bool(not posted and last and now() > last + timedelta(minutes=DAY_GRACE))
    return {
        "date": day.strftime("%Y-%m-%d"),
        "generated_at": now().isoformat(),
        "workflow": "0-daily.yml",
        "expected": [{"at": r["fire"].strftime("%H:%M"), "state": r["state"],
                      "run": r["run"],
                      "run_at": r["run_at"].isoformat() if r["run_at"] else None} for r in rows],
        "missed": [r["fire"].strftime("%H:%M") for r in missed],
        "missed_before_post": [r["fire"].strftime("%H:%M") for r in missed_before_post],
        "runs": [{"id": r["id"], "at": r["at"].isoformat(), "event": r["event"],
                  "conclusion": r["conclusion"]} for r in runs],
        "posted": ({"dir": posted["dir"], "at": posted["posted_at"],
                    "video": posted.get("video_url", "")} if posted else None),
        "posted_by_run": by_run,
        "recovered": bool(posted and missed_before_post),
        "day_lost": lost,
    }


def render(health):
    lines = ["%s  expected %d fires, missed %d%s" % (
        health["date"], len(health["expected"]), len(health["missed"]),
        ", recovered" if health["recovered"] else (", DAY LOST" if health["day_lost"] else ""))]
    for row in health["expected"]:
        lines.append("  %s IST  %-7s %s" % (row["at"], row["state"],
                                            ("run %s" % row["run"]) if row["run"] else "-"))
    if health["posted"]:
        lines.append("  posted %s  %s  %s" % (
            health["posted"]["at"][11:16], health["posted"]["dir"].split("/")[-1],
            health["posted"]["video"]))
    return "\n".join(lines)


# --------------------------------------------------------------------------------------- the signal

def notify(health, previous):
    """One line, once a day: what was missed, and whether the day still went out."""
    if os.environ.get("SLOT_HEALTH_SILENT") == "1":
        return 0                      # the fixtures must never be able to reach his chat
    if not health["missed"]:
        return 0
    if previous.get("notified_for") == health["date"]:
        return 0
    if not health["posted"] and not health["day_lost"]:
        return 0                      # the day is still in play; say nothing yet
    if health["posted"]:
        fires = ", ".join(health["missed_before_post"] or health["missed"])
        at = health["posted"]["at"]
        title = health["posted"]["dir"].split("/")[-1].split("-", 1)[-1].replace("-", " ").title()
        reason = "%s fire%s never ran; %s posted %s" % (
            fires, "" if "," in fires else "s" if "and" in fires else "",
            title, datetime.fromisoformat(at).strftime("%-I:%M%p").lower())
        cmd = [sys.executable, os.path.join(ROOT, "tools", "notify_line.py"),
               "--status", "recovered", "--dir", health["posted"]["dir"], "--reason", reason]
    else:
        cmd = [sys.executable, os.path.join(ROOT, "tools", "notify_line.py"),
               "--status", "miss", "--reason",
               "all %d fires skipped, nothing posted" % len(health["missed"])]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode not in (0,):
        sys.stderr.write(r.stderr)
        return r.returncode
    health["notified_for"] = health["date"]
    return 0


def save(health):
    previous = load(HEALTH, {})
    merged = previous if isinstance(previous, dict) else {}
    merged.update(health)
    os.makedirs(os.path.dirname(HEALTH), exist_ok=True)
    with open(HEALTH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=1)
        f.write("\n")
    return merged


def commit(health):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    subprocess.run(["git", "add", "content/schedule_health.json"], cwd=ROOT,
                   capture_output=True, text=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
        return
    subprocess.run(["bash", "tools/persist_git.sh",
                    "health: %s schedule, %d fires missed" % (health["date"], len(health["missed"]))],
                   cwd=ROOT, capture_output=True, text=True)


def cmd_record():
    day = datetime.fromisoformat(arg("--date")).replace(tzinfo=IST) if arg("--date") else now()
    fires = expected_fires(day)
    if "--dry-run" in sys.argv or not (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")):
        print("expected fires: " + ", ".join(f.strftime("%H:%M") for f in fires))
        return 0
    runs = runs_on(day)
    health = build_health(day, fires, runs, posted_row(day))
    print(render(health))
    previous = load(HEALTH, {})
    rc = 0
    if "--notify" in sys.argv:
        rc = notify(health, previous)
    merged = save(health)
    commit(merged)
    return rc


# --------------------------------------------------------------------------- should we dispatch one

def eligible_count():
    q = load(QUEUE, {"episodes": []})
    return sum(1 for e in q.get("episodes", [])
               if e.get("status") in ("proposed", "built") and (e.get("stages") or {}).get("reviewed"))


def in_flight(repo):
    try:
        data = api("/repos/%s/actions/workflows/0-daily.yml/runs?per_page=20" % repo)
    except Exception as e:                     # no answer is not permission to start a second run
        print("could not read the run list (%s); not dispatching" % str(e)[:100])
        return 1
    return sum(1 for r in data.get("workflow_runs", [])
               if r.get("status") in ("in_progress", "queued", "waiting", "pending"))


def cmd_dispatch_check():
    hhmm = now().strftime("%H%M")
    import post_window
    if not post_window.is_open():
        print("outside the posting window (%s IST, %s)" % (hhmm, post_window.bounds()))
        return 3
    if os.path.exists(os.path.join(ROOT, "content", "HOLD")):
        print("content/HOLD is set")
        return 3
    posted = posted_row(now())
    if posted:
        print("today is posted: %s" % posted.get("dir"))
        return 3
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import day_claim
    if day_claim.cmd_check() != 0:
        return 3                                # posted, or another run holds the claim
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if in_flight(repo):
        print("a 0-daily run is already in flight")
        return 3
    if eligible_count() == 0:
        print("nothing reviewed and eligible")
        return 3
    print("free to dispatch: nothing posted, claim free, nothing in flight, %d eligible"
          % eligible_count())
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "record":
        return cmd_record()
    if cmd == "dispatch-check":
        return cmd_dispatch_check()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
