# Bharat Unfolded - Architecture

**The rules the gates enforce live in one place: `docs/GATES.md`.** Where this file, the code or a
workflow disagrees with that document, the document is right and the other two change in the same
commit. `tools/gates.py` runs the gates in order for one episode and prints one decision line per
gate, which is what a dry run shows.

## What this is
- A Hindi YouTube Shorts series on India's big engineering projects, published to the owner's own
  "Funda Mentality" channel, made and posted by one scheduled GitHub Actions job in this repo.
- Repo: `doofasad/bharat-unfolded` (private). Owner: the channel owner. Nothing leaves GitHub,
  Google and the two API keys below.
- Stack: Python 3.12 (Pillow, numpy), ffmpeg, Node 22 + HyperFrames 0.10.23 (headless Chrome for
  overlays), GitHub Actions. APIs: Sarvam (writer and voice), Wikimedia Commons (photos).

## The engine in one picture
```
content/seeds/seeds.xlsx          the seed sheet: one row per topic, fillable by the owner,
content/seeds/*.csv               ChatGPT, Claude, Gemini or the pipeline itself
        |  tools/seed_from_sheet.py  (compile)
        v
content/topics/NN-slug.json       one verified seed: facts (2 sources each), photos, title
        |  tools/draft_episode.py    (writer: Sarvam, 9 lines, up to 3 drafts)
        v
episodes/NN-slug/script.json + meta.json + scenes.json
        |
        v
0-daily (cron 30 11 * * * = 17:00 IST, one run a day)
        |
        |  content/HOLD present?  -> stop, nothing built, nothing posted
        |  pick: next ready episode in content/queue.json, else draft the next unused seed
        |
        |  gate 1   validate        facts, sources, photo credits, 450-750 characters
        |  gate 1b  reviewer        score out of 100, pass at 80; under 80 rewrite twice, then park
        |  gate 2   live sources    every source URL fetched, the figure found on the page
        |  photos                    Wikimedia Commons, licence allow-list, credit on screen
        |  voice -> render -> overlays   Sarvam Shubh 0.92x, Ken Burns stills, GSAP overlays
        |  gate 3   motion          every scene moves
        |  assemble final.mp4
        |  gate 4   quality         1080x1920, a/v match, duration, no black frames
        |  gate 5   frame level     subtitles and credits legible and inside the frame
        |
        v
post public at once -> record the URL in content/queue.json -> commit back -> artifact
        |
        any gate fails -> the episode is parked as failed, an issue opens, nothing is posted
```

## The steps, in the order the job runs them

| # | step | what it does | where |
|---|---|---|---|
| 0 | hold switch | if `content/HOLD` exists the run stops here: nothing built, nothing posted | `0-daily.yml` |
| 1 | compile the seed sheet | `seeds.xlsx` + the CSVs become one JSON seed per topic | `tools/seed_from_sheet.py` |
| 2 | pick | next `ready` episode in the queue; if none, draft the next unused seed (exit 4 = nothing left, a green no-op) | `tools/queue.py` |
| 3 | gate 1 | script length, 9 lines, hook, two sources from two publishers per fact, photo credit fields, music credit | `tools/validate.py` |
| 4 | gate 1b reviewer | unsupported claims and changed meanings hold the episode; wording and style are scored out of 100 and pass at 80. Either way the writer rewrites with the reviewer's notes, twice at most; still short, the episode is parked | `tools/review_episode.py`, `tools/revise_episode.py` |
| 5 | gate 2 | every source URL fetched live and the figure found in the page text | `tools/verify_sources.py` |
| 6 | photos | Wikimedia Commons, licence allow-list, author and licence recorded and drawn on screen | `tools/fetch_photos.py` |
| 7 | voice | one Sarvam request per line, speaker Shubh, 0.92x, manifest with a checksum per line. Made once and cached in the repo: a rerun reuses every existing segment and never re-buys a line | `tools/voice.py` |
| 8 | render | base scenes (Ken Burns on stills) then GSAP overlays per scene | `tools/render/engine.py`, `tools/render/overlays.py` |
| 9 | gate 3 | motion energy per scene, overlay motion re-verified before compositing | `tools/motion_check.py` |
| 10 | assemble | scenes + overlays + voice + music + a silent 3 s end card | `tools/render/build.py` |
| 11 | gate 4 | 1080x1920, audio and video match, total = voice + 3 s, no black frame | `tools/quality_gate.py` |
| 12 | gate 5 | subtitle and credit legibility, safe margins, per-scene stills inspected | `tools/frame_gate.py` |
| 13 | post | public at once for this series, then the description with sources and credits | `tools/post.py`, `tools/make_description.py` |
| 14 | record | `posted` plus the URL in the queue, the day stamped in `content/state.json` | `tools/queue.py` |
| 15 | commit back | the episode folder, the queue and the review log are committed to the repo | `0-daily.yml` |
| 16 | failure | content gates park the episode as `failed`; infrastructure steps leave it `ready` and the next run retries; an issue opens either way | `0-daily.yml` |

