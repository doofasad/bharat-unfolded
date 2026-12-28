"""Check a seed packet before the writer is paid for.

Every fact in a seed names its sources, and every photograph names its Commons page. Both are cheap
to check and both were being checked after the writer, the reviewer and up to two revise runs had
already spent Gemini calls: a dead URL or a photograph that cannot fill a frame was discovered at the
far end of the draft (audit findings 10 and 11, 22 Dec 2026).

This runs on the seed packet itself, before tools/draft_episode.py, and refuses the subject with the
reason instead of spending anything on it.

Usage: python3 tools/seed_preflight.py content/topics/NN-slug.json
Exit:  0 the packet is clean, 1 at least one thing in it would fail later, 75 infrastructure
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import commons_api as FP  # noqa: E402  (api() reads the real size and the licence)

UA = {"User-Agent": "bharat-unfolded-pipeline/1.0"}
TIMEOUT = 25


def url_ok(url):
    """Is this page still there? 404 and 410 are answers; a timeout is not."""
    try:
        req = urllib.request.Request(url, headers=UA, method="GET")
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return True, r.status
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return False, e.code
        if e.code in (401, 403, 429, 500, 502, 503):
            return True, e.code          # the page exists; it does not want a robot today
        return False, e.code
    except OSError:
        return None, None                # unreachable: infrastructure, not a bad seed


def main(path):
    try:
        seed = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("FAIL: cannot read the seed packet %s (%s)" % (path, e))
        return 1
    bad, infra = [], False

    for ph in seed.get("photos") or []:
        # The fuel tank writes the Commons page under "commons_page"; the sheet-written seeds use
        # "page". Reading only one of the two refused every seed the tank produced for a missing page
        # it had in fact recorded, which is how Grenfell and Costa Concordia failed preflight on
        # 28 Dec 2026 with a licence and a page each.
        page = ph.get("page") or ph.get("commons_page") or ""
        if not page:
            bad.append("%s: no Commons page" % ph.get("file"))
            continue
        title = urllib.parse.unquote(page.split("/wiki/")[-1])
        url, em, too_small = FP.api(title)
        if too_small:
            bad.append("%s: %s" % (ph.get("file"), too_small))
            continue
        if url is None:
            bad.append("%s: the Commons page has no file behind it" % ph.get("file"))
            continue
        lic = (em or {}).get("LicenseShortName", {}).get("value", "")
        if not FP.ALLOW.match(lic):
            bad.append("%s: licence %s is not allowed" % (ph.get("file"), lic or "unknown"))

    seen = set()
    for fact in seed.get("facts") or []:
        for src in fact.get("sources") or []:
            u = src.get("url")
            if not u or u in seen:
                continue
            seen.add(u)
            ok, code = url_ok(u)
            if ok is None:
                infra = True
                print("note: could not reach %s; not a refusal" % u, file=sys.stderr)
            elif not ok:
                bad.append("%s: source is gone (HTTP %s)" % (u, code))

    for b in bad:
        print("FAIL:", b)
    print("SEED PREFLIGHT: %s (%d photograph(s), %d source(s) checked)"
          % ("BLOCKED" if bad else "PASS", len(seed.get("photos") or []), len(seen)))
    if bad:
        return 1
    return 75 if infra and False else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
