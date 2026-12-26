# Private Bharat Unfolded timeline

**Not a static export since 23 December 2026.** `next.config.mjs` no longer sets `output: 'export'`,
because the dashboard hosts one route handler, `app/api/ask`, which writes an Ask AI question into
`coordination/from_niyaz.md` through the GitHub Contents API. That route reads `GH_TOKEN_DASH`, or `GH_TOKEN` if that is not set, from the
Vercel project's environment (fine-grained, this repo only, Contents read and write); the token is
never in the browser. Without either variable the route answers 503 and saves nothing. Everything else on
the page is still built statically from `public/status.json`, so the status remains baked into each
build.

Vercel project root: `dashboard`. Next.js preset. Production branch: `main`. Before deploying, set Deployment Protection to Vercel Authentication, **All Deployments**, including production. Verify that a signed-out browser cannot open the page or `/status.json`. Do not deploy this data to an unprotected project or reconnect the Telegram bot project.

GitHub Actions produces `dashboard/public/status.json` from `content/queue.json` in the same commit as a stage change. Vercel builds the pushed snapshot. The page and static data have no token, secrets, or API calls. Vercel's GitHub App must only be granted the repository `doofasad/bharat-unfolded`.

`npm ci && npm run build` exports the static Next app. A dash across a historical gap means completion times were not recorded.

## Wabi component contract

Replace `app/Stepper.js` with a default export `Stepper({ episode })`. One object contains `slug`, `title`, `status` (`proposed | built | posted | blocked`), and `stages` with keys `proposed`, `written`, `reviewed`, `voiced`, `built`, `posted`. Each stage is an ISO 8601 timestamp, a `YYYY-MM-DD` date when only the day is known, or `null`. A blocked object also has `reason` and optionally `blocked_stage` (one of the six stage keys). The shell owns page layout, headings, title, counts, episode cards, filtering and data loading. Render only the track, stage times and the blocked reason; no fetching or secrets. The existing visual component is a development placeholder, not approved for deployment.

## Host: GitHub Pages (26 Dec 2026)

The dashboard is a static export served from this repository by GitHub Pages, at
`https://doofasad.github.io/bharat-unfolded/`. There is no server: `next.config.mjs` sets
`output: 'export'` and the base path, and `app/api/` is gone.

What that means in practice:

- **Reads are live.** The first frame is built from `public/status.json`, then the browser fetches
  `content/queue.json` from the repo's raw path and replaces the rows. The header says `LIVE FROM REPO`
  when that succeeded and `LAST BUILD` when it did not.
- **Writes are gone on purpose.** The owner's decision: no GitHub token in the browser, ever. Post now,
  prioritize, restore, remove, save config and add topic no longer exist as controls. The page says
  where writes go (Telegram).
- **Ask AI** opens a prefilled issue in this repository instead of posting to a server route.
