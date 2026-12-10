"""Two-way sync between the Notion queue page and the repo.

Pull (Notion -> repo): his script edits and his pasted ideas come in. A script block whose text no
longer matches episodes/<slug>/script.json is written back, meta.json gets owner_edited true, and the
writer and the duel are told never to redraft that episode. His words are what gets built.

Push (repo -> Notion): the real status, score and failure reason go out, one block per episode,
newest first, and the ideas block is rewritten to show only what is still waiting.

The page shape this relies on:
  heading_1  Bharat Unfolded queue
  paragraph  the standing note
  heading_2  <slug> · <title>          (one group per episode, newest first)
  paragraph  Status: ...
  code       the script, one line per line
  heading_1  New ideas
  code       his pasted topics, one per line

Usage: python3 tools/notion_sync.py [--pull-only|--push-only] [--page PAGE_ID]
Env: NOTION_API_KEY (repo secret), NOTION_PAGE_ID (fallback for --page)
"""
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EPISODES = os.path.join(ROOT, "episodes")
SEEDS = os.path.join(ROOT, "content", "seeds")
QUEUE = os.path.join(ROOT, "content", "queue.json")
KEY = os.environ.get("NOTION_API_KEY", "")
PAGE = os.environ.get("NOTION_PAGE_ID", "")
API = "https://api.notion.com/v1/"
VERSION = "2022-06-28"
STATUS_HEAD = "Status:"
IDEAS_HEAD = "New ideas"


# ---------------------------------------------------------------- notion
def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Authorization": "Bearer " + KEY,
                                          "Notion-Version": VERSION,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        raise SystemExit("FAIL: notion %s %s -> HTTP %s %s" % (method, path, e.code, detail))


def children(block_id):
    out, cursor = [], None
    while True:
        path = "blocks/%s/children?page_size=100" % block_id
        if cursor:
            path += "&start_cursor=" + cursor
        page = api("GET", path)
        out.extend(page.get("results", []))
        if not page.get("has_more"):
            return out
        cursor = page.get("next_cursor")


def rich_text(block):
    kind = block.get("type", "")
    payload = block.get(kind) or {}
    return "".join(part.get("plain_text", "") for part in (payload.get("rich_text") or []))


def para(text):
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": text[:1900]}}]}}


def code(text):
    return {"object": "block", "type": "code",
            "code": {"rich_text": [{"type": "text", "text": {"content": text[:1900]}}], "language": "plain text"}}


def heading(text, level=2):
    key = "heading_%d" % level
    return {"object": "block", "type": key,
            key: {"rich_text": [{"type": "text", "text": {"content": text[:1900]}}]}}


def set_text(block_id, text, kind):
    body = {kind: {"rich_text": [{"type": "text", "text": {"content": text[:1900]}}]}}
    api("PATCH", "blocks/" + block_id, body)


def append(page_id, blocks, after=None):
    body = {"children": blocks}
    if after:
        body["after"] = after
    return api("PATCH", "blocks/%s/children" % page_id, body)


# ---------------------------------------------------------------- repo
def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def episode_scripts():
    out = {}
    if not os.path.isdir(EPISODES):
        return out
    for name in sorted(os.listdir(EPISODES)):
        script = os.path.join(EPISODES, name, "script.json")
        if os.path.exists(script):
            out[name] = load(script) or []
    return out


def status_line(slug, queue, meta, review):
    entry = next((e for e in queue.get("episodes", []) if os.path.basename(e.get("dir", "")) == slug), {})
    bits = ["Status: %s" % (entry.get("status") or "ready")]
    if review:
        bits.append("review %s/%s" % (review.get("score"), review.get("pass_score", 80)))
    if entry.get("video_url"):
        bits.append(entry["video_url"])
    if entry.get("posted_at"):
        bits.append(entry["posted_at"][:10])
    if meta.get("owner_edited"):
        bits.append("your text, not redrafted")
    if entry.get("note"):
        bits.append(str(entry["note"])[:120])
    return " · ".join(bits)


# ---------------------------------------------------------------- pull
def pull(page_id, queue):
    blocks = children(page_id)
    slug, kind_of = None, {}
    pulled_scripts, ideas, in_ideas = {}, [], False
    for b in blocks:
        t = b.get("type")
        text = rich_text(b).strip()
        if t == "heading_1" and text.lower().startswith(IDEAS_HEAD.lower()):
            in_ideas, slug = True, None
            continue
        if t == "heading_2":
            in_ideas = False
            slug = text.split("·")[0].strip() or None
            continue
        if t == "code":
            if in_ideas:
                ideas = [l.strip() for l in rich_text(b).splitlines() if l.strip()]
            elif slug:
                pulled_scripts[slug] = [l.strip() for l in rich_text(b).splitlines() if l.strip()]
        if t == "paragraph" and text.startswith(STATUS_HEAD) and slug:
            kind_of[slug] = b.get("id")
    return pulled_scripts, ideas


