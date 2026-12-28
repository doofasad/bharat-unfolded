#!/usr/bin/env python3
"""Which set earned the next slot.

The owner's chief-of-staff call of 29 Dec 2026, and the chief of staff's ranking rule the same
night: rank on average percentage viewed first, with views as the tiebreak. At this channel's
volume returning viewers are close to zero and too noisy to rank anything, and views alone reward
one lucky impression from the feed. Percentage viewed is meaningful even on a hundred views, and it
is the thing the Shorts feed rewards. When returning viewers stop being noise the primary moves to
them, and that switch is a decision to be argued for, not a threshold applied quietly.

Read-only: this asks YouTube for figures and writes a report. It never touches an upload.

Usage:
  python3 tools/set_metrics.py report            # fetch, rank, write content/analytics/sets.json
  python3 tools/set_metrics.py --selftest
"""
import json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("SET_METRICS_PATH", os.path.join(ROOT, "content", "analytics", "sets.json"))
METRICS = ("views", "averageViewDuration", "averageViewPercentage")


def token():
    """An access token from the refresh token the poster already uses."""
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=body, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return data["access_token"], (data.get("scope") or "")


def fetch(video_ids, days=30, access=None):
    """{video_id: {views, averageViewDuration, averageViewPercentage}} for the window."""
    if not video_ids:
        return {}
    if access is None:
        access, scope = token()
        if "yt-analytics" not in scope and "youtube.readonly" not in scope:
            raise PermissionError(
                "the stored token can only do: %s. It cannot read channel figures, so no set can be "
                "ranked until a token with yt-analytics.readonly exists. That needs the owner to "
                "consent once; nothing in this repo can grant it." % (scope or "nothing reported"))
    import datetime
    today = datetime.date.today()
    q = {"ids": "channel==MINE", "startDate": (today - datetime.timedelta(days=days)).isoformat(),
         "endDate": today.isoformat(), "metrics": ",".join(METRICS), "dimensions": "video",
         "filters": "video==" + ",".join(video_ids), "sort": "-views"}
    url = "https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + access})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    rows = {}
    for row in data.get("rows") or []:
        vid = row[0]
        rows[vid] = {"views": int(row[1]), "averageViewDuration": float(row[2]),
                     "averageViewPercentage": float(row[3])}
    return rows


def episode_sets():
    """{episode folder: set id} for every episode that belongs to a planned set."""
    out = {}
    base = os.path.join(ROOT, "episodes")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        for meta in ("meta.json", "seed.json"):
            path = os.path.join(base, name, meta)
            if not os.path.exists(path):
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                continue
            series = (data or {}).get("series") or {}
            if isinstance(series, dict) and series.get("set_id"):
                out[name] = series["set_id"]
                break
    return out


def uploaded():
    """{episode folder: video id} from the upload ledger."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import upload_ledger
        records = upload_ledger.read()
    except Exception:                                    # noqa: BLE001 - no ledger is not a crash
        return {}
    out = {}
    for rec in (records or {}).values() if isinstance(records, dict) else (records or []):
        if not isinstance(rec, dict):
            continue
        vid, ep = rec.get("video_id"), rec.get("episode") or rec.get("folder")
        if vid and ep:
            out[os.path.basename(str(ep).rstrip("/"))] = vid
    return out


def rank(videos, mapping):
    """Rank sets by average percentage viewed, views as the tiebreak.

    videos  {video_id: metrics}
    mapping {episode folder: set id}
    Returns a list of set rows, best first, with the episodes that have figures.
    """
    sets = {}
    for episode, set_id in mapping.items():
        row = sets.setdefault(set_id, {"set_id": set_id, "episodes": []})
        vid = (uploaded_cache or {}).get(episode)
        if vid and vid in videos:
            m = videos[vid]
            row["episodes"].append({"episode": episode, "video_id": vid, **m})
    out = []
    for row in sets.values():
        eps = row["episodes"]
        if not eps:
            out.append({**row, "ranked": False, "why": "no video with figures yet"})
            continue
        pct = sum(e["averageViewPercentage"] for e in eps) / len(eps)
        views = sum(e["views"] for e in eps)
        out.append({**row, "ranked": True, "averageViewPercentage": round(pct, 2), "views": views})
    ranked = sorted([r for r in out if r["ranked"]],
                    key=lambda r: (-r["averageViewPercentage"], -r["views"]))
    return ranked + [r for r in out if not r["ranked"]]


uploaded_cache = {}


def report(days=30, access=None):
    global uploaded_cache
    uploaded_cache = uploaded()
    videos = fetch(list(uploaded_cache.values()), days=days, access=access)
    mapping = episode_sets()
    rows = rank(videos, {ep: sid for ep, sid in mapping.items() if ep in uploaded_cache})
    lines = ["# Set ranking, last %d days" % days, "",
             "Ranked on average percentage viewed, views as the tiebreak.", ""]
    if not rows:
        lines.append("No set has an uploaded episode with figures yet.")
    for i, r in enumerate(rows, 1):
        if not r["ranked"]:
            lines.append("%d. %s: %s" % (i, r["set_id"], r["why"]))
            continue
        lines.append("%d. %s: %.1f%% viewed, %d views, %d episode(s)"
                     % (i, r["set_id"], r["averageViewPercentage"], r["views"], len(r["episodes"])))
        for e in r["episodes"]:
            lines.append("     %s: %.1f%% viewed, %d views" % (e["episode"], e["averageViewPercentage"], e["views"]))
    text = "\n".join(lines)
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"days": days, "sets": rows}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return text


def selftest():
    global uploaded_cache
    videos = {"v1": {"views": 900, "averageViewDuration": 20.0, "averageViewPercentage": 62.0},
              "v2": {"views": 300, "averageViewDuration": 18.0, "averageViewPercentage": 71.0},
              "v3": {"views": 5000, "averageViewDuration": 9.0, "averageViewPercentage": 40.0}}
    mapping = {"ep-a": "set-good", "ep-b": "set-good", "ep-c": "set-loud", "ep-d": "set-nofigures"}
    uploaded_cache = {"ep-a": "v1", "ep-b": "v2", "ep-c": "v3", "ep-d": "v9"}
    rows = rank(videos, mapping)
    assert rows[0]["set_id"] == "set-good", rows
    assert rows[0]["averageViewPercentage"] == 66.5, rows[0]
    assert rows[1]["set_id"] == "set-loud", "more views must not beat a higher percentage viewed"
    assert rows[-1]["set_id"] == "set-nofigures" and not rows[-1]["ranked"], rows[-1]
    # the tiebreak: equal percentage, more views first
    tie = {"a": {"views": 10, "averageViewDuration": 1.0, "averageViewPercentage": 50.0},
           "b": {"views": 99, "averageViewDuration": 1.0, "averageViewPercentage": 50.0}}
    uploaded_cache = {"ep-a": "a", "ep-b": "b"}
    rows2 = rank(tie, {"ep-a": "set-one", "ep-b": "set-two"})
    assert rows2[0]["set_id"] == "set-two", "on equal percentage the views decide"
    print("set metrics selftest: percentage viewed ranks first, views break a tie, a set with no "
          "figures is listed and not ranked")
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if argv and argv[0] == "report":
        days = int(argv[1]) if len(argv) > 1 else 30
        try:
            print(report(days=days))
        except PermissionError as exc:
            print("CANNOT RANK: %s" % exc)
            return 3
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
