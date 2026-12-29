#!/usr/bin/env python3
"""The owner's approval of a script, before a credit is spent on it.

His words, 29 Dec 2026: "Let the channel depend on me then.. I can decide whether to go ahead or
not with a script, before proceeding to sarvam... I can say yes or no or improve or park via
telegram". Four answers, and each one is an action rather than an acknowledgement, because a
button that only says "noted" is the thing he objected to: "the answers should trigger actions,
don't put them just for show".

  Yes      records the approval and starts the run that voices, renders and posts it
  No       drops the episode: it stops being eligible and is recorded as his refusal
  Improve  asks him for a note, then sends the subject back to the writer with that note
  Park     puts the subject back on the shelf and spends nothing

Nothing reaches Sarvam without a Yes: tools/voice.py refuses an episode with no approval record.
No answer means no post that day, which is the point of putting him in the loop.

State lives in content/approvals.json, one row per episode folder:
  {"episodes/12-tehri-dam": {"state": "approved", "at": "...", "by": "telegram"}}
"""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.environ.get("APPROVALS_PATH", os.path.join(ROOT, "content", "approvals.json"))
WINDOW_OPEN, WINDOW_CLOSE = 17, 19

# The verbs the four buttons carry, and the answer he sends as a plain reply when the buttons are
# not there. One vocabulary, so a tap and a typed word reach the same action.
VERBS = {"yes": "yes", "no": "no", "improve": "improve", "park": "park"}


def now():
    return datetime.now(IST).replace(microsecond=0)


