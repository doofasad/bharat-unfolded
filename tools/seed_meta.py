"""Write the part of meta.json that the source and photograph checks need, from the seed packet.

verify_sources.py and fetch_photos.py read episodes/<slug>/meta.json, which the writer normally
writes. Running them before the writer (audit finding 10, 22 Dec 2026) means that file has to exist
first, with the same facts and photographs the writer will use, so nothing is checked twice and
nothing is fetched that the episode does not name.

Usage: python3 tools/seed_meta.py content/topics/NN-slug.json episodes/NN-slug
Exit:  0 written or already present, 1 the seed packet cannot be read
"""
import json
import os
import sys


def main(seed_path, episode_dir):
    dest = os.path.join(episode_dir, "meta.json")
    if os.path.exists(dest):
        print("%s already has a meta.json; leaving it alone" % episode_dir)
        return 0
    try:
        seed = json.load(open(seed_path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("FAIL: cannot read the seed packet %s (%s)" % (seed_path, e))
        return 1
    os.makedirs(episode_dir, exist_ok=True)
    json.dump({"title": seed.get("title", ""),
               # the subject the sources have to be about, for the primary-plus-secondary path: the
               # title_main is the short name a page about the subject will carry ("Broad Street")
               "title_main": seed.get("title_main", ""),
               "slug": seed.get("slug", ""),
               "gate_spec_version": seed.get("gate_spec_version", ""),
               "arc": seed.get("arc") or {},
               "facts": seed.get("facts") or [],
               "photos": seed.get("photos") or []},
              open(dest, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("materialised %s from the seed packet" % dest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
