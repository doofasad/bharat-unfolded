"""The gate spec belongs to bharat-unfolded. This reads it, read-only, and pins its version.

The split is the owner's rule: a producer that owns its own gate can loosen it, so the gate stays
with the pipeline. content/gate_spec.json in bharat-unfolded is canonical; docs/GATE_SPEC.md is the
prose with the same version string. This module reads the canonical file - a local checkout if one
is given, otherwise the published raw file - and hands back the spec plus the version the seed must
pin.

A seed is only written against a spec this run actually read. If the published version is newer
than the vendored copy the engine ships, the run stops instead of writing seeds the pipeline will
refuse as stale.
"""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDORED = os.path.join(ROOT, "content", "fuel", "gate_spec.vendored.json")
RAW = ("https://raw.githubusercontent.com/doofasad/bharat-unfolded/main/content/gate_spec.json")
UA = {"User-Agent": "bharat-unfolded-fuel/1.0 (https://github.com/doofasad/bharat-unfolded)"}


class SpecMismatch(Exception):
    """The published spec and the spec this engine was built against disagree."""


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _fetch(url, timeout=20):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return json.load(r)
    except Exception:                          # noqa: BLE001 - not reachable is not a failure
        return None


def load(path=None, url=RAW):
    """(spec, source). source is "local", "published" or "vendored"."""
    if path:
        spec = _read(path)
        if spec:
            return spec, "local"
    published = _fetch(url)
    if published and published.get("version"):
        return published, "published"
    vendored = _read(VENDORED)
    if vendored:
        return vendored, "vendored"
    raise SpecMismatch("no gate spec: content/gate_spec.json is not published yet and no vendored "
                       "copy is present")


def check(spec, source):
    """Refuse to write against a spec that is behind the pipeline's."""
    vendored = _read(VENDORED) or {}
    have, current = spec.get("version"), vendored.get("version")
    if source == "published" and current and have != current:
        raise SpecMismatch("built against spec %s, the pipeline is on %s" % (current, have))
    if not have:
        raise SpecMismatch("the gate spec has no version")
    return have


def main(argv):
    spec, source = load(argv[1] if len(argv) > 1 else None)
    print(json.dumps({"version": check(spec, source), "source": source,
                      "keys": sorted(spec)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