## The reviewer, and why the score is computed in code
`tools/review_episode.py` runs before any paid work. One Sarvam call compares the numbered lines
with the verified facts and returns a verdict per line. The score is then computed in code from
those verdicts, so the same script always gets the same number:

Hard flags hold the episode whatever it scores, because they are accuracy and copyright rather
than style:

- a figure that is not in the facts, a magnitude in words with no figure, the shape rules;
- `model:drift`: the line changes a fact's meaning (inaugurated vs completed, a date moved to
  another event, a number on the wrong thing);
- `model:unsupported`: a claim no fact backs, including a premise the seed never gave.

The 80 threshold covers wording and style only. Style flags are what the score is made of:

| flag | means | costs |
|---|---|---|
| `model:language` | a line a Hindi narrator would not say | -5 each, 15 max |
| `model:pronunciation`, `pronunciation` | a name, a long compound word or an English word inside a Hindi line that the voice will garble | -5 each, 10 max |
| `mixed_language` | English grammar inside a Hindi line ("north of Manali") | -5 each, 10 max |
| `photo_repeat` | the same photo twice within three scenes | -5 each, 10 max |

`tools/reviewer_selftest.py`, run by the dispatch-only workflow `9-reviewer-selftest`, proves the
gate: known-bad text (completed in the year it was inaugurated, the winter premise) is held, and a
clean script built only from the facts passes.

Verdicts are on the record twice: `episodes/<slug>/review.json` (score, flags, every attempt) and
one line per review in `content/review_log.jsonl`.

## The seed sheet
`content/seeds/seeds.xlsx` is the sheet the owner or another AI fills in: topic, angle, facts with
two sources each, photo candidates, title. `content/seeds/*.csv` are the same rows in git so a
diff shows what changed. `tools/seed_from_sheet.py` compiles them into `content/topics/NN-slug.json`,
which is what the writer reads. `SEED_TEMPLATE.md` is the paste-into-any-AI template, `SEEDS.md`
the researched set, `SCRIPT_GUIDELINES.md` what a script must have.

## Repo layout
```
.github/workflows/
  0-daily.yml        the engine: pick, gate 1, reviewer, gate 2, photos, voice, render, gates 3-5, post
  1-validate.yml .. 5-post.yml   the manual stage path, for an episode built by hand
content/
  seeds/seeds.xlsx, seeds/{episodes,facts,photos}.csv   the seed sheet
  seeds/README.md    how to fill the sheet
  topics/NN-slug.json   compiled seeds, `used` once drafted
  queue.json         ready / posted / failed, with the video URL
  state.json         last post date and link
  review_log.jsonl   one line per reviewer verdict
  HOLD               optional: while this file exists nothing is built or posted
episodes/NN-slug/
  script.json  meta.json  scenes.json      the three files the engine reads
  photos/  photos_licences.json            licensed stills and their record
  audio/  voice_manifest.json  durs.json   voice output and timings
  review.json                              the reviewer's score and flags
  final.mp4                                gitignored; uploaded as the run artifact
assets/            fonts (OFL), music.mp3 ("Documentary" by AtlasAudio, Pixabay Content License)
templates/         format_A..E scene patterns
tools/             every step above, one file per step
ARCHITECTURE.md  AUTOMATION.md  SCRIPT_GUIDELINES.md  SEED_TEMPLATE.md  SEEDS.md  CHECKLIST.md  README.md
```

## Video: where it stands
Episodes are stills today: licensed Commons photos with a Ken Burns move per scene, which is why
gate 3 exists. Moving footage needs clips with reuse terms that allow it; Indian Railways site,
YouTube and social media terms are contradictory or all-rights-reserved, so nothing is pulled from
them. The clip plan (a curated, individually licensed list, PIB and ministry media first) is
written up in Notion and waits on the owner's choice. The pipeline is photos-only until then.

## Cadence, cost, and stopping it
- One run a day at 17:00 IST, `timeout-minutes: 45`, no other schedule.
- Cost per episode is one writer call plus 9 voice calls plus one reviewer call, all on the free
  Sarvam tier; Actions minutes are the only real spend. Notion page "Cost per episode" holds the
  numbers.
- To stop a day, add `content/HOLD`. To stop it entirely, disable `0-daily` in the Actions tab.
  Both are one action and reversible; see AUTOMATION.md.
