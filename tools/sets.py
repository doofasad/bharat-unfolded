#!/usr/bin/env python3
"""Sets of three, planned before the first one is built.

The owner's chief-of-staff call of 29 Dec 2026, made on the observation that eighteen standalone
videos teach YouTube nothing about who to show the channel to: a subject is planned as a set of
three before any of it is built. The three share one search phrase, one visual library and one
subject, and they link to each other so a viewer who finishes one has somewhere to go.

What this file enforces, and nothing more:

  three     a set is exactly three episodes. Two is a pair, not a set, and the library argument
            does not hold for it.
  phrase    every title in the set carries the set's search phrase word for word, because the
            phrase is what the set is built on. This is the same rule title_gate applies to a
            single episode.
  distinct  the three angles are three different problems, not the same story told three times.
            Two identical angles is the one failure that would make the set worthless.

A set is stored at content/sets/<set_id>.json and read back by the engine, so the episode row can
carry its position, its siblings and the phrase it was built on.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS = os.environ.get("SETS_PATH", os.path.join(ROOT, "content", "sets"))
SIZE = 3


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40] or "set"


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower())).strip()


def check(plan):
    """(problems) for a set plan. An empty list means it may be stored."""
    problems = []
    episodes = (plan or {}).get("episodes") or []
    phrase = (plan or {}).get("phrase") or ""
    if not phrase:
        problems.append("the set has no search phrase, so nothing anchors the three titles")
    if len(episodes) != SIZE:
        problems.append("a set is %d episodes, this plan has %d" % (SIZE, len(episodes)))
    seen = []
    for i, ep in enumerate(episodes, 1):
        title = (ep or {}).get("title") or ""
        angle = (ep or {}).get("angle") or ""
        if not title or not angle:
            problems.append("episode %d has no title or no angle" % i)
            continue
        if phrase and _norm(phrase) not in _norm(title):
            problems.append("episode %d title does not carry the phrase %r" % (i, phrase))
        key = _norm(angle)
        if key in seen:
            problems.append("episode %d repeats another episode's angle" % i)
        seen.append(key)
    return problems


def save(plan):
    problems = check(plan)
    if problems:
        raise ValueError("; ".join(problems))
    set_id = plan.get("set_id") or slugify(plan.get("subject") or plan["phrase"])
    plan = dict(plan, set_id=set_id, size=SIZE)
    for i, ep in enumerate(plan["episodes"], 1):
        ep["position"] = i
        ep["set_id"] = set_id
        ep["phrase"] = plan["phrase"]
        ep["siblings"] = [e["title"] for j, e in enumerate(plan["episodes"], 1) if j != i]
    os.makedirs(SETS, exist_ok=True)
    with open(os.path.join(SETS, set_id + ".json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return plan


def load(set_id):
    path = os.path.join(SETS, set_id + ".json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def for_subject(subject, phrase=""):
    """The planned set whose subject or phrase matches, if there is one."""
    if not os.path.isdir(SETS):
        return None
    want = _norm(subject)
    for name in sorted(os.listdir(SETS)):
        if not name.endswith(".json"):
            continue
        plan = load(name[:-5])
        if not plan:
            continue
        if _norm(plan.get("subject")) == want or (phrase and _norm(plan.get("phrase")) == _norm(phrase)):
            return plan
    return None


def block(plan, position):
    """What one episode's row carries about its set."""
    if not plan:
        return None
    ep = next((e for e in plan["episodes"] if e.get("position") == position), None)
    return {"set_id": plan["set_id"], "position": position, "of": SIZE,
            "phrase": plan.get("phrase"), "siblings": (ep or {}).get("siblings") or []}


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "plan":
        with open(argv[1], encoding="utf-8") as f:
            plan = json.load(f)
        try:
            saved = save(plan)
        except ValueError as exc:
            print("refused: %s" % exc)
            return 3
        print("set %s planned: %d episodes on %r" % (saved["set_id"], len(saved["episodes"]), saved["phrase"]))
        return 0
    if argv[0] == "show":
        plan = load(argv[1])
        if not plan:
            print("no such set")
            return 3
        print(json.dumps(plan, indent=1))
        return 0
    print("unknown command %r" % argv[0])
    return 2


def selftest():
    good = {"subject": "Vande Bharat", "phrase": "vande bharat train", "episodes": [
        {"title": "Vande Bharat Train: why it cannot run at full speed", "angle": "the rails hold it back"},
        {"title": "Vande Bharat Train sleeper: why a day train became a night one", "angle": "a long run changes the train"},
        {"title": "Vande Bharat Train to Kashmir: the bridge that had to carry it", "angle": "the valley line needs an arch"}]}
    assert check(good) == [], check(good)
    two = dict(good, episodes=good["episodes"][:2])
    assert any("3 episodes" in p for p in check(two)), check(two)
    offphrase = json.loads(json.dumps(good))
    offphrase["episodes"][1]["title"] = "The night train that had to be rebuilt"
    assert any("carry the phrase" in p for p in check(offphrase)), check(offphrase)
    same = json.loads(json.dumps(good))
    same["episodes"][2]["angle"] = same["episodes"][0]["angle"]
    assert any("repeats" in p for p in check(same)), check(same)
    nophrase = dict(good, phrase="")
    assert any("no search phrase" in p for p in check(nophrase)), check(nophrase)
    print("sets selftest: three episodes, every title carries the phrase, three different angles, "
          "and a pair or a repeated angle is refused")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