def apply_pull(pulled_scripts, ideas):
    changed, edited = [], []
    for slug, lines in pulled_scripts.items():
        folder = os.path.join(EPISODES, slug)
        script_path = os.path.join(folder, "script.json")
        if not os.path.exists(script_path):
            print("  %s: not an episode in the repo, left alone" % slug)
            continue
        current = load(script_path) or []
        if [l.strip() for l in current] == lines:
            continue
        meta = load(os.path.join(folder, "meta.json"), {}) or {}
        if meta.get("owner_edited") and lines == [l.strip() for l in meta.get("owner_lines", [])]:
            continue
        dump(script_path, lines)
        meta["owner_edited"] = True
        meta["owner_lines"] = lines
        dump(os.path.join(folder, "meta.json"), meta)
        edited.append(slug)
        print("  %s: took his text (%d lines)" % (slug, len(lines)))
    if ideas:
        path = os.path.join(SEEDS, "inbox.txt")
        have = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                have = [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
        new = [l for l in ideas if l not in have]
        if new:
            with open(path, "a", encoding="utf-8") as fh:
                for line in new:
                    fh.write(line + "\n")
            print("  inbox: %d new idea(s) from the page" % len(new))
    return edited


# ---------------------------------------------------------------- push
def push(page_id, queue):
    scripts = episode_scripts()
    blocks = children(page_id)
    have = {}
    slug, in_ideas, ideas_block, top = None, False, None, None
    for b in blocks:
        t, text = b.get("type"), rich_text(b).strip()
        if top is None:
            top = b.get("id")
        if t == "heading_1" and text.lower().startswith(IDEAS_HEAD.lower()):
            in_ideas, slug = True, None
            continue
        if t == "heading_2":
            in_ideas = False
            slug = text.split("·")[0].strip()
            have.setdefault(slug, {})["heading"] = b.get("id")
            continue
        if t == "paragraph" and text.startswith(STATUS_HEAD) and slug:
            have.setdefault(slug, {})["status"] = b.get("id")
        if t == "code" and in_ideas:
            ideas_block = b.get("id")
        elif t == "code" and slug:
            have.setdefault(slug, {})["script"] = b.get("id")

    order = [os.path.basename(e.get("dir", "")) for e in queue.get("episodes", [])]
    order = [s for s in order if s in scripts][::-1]      # newest first
    added, after = 0, top
    for slug in order:
        meta = load(os.path.join(EPISODES, slug, "meta.json"), {}) or {}
        review = load(os.path.join(EPISODES, slug, "review.json"), {}) or {}
        entry = next((e for e in queue.get("episodes", []) if os.path.basename(e.get("dir", "")) == slug), {})
        title = (entry.get("title") or meta.get("title") or slug).split("|")[0].strip()
        status = status_line(slug, queue, meta, review)
        got = have.get(slug)
        if not got:
            made = append(page_id, [heading("%s · %s" % (slug, title), 2), para(status),
                                    code("\n".join(scripts[slug]))], after=after)
            results = made.get("results") or []
            if results:
                after = results[-1].get("id", after)
            added += 1
            continue
        if got.get("status"):
            set_text(got["status"], status, "paragraph")
        if got.get("script") and not meta.get("owner_edited"):
            current = "\n".join(scripts[slug])
            if current != "\n".join(load(os.path.join(EPISODES, slug, "script.json")) or []):
                set_text(got["script"], current, "code")
    inbox = []
    path = os.path.join(SEEDS, "inbox.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            inbox = [l.strip() for l in fh if l.strip() and not l.strip().startswith("#")]
    if ideas_block:
        set_text(ideas_block, "\n".join(inbox) or "(nothing waiting)", "code")
    print("  page: %d new episode block(s), %d idea(s) waiting" % (added, len(inbox)))


def main():
    global PAGE
    if not KEY:
        raise SystemExit("FAIL: NOTION_API_KEY is not set")
    if "--page" in sys.argv:
        PAGE = sys.argv[sys.argv.index("--page") + 1]
    if not PAGE:
        raise SystemExit("FAIL: give --page <notion page id> or set NOTION_PAGE_ID")
    queue = load(QUEUE, {}) or {}
    mode = "both"
    if "--pull-only" in sys.argv:
        mode = "pull"
    if "--push-only" in sys.argv:
        mode = "push"
    if mode in ("both", "pull"):
        scripts, ideas = pull(PAGE, queue)
        print("pull: %d script block(s), %d idea(s) on the page" % (len(scripts), len(ideas)))
        edited = apply_pull(scripts, ideas)
        if edited:
            print("edited by the owner, writer must not redraft: %s" % ", ".join(edited))
    if mode in ("both", "push"):
        push(PAGE, queue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
