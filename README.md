# Bharat Unfolded

Hindi Shorts on India's big projects. Free tools only. Episodes queued in `content/queue.json` are made and posted daily by `0-daily` with no approval step, after every gate passes (see AUTOMATION.md); the manual stages below keep their own approval gates.

## Episode flow
1. Topic, then script (about 600 Hindi characters: hook in 3 s, setup, 3 facts with one visual change each, a twist, a closing question) with sources. Approved by the owner before any voice generation.
2. `validate` workflow: fact gate (every number has 2 sources) and credit gate (every photo has author, licence, source).
3. Voice: Sarvam Shubh, one request per line, once per episode, 0.92x pace.
4. Render: format template A (map route), B (diagram), C (number cards), D (timeline), E (licensed stills). Rotate formats.
5. Owner approves the final video. Only then the post step runs.

## Folders
- `templates/` one JSON per visual format
- `episodes/NN-name/` script.json, meta.json (facts + sources, photos + licences, music)
- `tools/` validate.py, fetch_photos.py, voice.py, make_description.py, post.py, render/ (engine.py, overlays.py, build.py)
- See ARCHITECTURE.md for the stage contracts

## Automation
`0-daily` runs every day: it takes the next ready episode in `content/queue.json`, or drafts one from `content/topics/`, runs every gate, and posts. Nothing is published when a gate fails. See AUTOMATION.md.