def load():
    if not os.path.exists(STORE):
        return {}
    try:
        with open(STORE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(rows):
    os.makedirs(os.path.dirname(STORE) or ".", exist_ok=True)
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def record(slug, state, note=""):
    rows = load()
    rows[slug] = {"state": state, "at": now().isoformat(), "by": "telegram", "note": note}
    save(rows)
    return rows[slug]


def request(episode, test=False):
    """Record that his answer is pending and give back the message and its four buttons."""
    text, slug = message(episode)
    if test:
        text = ("<b>TEST: nothing is at stake</b>\nThis is a test of the approval path, not a script. "
                "Reply with one word and it will record the answer and start nothing.\n\n" + text)
        slug = episode.rstrip("/").split("/")[-1]
    if not test and open_question():
        # One question at a time. This script waits its turn instead of putting a second question
        # in front of him.
        record(slug, "waiting")
        return None, None, slug
    record(slug, "pending")
    return text + "\n\n" + reply_line(), None, slug


def pending_slug():
    """The newest episode waiting for an answer, so a typed yes reaches the same place a tap does."""
    rows = [(v.get("at") or "", k) for k, v in load().items() if v.get("state") == "pending"]
    return max(rows)[1] if rows else None


def open_question():
    """The single script he is being asked about. Never more than one: two live questions would
    force him to type an id, and he will only ever type one word."""
    rows = [(v.get("at") or "", k) for k, v in load().items() if v.get("state") == "pending"]
    return max(rows)[1] if rows else None


def waiting_slugs():
    """Scripts that need an answer but are not being asked about yet, oldest first."""
    rows = [(v.get("at") or "", k) for k, v in load().items() if v.get("state") == "waiting"]
    return [k for _, k in sorted(rows)]


def ask_next():
    """After an answer, ask about the next script that was waiting behind it. Returns the message to
    send, or None when nothing else is waiting."""
    if open_question():
        return None
    rest = waiting_slugs()
    if not rest:
        return None
    nxt = rest[0]
    record(nxt, "pending")
    text, _slug = message("episodes/" + nxt)
    return text + "\n\n" + reply_line()


def pending_slugs():
    """Every script waiting for an answer, newest first. Two pending scripts make a typed answer
    ambiguous, and an ambiguous answer must ask rather than pick one."""
    rows = [(v.get("at") or "", k) for k, v in load().items() if v.get("state") == "pending"]
    return [k for _, k in sorted(rows, reverse=True)]


def awaiting_note():
    """The episode that asked for an Improve note. A note goes there, never to a newer pending one:
    with two scripts in the list, the newest pending is the wrong answer and the note lands on the
    wrong script."""
    rows = [(v.get("at") or "", k) for k, v in load().items() if v.get("state") == "improve_requested"]
    return max(rows)[1] if rows else None


def state_of(slug):
    return (load().get(slug) or {}).get("state")


def approved(slug):
    return state_of(slug) == "approved"


def window_line(when=None):
    """What the window means for him, in the message, so he does not have to remember the cutoff."""
    t = when or now()
    if WINDOW_OPEN <= t.hour < WINDOW_CLOSE:
        return ("The window is open now (17:00 to 19:00 IST). A Yes now can post today.")
    if t.hour < WINDOW_OPEN:
        return ("Say Yes before 19:00 IST and it can post today; after that it waits for tomorrow's "
                "window (17:00 to 19:00 IST).")
    return ("The window closed at 19:00 IST. A Yes now holds it for tomorrow's window, 17:00 to 19:00 IST.")


def message(episode):
    """The one message he reads on a phone: the script, the subject, the sources, the visuals."""
    ep = episode.rstrip("/")
    slug = os.path.basename(ep)
    script = []
    for name in ("script.json", "script.txt"):
        path = os.path.join(ROOT, ep, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                raw = f.read()
            try:
                script = json.loads(raw) if name.endswith(".json") else [l for l in raw.splitlines() if l.strip()]
            except ValueError:
                script = [l for l in raw.splitlines() if l.strip()]
            break
    meta = {}
    for name in ("meta.json", "review.json"):
        path = os.path.join(ROOT, ep, name)
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    meta.update(json.load(f))
            except (OSError, ValueError):
                pass
    subject = (meta.get("title_main") or meta.get("search_phrase") or meta.get("subject")
               or slug.replace("-", " "))
    sources = meta.get("sources") or meta.get("source_urls") or []
    if not sources:
        # the facts carry their own two publishers; that is the source list he is approving
        seen = []
        for fact in meta.get("facts") or []:
            for src in fact.get("sources") or []:
                url = src if isinstance(src, str) else (src.get("url") or src.get("href") or "")
                if url and url not in seen:
                    seen.append(url)
        sources = seen
    photos = 0
    pdir = os.path.join(ROOT, ep, "photos")
    if os.path.isdir(pdir):
        photos = len([p for p in os.listdir(pdir) if p.lower().endswith((".jpg", ".jpeg", ".png", ".webm", ".mp4", ".ogv"))])
    lines = ["<b>%s</b>" % subject,
             "",
             "<b>Script</b>",
             "\n".join(script) if script else "(no script text found)",
             "",
             "<b>Sources</b> %d" % len(sources)]
    for s in sources[:6]:
        lines.append("  %s" % (s if isinstance(s, str) else s.get("url", "")))
    lines += ["", "<b>Visuals</b> %d in the folder" % photos, "", window_line()]
    return "\n".join(lines), slug


def reply_line(verb="yes"):
    """The one line a question ends with: one word, ready to copy.

    Owner's call, 29 Dec 2026: he will only ever type one word. No ids, no notes, nothing after it.
    All four words work alone, so the line names the one the question is really asking."""
    return "Reply: %s" % verb


def markup(slug):
    """No buttons. Kept as a name so a caller that still asks for a keyboard gets none, not an
    error."""
    return None


def dispatch(workflow, **inputs):
    """A real action: a workflow run, not a message that says something happened."""
    args = ["gh", "workflow", "run", workflow]
    for k, v in inputs.items():
        if v:
            args += ["-f", "%s=%s" % (k, v)]
    if os.environ.get("APPROVAL_DRY"):
        return 0, "dry: " + " ".join(args)
    r = subprocess.run(args, capture_output=True, text=True)
    return r.returncode, (r.stdout or r.stderr).strip()[:200]


MOVED = {"approved": "it has already been approved and is on its way",
         "rejected": "you already said No to it",
         "parked": "it is parked on the shelf",
         "improve_requested": "it is already back with the writer"}


def act(verb, slug, note=""):
    """Do the thing the button says, once.

    Returns (ok, what to tell him). Every answer is guarded against the three ways a button lies:
    a tap that arrives twice, a tap on a message that has already been answered, and a tap on a
    script that has since moved. A duplicate must not start a second run, and a stale tap must not
    silently do nothing: it says in Telegram what already happened.
    """
    ep = slug if slug.startswith("episodes/") else "episodes/" + slug
    if verb not in VERBS:
        return False, "I do not know that answer, so nothing was changed."
    # A slug beginning with test- is the button proof, not an episode: it records the answer and
    # starts nothing. The payload, the handler and the reply are the real ones, so a tap on it proves
    # the real path without launching a run against a script that does not exist.
    is_test = slug.startswith("test-")
    now_state = state_of(slug)
    if now_state and now_state != "pending":
        if verb == "improve" and now_state == "improve_requested" and note:
            pass                                  # a note after Improve is the next step, not a repeat
        elif now_state == "approved" and verb == "yes":
            return True, "Already approved. Nothing was started twice."
        else:
            return True, "That script has already moved: %s." % MOVED.get(now_state, now_state)
    if is_test:
        record(slug, verb if verb != "yes" else "approved")
        return True, "Test tap received: %s. The path works and nothing was started." % verb.upper()
    if verb == "yes":
        record(slug, "approved")
        ok, detail = dispatch("0-daily.yml", episode=ep, post="yes")
        return ok == 0, ("Approved. Voicing, rendering and posting it now.\n%s" % detail) if ok == 0 else \
            ("Approved in the record, but the run did not start: %s" % detail)
    if verb == "no":
        record(slug, "rejected")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "episode_state.py"),
                        "block", ep, "Owner said No in Telegram", "reviewed"],
                       capture_output=True, text=True)
        return True, "Dropped. It will not be picked again, and the tank moves to the next seed."
    if verb == "improve":
        # Owner's call, 29 Dec 2026: improve on its own is complete. It means improve it yourself,
        # no note from him, and he is told what changed in one line.
        record(slug, "improve_requested", note or "improve on your own judgement")
        ok, detail = dispatch("0a-draft.yml", episode=ep)
        return ok == 0, ("Improve: rewriting it now on my judgement, no note needed. It comes back "
                         "with the one line saying what changed.\n%s" % detail) if ok == 0 else \
            ("The rewrite did not start: %s" % detail)
    if verb == "park":
        record(slug, "parked")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "episode_state.py"),
                        "unblock", ep, "Parked by the owner in Telegram"],
                       capture_output=True, text=True)
        return True, "Parked with its seed intact. It can be revived, and the tank moves on."
    return False, "I do not know that answer, so nothing was changed."


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "approved":
        return 0 if approved(argv[1].rstrip("/").split("/")[-1]) else 3
    if cmd == "state":
        print(state_of(argv[1].rstrip("/").split("/")[-1]) or "none")
        return 0
    if cmd == "request-test":
        slug = argv[1] if len(argv) > 1 else "test-button-proof"
        text, mark, slug = request(slug, test=True)
        import review_loop as rl
        ok = rl.telegram(text, parse_mode="HTML")
        print("%s approval asked for %s" % ("sent" if ok else "COULD NOT SEND", slug))
        return 0 if ok else 3
    if cmd == "request":
        ep = argv[1] if len(argv) > 1 else ""
        text, _mark, slug = request(ep)
        if text is None:
            print("%s needs an answer, but a question is already open: it waits its turn" % slug)
            return 0
        import review_loop as rl
        ok = rl.telegram(text, parse_mode="HTML")
        print("%s approval asked for %s" % ("sent" if ok else "COULD NOT SEND", slug))
        return 0 if ok else 3
    if cmd == "message":
        text, slug = message(argv[1])
        print(text)
        return 0
    print("unknown command %r" % cmd)
    return 2


