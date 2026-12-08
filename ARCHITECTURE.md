# Bharat Unfolded - Architecture

## Project identification
- Name: Bharat Unfolded (series on the "Funda Mentality" YouTube Shorts channel)
- Repo: doofasad/bharat-unfolded (private)
- Purpose: Hindi Shorts about India's big engineering projects. New episode = drop script + metadata + scene spec, run stages 1-4, review, run stage 5.
- Stack: Python 3.12 (Pillow, numpy), ffmpeg, Node 22 + HyperFrames 0.10.23 (headless Chrome), GitHub Actions.

## Project structure
```
episodes/NN-name/
  script.json    Hindi lines (~600 chars total). Approved by the owner before voice.
  meta.json      title, facts (2 sources each, source = url + publisher; validate requires
                 2 distinct publishers per fact), photos (author/licence/source/Commons page),
                 music credit, subtitle keywords
  photos_licences.json   per-photo licence record (stage 2 output)
  voice_manifest.json    per-segment text/settings/duration/checksum (stage 3 output)
  scenes.json    one entry per line (+ silent end card): photo, ken-burns, dim, credit, overlay spec
  photos/        licensed stills (committed by stage 2)
  audio/         segN.wav voice lines, 0.92x pace (committed by stage 3)
  durs.json      seconds per line (from stage 3)
  final.mp4      rendered video (artifact of stage 4; committed copy used by stage 5)
assets/
  fonts/         NotoSans-Bold.ttf, NotoSansDevanagari-Bold.ttf (OFL)
  music.mp3      background track ("Documentary" by AtlasAudio, Pixabay Content License)
templates/       format_A..E JSON - scene patterns (map route, diagram, number cards, timeline, stills)
tools/
  validate.py          stage 1 gate
  fetch_photos.py      stage 2
  voice.py             stage 3
  render/engine.py     stage 4a base layer
  render/overlays.py   stage 4b HTML/GSAP overlays
  render/build.py      stage 4c assembly
  make_description.py  YouTube description (sources + credits)
  post.py              stage 5
.github/workflows/1-validate.yml .. 5-post.yml - one workflow per stage
```

## System diagram
```
owner                    GitHub Actions (this repo)                     external
  |                                                                            |
  |-- script+meta+scenes --> [1-validate] --ok--> [2-photos] --> Commons (licence re-check)
  |                              |                     |
  |-- approved=YES ------------> [3-voice] -----------> Sarvam TTS (speaker Shubh)
  |                              |                     |
  |                            [4-render] <------------ Google Fonts CDN (gsap.js at runtime)
  |                              |
  |-- review artifact (final.mp4)                      |
  |-- post=yes ----------------> [5-post] ------------> Apps Script "Shorts Poster"
                                                             |--> Drive Queue --> YouTube (public)
```

