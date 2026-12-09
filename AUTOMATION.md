# Bharat Unfolded - unattended daily production

One workflow, `.github/workflows/0-daily.yml`, runs every day at 11:30 UTC (17:00 IST) and
publishes one Short with no approval step. The manual stages (`1-validate` ... `5-post`) are
still there for hands-on episodes; they keep their own approval gates.

## What one run does

0. Compiles `content/seeds/*.csv` into `content/topics/*.json` (`tools/seed_from_sheet.py`).
1. Picks the next episode marked `ready` in `content/queue.json`.
2. If nothing is ready, drafts the next unused seed from `content/topics/` (Sarvam-105B writes
   the nine Hindi lines, but only from the seed's verified facts).
3. If neither exists, the run ends without doing anything and says so in the job summary.
4. Runs, in order: fact and credit gate, live source check (`tools/verify_sources.py` fetches
   both source URLs of every fact and looks for the figure or the quoted sentence), photo
   download with licence check, Sarvam voice,
   base render, overlays, motion gate, assembly, quality gate, frame gate.
5. Posts to the Funda Mentality channel through the Apps Script poster (public at once for
   series `bharat`) and writes the `youtu.be` link into `content/queue.json`.
6. Commits the episode folder and the queue back to the repo.

## When it refuses to post

- Any gate fails. The job stops before the posting step, so nothing goes public.
- The queue has no ready episode and no unused seed.
- Today's slot is already used (`content/state.json` holds the last post date).
- The poster answers `duplicate` for that filename, which means it was already posted.

## What a failure leaves behind

- Content gates (validate, sources, photos, motion, quality, frame): the episode is marked `failed` in
  the queue with the gate name, stays in the repo for a fix, and an issue titled
  "Bharat Unfolded run failed" is opened. The next day moves on to the next episode.
- Infrastructure steps (voice, render, overlays, assembly, post): the episode stays `ready`
  and retries on the next run, so one bad runner night does not burn the queue.
- Later failures comment on the same issue instead of opening a new one.

## Cost per episode

One Sarvam voice call per line (about Rs 2 for a whole episode) and one Sarvam chat call for
the drafting step (about Rs 0.05). Nothing else is paid.

## Daily cadence and runway

`python3 tools/queue.py status` prints ready episodes plus unused seeds, which is the number
of days of runway left. One episode per day means seven a week, so the seeds have to keep up.

## How to stop or slow it

- Actions tab, `0-daily`, "..." menu, Disable workflow.
- Or leave `content/queue.json` without a `ready` episode and `content/topics/` without an
  unused seed; the run then does nothing.
- To change the cadence, edit the `cron:` line (times are UTC: 11:30 UTC is 17:00 IST).

## The seed sheet

`content/seeds/` holds three CSVs (episodes, facts, photos) that anyone can fill: the owner,
ChatGPT, Claude, Gemini or this agent. `SEED_TEMPLATE.md` is the prompt to hand another AI so
its rows come back in the right shape. `content/seeds/README.md` explains the columns.
A row only becomes an episode when it is `ready` and passes the sheet checks and the live
source check, so who filled it does not change what gets published.

## Adding work by hand

- A finished episode: drop `episodes/NN-slug/{script.json,meta.json,scenes.json}` in, then
  `python3 tools/queue.py add episodes/NN-slug "Title"`.
- A future episode: add `content/topics/NN-slug.json` (format in `content/topics/README.md`).