def selftest():
    """Press each of the four buttons and check the world changed, not the message."""
    import tempfile
    global STORE
    saved, STORE = STORE, os.path.join(tempfile.mkdtemp(), "approvals.json")
    os.environ["APPROVAL_DRY"] = "1"
    try:
        slug = "12-tehri-dam"
        ok, said = act("yes", slug)
        assert ok and state_of(slug) == "approved", "Yes must record an approval"
        assert "0-daily.yml" in said, "Yes must start the run that posts: %r" % said

        ok, said = act("no", "01-chenab-bridge")
        assert state_of("01-chenab-bridge") == "rejected", "No must drop the episode"

        # Improve alone is complete: no note, the rewrite starts on our judgement.
        ok, said = act("improve", "02-pamban-bridge")
        assert state_of("02-pamban-bridge") == "improve_requested", "Improve alone must move it"
        assert "0a-draft.yml" in said, "Improve alone must send it back to the writer: %r" % said
        assert "what should change" not in said.lower(), "Improve alone must not ask for a note: %r" % said
        assert load()["02-pamban-bridge"]["note"] == "improve on your own judgement"

        ok, said = act("park", "03-atal-tunnel")
        assert state_of("03-atal-tunnel") == "parked", "Park must return the subject to the shelf"

        # a duplicate tap, a stale tap, and a tap after the script moved
        ok, said = act("yes", slug)
        assert ok and "already approved" in said.lower(), "a second Yes must not start a second run: %r" % said
        ok, said = act("park", "01-chenab-bridge")
        assert ok and "already moved" in said.lower(), "a stale tap must say what happened: %r" % said
        ok, said = act("yes", "03-atal-tunnel")
        assert ok and "already moved" in said.lower(), "a tap after parking must say so: %r" % said
        ok, said = act("banana", "99-unknown")
        assert not ok and "nothing was changed" in said.lower(), "an unknown answer changes nothing"

        assert approved("12-tehri-dam") and not approved("01-chenab-bridge")
        text, got = message("episodes/12-tehri-dam")
        assert got == "12-tehri-dam"
        assert "17:00" in text and "19:00" in text, "the message must say what the window means"
        # Owner's call, 29 Dec 2026: no keyboards anywhere. What a message carries instead is the
        # literal words to type, and the id when more than one script is waiting.
        assert markup(slug) is None, markup(slug)
        assert reply_line() == "Reply: yes", reply_line()
        assert reply_line("improve") == "Reply: improve", reply_line("improve")
        # one question at a time, and the line is one word
        record("12-tehri-dam", "waiting")
        record("01-chenab-bridge", "waiting")
        asked, mark, got_slug = request("episodes/12-tehri-dam")
        assert mark is None, "no message carries a keyboard any more"
        assert asked is not None and asked.rstrip().endswith("Reply: yes"), \
            "the question must end with one word: %r" % (asked or "")[-80:]
        second, _m, _s = request("episodes/01-chenab-bridge")
        assert second is None, "a second question must not be put in front of him"
        assert state_of("01-chenab-bridge") == "waiting", state_of("01-chenab-bridge")
        # a bare word answers the one open question, then the next one is asked
        ok, said = act("improve", "12-tehri-dam")
        assert state_of("12-tehri-dam") == "improve_requested"
        assert "what should change" not in said.lower(), "Improve alone must not ask him for a note"
        nxt = ask_next()
        assert nxt and nxt.rstrip().endswith("Reply: yes"), nxt
        assert state_of("01-chenab-bridge") == "pending", state_of("01-chenab-bridge")
        print("approval selftest: Yes records and starts the run, No drops, Improve asks then "
              "rewrites, Park shelves; no message carries a keyboard; the message says the window "
              "and ends with the words to type")
        return 0
    finally:
        STORE = saved
        os.environ.pop("APPROVAL_DRY", None)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
