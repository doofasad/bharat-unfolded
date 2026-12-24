"""The Metropolitan Museum of Art: open-access objects only.

Written against tools/media_provider.py and docs/MEDIA_PROVIDERS.md. The rights come from the
object's own record, never from the image URL and never from the word "free":

  - `isPublicDomain` must be true, and
  - `rightsAndReproduction`, when the record carries one, must not claim a restriction.

Only then is the licence string "CC0", which is what the Met's Open Access programme uses, and the
rights URL is the museum's own open-access statement. An object whose record does not say where its
rights come from is returned with an empty licence and refused by media_provider.accept(), which is
the only place the bar is applied.

Pixel dimensions are not in the object record, so search() reads them from the image header with a
short range request; a candidate whose size cannot be established comes back with width and height
at 0 and is refused downstream rather than guessed at.
"""
import json
import re
import struct
import urllib.error
import urllib.parse
import urllib.request

sys_path = __file__.rsplit("/", 2)[0]
import sys
sys.path.insert(0, sys_path)
from media_provider import ProviderRefused, ProviderUnavailable   # noqa: E402

NAME = "met"
ALLOWED = re.compile(r"^CC0$", re.I)
API = "https://collectionapi.metmuseum.org/public/collection/v1"
SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1.1/search"
RIGHTS = "https://www.metmuseum.org/about-the-met/policies-and-documents/open-access"
UA = {"User-Agent": "bharat-unfolded-pipeline/1.0 (https://github.com/doofasad/bharat-unfolded)"}
RESTRICTED = re.compile(r"copyright|all rights reserved|not public domain|permission|restricted", re.I)
MAX_CANDIDATES = 8


def _get(url, timeout=25):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404):
            raise ProviderRefused("the Met refused %s (HTTP %s)" % (url, e.code))
        raise ProviderUnavailable("the Met answered HTTP %s" % e.code)
    except Exception as e:                          # noqa: BLE001
        raise ProviderUnavailable("the Met could not be reached (%s)" % type(e).__name__)


def _dimensions(url, timeout=20):
    """(width, height) from the image header, or (0, 0) when it cannot be read."""
    try:
        req = urllib.request.Request(url, headers=dict(UA, Range="bytes=0-65535"))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            head = r.read(65536)
    except Exception:                               # noqa: BLE001
        return 0, 0
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", head[16:24])
        return int(w), int(h)
    if head[:2] == b"\xff\xd8":
        i = 2
        while i < len(head) - 9:
            if head[i] != 0xFF:
                i += 1
                continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                return int(w), int(h)
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            length = struct.unpack(">H", head[i + 2:i + 4])[0]
            i += 2 + length
    return 0, 0


def _candidate(obj):
    """A provider candidate from one object record, or None when the record is unusable."""
    image = obj.get("primaryImage") or ""
    if not image:
        return None
    rights = (obj.get("rightsAndReproduction") or "").strip()
    public = obj.get("isPublicDomain") is True
    licence = "CC0" if (public and not RESTRICTED.search(rights)) else ""
    rights_url = rights if rights.startswith("http") else RIGHTS
    credit_line = (obj.get("creditLine") or "").strip()
    author = (obj.get("artistDisplayName") or "Unknown").strip()
    credit = "The Metropolitan Museum of Art"
    if credit_line:
        credit = "%s, %s" % (credit, credit_line)
    width, height = _dimensions(image)
    return {
        "provider": NAME,
        "id": str(obj.get("objectID") or ""),
        "title": (obj.get("title") or "").strip()[:200],
        "page_url": (obj.get("objectURL") or "").strip(),
        "image_url": image,
        "author": author,
        "licence": licence,
        "licence_url": rights_url,
        "credit": "%s (%s)" % (credit, author) if author else credit,
        "width": width,
        "height": height,
        "rights_statement": rights or ("isPublicDomain=true; Met Open Access (CC0)" if public else ""),
    }


def search(query, min_short_side=0, limit=MAX_CANDIDATES):
    """Candidates for a query, largest first. Empty when the Met has nothing to offer."""
    q = urllib.parse.quote((query or "").strip())
    if not q:
        return []
    # v1/search was retired on 2026-10-01; v1.1 is paginated with offset and limit
    found = _get("%s?hasImages=true&limit=%d&q=%s" % (SEARCH, min(40, limit * 5), q))
    ids = (found.get("objectIDs") or [])[:40]
    out = []
    for oid in ids:
        if len(out) >= limit:
            break
        try:
            obj = _get("%s/objects/%s" % (API, oid))
        except (ProviderRefused, ProviderUnavailable):
            continue
        cand = _candidate(obj)
        if not cand:
            continue
        if not cand["licence"]:
            continue                                # not open access: not this provider's business
        if min_short_side and min(cand["width"], cand["height"]) < int(min_short_side):
            continue
        out.append(cand)
    out.sort(key=lambda c: -(c["width"] * c["height"]))
    return out


def fetch(candidate, dest_path):
    """Download the object's own image to dest_path."""
    url = candidate.get("image_url") or ""
    if not url:
        raise ProviderRefused("the candidate carries no image URL")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, \
                open(dest_path, "wb") as f:
            data = r.read(40 * 1024 * 1024)
            f.write(data)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404):
            raise ProviderRefused("the Met refused the image (HTTP %s)" % e.code)
        raise ProviderUnavailable("the Met answered HTTP %s" % e.code)
    except Exception as e:                          # noqa: BLE001
        raise ProviderUnavailable("could not download from the Met (%s)" % type(e).__name__)
    if len(data) < 2000:
        raise ProviderRefused("the Met returned a file too small to be a photograph")
    return dest_path


def licence_of(candidate):
    """(licence, rights url, credit) from the object's own record. Never guessed."""
    return (candidate.get("licence") or "", candidate.get("licence_url") or "",
            candidate.get("credit") or "")
