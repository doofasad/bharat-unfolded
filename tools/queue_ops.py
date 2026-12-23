#!/usr/bin/env python3
"""Isolated queue & production-config control plane (service road).

Never touches rendering, voicing, or gating; only updates queue.json,
content/next-episode, docs/seed-register.csv, and content/production_config.json.

Usage:
  python3 tools/queue_ops.py prioritize <slug>
  python3 tools/queue_ops.py remove <slug>
  python3 tools/queue_ops.py restore <slug>
  python3 tools/queue_ops.py add-topic <slug> <title> [aliases] [subject_type]
  python3 tools/queue_ops.py set-config '<json>'
"""
import csv
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import episode_state as es

NEXT_PIN = os.path.join(ROOT, "content", "next-episode")
REGISTER = os.path.join(ROOT, "docs", "seed-register.csv")
CONFIG = os.path.join(ROOT, "content", "production_config.json")
FROM_NIYAZ = os.path.join(ROOT, "coordination", "from_niyaz.md")

ALLOWED_CONFIG_KEYS = {
    "voice_provider": ("auto", "kokoro", "sarvam"),
    "kokoro_voice": ("af_heart", "bf_emma", "bm_george", "am_michael", "hf_alpha"),
    "caption_style": ("centered_bold", "compact_box"),
    "caption_size_px": (44, 112),
    "caption_y": (800, 1300),
    "credit_y": (1350, 1480),
    "max_hold_seconds": (1.0, 5.0),
    "enable_paper_cutout": bool,
    "enable_overlays": bool,
    "enable_broll": bool,
    "enable_sound_cues": bool,
    "music_volume": (0.0, 0.5),
}


def _slug(s):
    return os.path.basename(str(s).strip().rstrip("/"))


def prioritize(slug):
    s = _slug(slug)
    q = es.read()
    e = es.find(q, s)
    if not e:
        raise SystemExit(f"FAIL: {s} not in queue.json")
    e.pop("shelved", None)
    es.save(q)
    with open(NEXT_PIN, "w", encoding="utf-8") as f:
        f.write(s + "\n")
    print(f"OK: prioritized {s}")


def remove_from_queue(slug):
    s = _slug(slug)
    q = es.read()
    e = es.find(q, s)
    if not e:
        raise SystemExit(f"FAIL: {s} not in queue.json")
    e["shelved"] = "removed from queue via queue_ops"
    es.save(q)
    if os.path.exists(NEXT_PIN):
        cur = open(NEXT_PIN, encoding="utf-8").read().strip()
        if _slug(cur) == s:
            os.remove(NEXT_PIN)
    print(f"OK: removed {s} from scheduled queue")


def restore(slug):
    s = _slug(slug)
    q = es.read()
    e = es.find(q, s)
    if not e:
        raise SystemExit(f"FAIL: {s} not in queue.json")
    e.pop("shelved", None)
    es.save(q)
    print(f"OK: restored {s} to queue")


def add_topic(slug, title, aliases="", subject_type="other"):
    s = _slug(slug)
    if not s or not title.strip():
        raise SystemExit("FAIL: slug and title are required")
    rows = []
    if os.path.exists(REGISTER):
        with open(REGISTER, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
    if not any(r and r[0] == s for r in rows):
        with open(REGISTER, "a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow([s, title.strip(), aliases.strip(), subject_type.strip() or "other"])
    q = es.read()
    if not es.find(q, s):
        q.setdefault("episodes", []).append({
            "dir": f"episodes/{s}",
            "title": title.strip(),
            "status": "proposed",
            "stages": {"proposed": es.now()},
        })
        es.save(q)
    print(f"OK: added {s} ({title.strip()})")


def set_config(patch_json):
    patch = json.loads(patch_json)
    cfg = json.load(open(CONFIG, encoding="utf-8")) if os.path.exists(CONFIG) else {}
    for k, v in patch.items():
        if k not in ALLOWED_CONFIG_KEYS:
            raise SystemExit(f"FAIL: unknown config key {k!r}")
        spec = ALLOWED_CONFIG_KEYS[k]
        if spec is bool:
            cfg[k] = bool(v)
        elif isinstance(spec, tuple) and isinstance(spec[0], str):
            if v not in spec:
                raise SystemExit(f"FAIL: {k}={v!r} must be one of {spec}")
            cfg[k] = v
        elif isinstance(spec, tuple):
            num = float(v) if isinstance(spec[0], float) else int(v)
            if not spec[0] <= num <= spec[1]:
                raise SystemExit(f"FAIL: {k}={num} outside {spec}")
            cfg[k] = num
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    print("OK: updated production_config.json")


def ask_question(slug, payload_json=None):
    s = _slug(slug)
    raw = payload_json if payload_json is not None else os.environ.get("QUESTION_JSON", "{}")
    payload = json.loads(raw or "{}")
    question = str(payload.get("question") or "").strip()
    if not question:
        raise SystemExit("FAIL: question is required")

    q = es.read()
    live = es.find(q, s) if s else None
    ep = live or payload.get("episode") or {}
    title = ep.get("title") or payload.get("title") or s or "General"
    status = ep.get("status") or payload.get("status") or "unknown"
    blocked_stage = ep.get("blocked_stage") or payload.get("blocked_stage") or ""
    reason = ep.get("reason") or payload.get("reason") or ""
    shelved = ep.get("shelved") or ""
    stages = ep.get("stages") or payload.get("stages") or {}
    age = payload.get("age") or ""

    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    ts = datetime.datetime.now(ist).strftime("%d %B %Y, %H:%M IST")

    stage_lines = []
    for k in ("proposed", "written", "reviewed", "voiced", "built", "posted"):
        v = stages.get(k) or "—"
        stage_lines.append(f"  - `{k}`: {v}")

    entry = [
        "",
        f"## {ts} - {s or 'general'} ({status})",
        "",
        f"**Question:** {question}",
        "",
        "**Episode Context:**",
        f"- **Title:** {title}",
        f"- **Slug:** `{s or '—'}`",
        f"- **Status:** `{status}`" + (f" (blocked at `{blocked_stage}`)" if blocked_stage else ""),
    ]
    if reason:
        entry.append(f"- **Gate / Block Reason:** {reason}")
    if shelved:
        entry.append(f"- **Shelved:** {shelved}")
    if age:
        entry.append(f"- **Dashboard Age:** {age}")
    if payload.get("latest"):
        entry.append(f"- **Latest Activity:** {payload['latest']}")
    if payload.get("started"):
        entry.append(f"- **Current Stage Started:** {payload['started']}")
    entry.append("- **Stage Timestamps:**")
    entry.extend(stage_lines)
    entry.extend([
        "",
        "**Status:** OPEN (awaiting Instinct — answer Niyaz via the Instinct app, then move this entry to `coordination/answered_niyaz.md`).",
        "",
    ])

    os.makedirs(os.path.dirname(FROM_NIYAZ), exist_ok=True)
    with open(FROM_NIYAZ, "a", encoding="utf-8") as f:
        f.write("\n".join(entry))
    print(f"OK: appended question for {s or 'general'} to coordination/from_niyaz.md")


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    if cmd == "prioritize":
        prioritize(sys.argv[2])
    elif cmd == "remove":
        remove_from_queue(sys.argv[2])
    elif cmd == "restore":
        restore(sys.argv[2])
    elif cmd == "add-topic":
        add_topic(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "",
                  sys.argv[4] if len(sys.argv) > 4 else "",
                  sys.argv[5] if len(sys.argv) > 5 else "other")
    elif cmd == "set-config":
        set_config(sys.argv[2])
    elif cmd == "ask-question":
        ask_question(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