## Media sourcing rules (owner directive, Dec 2026)
Priority 1 = official VIDEO footage (PIB / Indian Railways / zonal railway sites, e.g. Southern Railway, RVNL), licence-checked per clip, no PM/ministers/political footage. Priority 2 = photos (same licence rules). Credit on screen + description per item; credit alone is not permission. No news-site scraping, no YouTube downloads, no outside contact. PIB material is free to reproduce with acknowledgment (copyright policy on file in episodes/*/photos_licences.json).

## Core components
- 1-validate: script 450-750 chars; every fact needs 2 distinct sources; every photo needs author/licence/source; music credit. Blocks on failure.
- 2-photos: downloads Commons files listed in meta.json, re-verifies licence against allow-list (CC0, CC BY, CC BY-SA, Public domain, GODL-India), retries on HTTP 429. Writes photos_licences.json per episode: original file URL, Commons page, creator, licence name/version, attribution text, download timestamp, SHA-256 per photo.
- 3-voice: Sarvam bulbul:v3, speaker Shubh, hi-IN, one request per line, pace 0.92x applied with ffmpeg atempo (no regeneration for pace). Writes voice_manifest.json: narration text, Sarvam settings, duration and SHA-256 per segment. If a line's text changes, the segment is flagged stale and the run refuses until the owner re-approves (approved=YES + force=YES regenerates only stale segments). Gate: approved=YES (owner's script approval).
- 4-render: engine.py draws the base layer (ken burns moves, 42 px yellow subtitles on a feathered black box at y=1262, white keywords, per-scene photo credit, 3 s silent end card). overlays.py turns overlay specs (bars, counters, pills, title, stamp, route, diagram) into HTML/GSAP pages rendered to transparent WebM by the HyperFrames CLI. build.py concatenates, places overlays at scene starts, mixes voice + music (0.14 volume), outputs 1080x1920 mp4.
- 4c motion check (tools/motion_check.py, runs inside 4-render after overlays, before assembly): every animated overlay (scherzer/lift/sensor) must show real frame-to-frame motion, and per-scene `overlay.asserts` in scenes.json forbid implausible movement (e.g. no bridge-leaf colour below the waterline y at any sampled timestamp).
- 4d quality gate (tools/quality_gate.py and tools/frame_gate.py (per-scene STRONG/OK/WEAK frame analysis: blur, grey veil, black/frozen frames, static holds, subtitle presence/legibility/progression, overlay motion energy; WEAK blocks), runs inside 4-render after assembly): 1080x1920; audio/video durations match; total == voice + exactly 3s end card; no missing photos/audio; no black frames (scene midpoints sampled); subtitle and credit boxes inside safe margins (renderer constants).
- 5-post: posts final.mp4 + title + description to the Apps Script poster with series=bharat, which uploads to YouTube public at once. Gate: post=yes typed per episode.

## Data stores
- The git repo itself: episodes/* hold every input and intermediate (photos, audio, durations). No database.
- GitHub Actions artifacts: final.mp4 from 4-render for owner review.

## External integrations
- Sarvam TTS API (api.sarvam.ai/text-to-speech) - voice.
- Wikimedia Commons API - photo download + licence metadata.
- Google Apps Script "Shorts Poster" web app - receives the mp4, stores it in a Drive Queue folder, posts to YouTube as public for series=bharat. Title/description ASCII-only (Hindi garbles in URL parameters).
- jsDelivr CDN - gsap.min.js loaded by overlay pages at render time.

## Deployment
- Nothing to deploy. Everything runs as GitHub Actions on ubuntu-latest. ffmpeg is apt-installed per run; Python deps pip-installed per run; HyperFrames via npx.

## Security
- Repo secrets (added by the owner): SARVAM_API_KEY, SHORTS_DRIVE_URL, SHORTS_DRIVE_TOKEN. Used only as env vars, never printed.
- Approval gates: 3-voice requires approved=YES; 5-post requires post=yes. Voice audio is never regenerated silently (force=YES required).
- The poster web app has its own token; the bharat series posts public immediately on upload, so post=yes is the only gate.

## Dev/testing
- Tested: validate passes 01-chenab-bridge and 02-pamban on Actions; 2-photos ran green on Actions; engine.py base layer rendered all 10 Chenab scenes on a runner; overlays.py + hyperframes verified locally (transparent WebM output, visually checked); subtitle/credit frame visually checked.
- Not yet tested end to end: overlays step and assembly on a runner (a 4-render run is in progress); 3-voice (needs script approval + first TTS call); 5-post (needs an approved video).

## Future
- Format D (timeline) overlay type. Format A real map data (OSM). Hindi titles via a base64 paste in the poster. Optional Drive review step before posting.

## Defect registry
- CHECKLIST.md records every defect caught so far (Pamban v1-v7), its root cause, and the automated gate or manual review that now guards it. Extend it with every new defect and, where possible, add an automated check in the same change.

## Glossary
- Scene: one script line plus its visuals; the last scene is the silent end card.
- Overlay: transparent animation layer (WebM) placed over the base photo layer.
- Gate: a workflow input that must be typed exactly (YES / yes) so nothing generates voice or posts without the owner.
