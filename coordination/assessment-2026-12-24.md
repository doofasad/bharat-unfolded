# Bharat Unfolded: independent review - 24 December 2026

## Overall impression

The project is unusually well engineered for a solo or two-person content operation. The strongest
parts are the explicit production gates, the immutable source/licence checks, the day-posting claim,
the voice caching, and the written incident history. It has moved beyond a collection of scripts into
a real content-production system.

The weak point is no longer the renderer or a missing gate: it is **runway**. The repository currently
has 16 posted, 43 blocked, and 10 proposed episodes, with **0 ready episodes**. As a result, the
daily system has a healthy machine but almost no fuel. The immediate priority is to turn proposed
and blocked topics into verified, publishable seeds; repeated 0-daily/Notion/Telegram activity should
not outrun that supply constraint.

## Highest-priority recommendations

### 1. Make seed supply the primary KPI

The dashboard and Telegram should show both the number of ready episodes and the number of days of
runway. A ready count of zero should be a critical state, not merely one more dashboard row.

Before adding more episode topics, fix the pipeline that converts subjects into complete seeds:

- classify blocked episodes by root cause;
- keep a small "next 14-day" ready backlog;
- alert before runway reaches 7, 3, and 0 days;
- prevent `proposed` entries that cannot possibly compile from filling the queue;
- add a preflight that reports exactly which fact, change, human stake, photo, and source fields
  are missing.

The 43 blocked entries are evidence of a useful refusal system. They should now feed a recovery queue
with owner or research actions, rather than remain permanent low-value backlog.

### 2. Do not expose mutation as an unauthenticated public API

Vercel Deployment Protection is an important outer layer, but the routes have no application-level
authorization. If protection is changed, previewed, bypassed, or misconfigured, `/api/config`,
`/api/queue/*`, `/api/ask`, and `/api/post` can become publicly callable service-account endpoints.

Recommended minimum:

- enforce a server-side session or signed request on every mutating route;
- keep read-only status public, but require authentication for every POST;
- add CSRF/origin checking;
- add rate limits and audit logging;
- use a least-privilege token: one token for coordination writes, no Actions permission;
- keep `/api/post` disabled until the owner explicitly approves a safer control.

The current `/api/post` route is especially risky because it dispatches `0-daily.yml` with
`force=yes` and `window_override=yes`. The dashboard control is not a quality-gate change, but it
bypasses the one-post-per-day guard and the publishing window. Keep the existing workflow guard as
the source of truth and add a dedicated, confirmation-based post route rather than exposing raw
workflow inputs.

### 3. Add strict dashboard API validation

Several routes need stronger input handling:

- `/api/config` currently does `Boolean(v)`, so `"false"` becomes `true`; `parseInt(v, 10)` also
  accepts partially numeric strings.
- topic slugs should be restricted and length-limited, for example
  `/^[a-z0-9][a-z0-9-]{2,80}$/`; title and aliases need length limits.
- reject unknown/extra fields rather than silently ignoring or coercing values;
- validate JSON exactly before writes;
- return a stable error shape and log a redacted audit event.

### 4. Make repository mutations conflict-safe

The GitHub Contents API writes are optimistic only per file: each route reads an SHA and writes with
it. That catches some races, but not cross-file partial updates:

- adding a topic can write the CSV and then fail when updating the queue;
- prioritize unshelves and separately writes the next-episode pin;
- remove ignores a failure while clearing the pin;
- concurrent Ask AI questions can overwrite each other;
- concurrent dashboard actions can conflict on `queue.json`.

Prefer a serialized mutation endpoint or a small GitHub commit abstraction that retries reads and
writes, and for operations spanning CSV + queue + pin, use one transaction if practical (GitHub
Database API or a single commit). At minimum, document partial-failure behavior and reconcile it
before returning success.

### 5. Reconcile operations documentation

The code and the coordination files reveal that the running workflow has changed faster than its
written descriptions:

- `0-daily.yml` currently schedules one post fire at `10 12 * * *` (17:40 IST);
- older architecture/automation text refers to earlier five-fire and 17:00 schedules;
- the README says 17:00 IST;
- the one-fire comment is intentional because of the Actions minute limit, but the docs must match
  the actual behavior.

Add a generated or self-tested "operational truth" section listing the current cron, watchdog,
post window, guard, and retry behavior. This will prevent another incident from hiding in a stale
diagram.

### 6. Add one end-to-end smoke test for dashboard mutations

The dashboard production build is green, but route behavior is not covered by an E2E suite.
Add tests that verify:

- unauthenticated mutation is refused;
- no token returns 503;
- GitHub 401/403/404 surfaces correctly without leaking a token;
- config `"false"` is not coerced to `true`;
- slug/title validation;
- conflict retries;
- remove/pin consistency;
- Ask AI concurrent writes;
- `/api/post` cannot bypass the window or daily guard.

Mock GitHub for unit tests and use a dedicated disposable repository or feature branch for one
integration test. Do not run live posts in CI.

### 7. Control repository and branch growth

This checkout is about 1.5 GB; the packed Git object count is approximately 623 MB, and there are
64 remote branches. Most coordination branches and proof branches are valuable history but poor
current repository hygiene.

- close/delete merged proof/coordination branches;
- keep 5-10 operational branches, not a permanent branch per agent exchange;
- consider Git LFS or external artifact storage for generated WAV/MP4/broll content;
- keep `final.mp4` and large temporary media out of normal source history;
- add a branch archive/tag policy and an automated stale-branch report.

This is less urgent than runway and mutation safety, but it will materially improve clone and
Actions checkout times.

### 8. Improve observability around no-op and blocked states

The queue currently gives a long per-episode printout but not a compact operational summary.
Add machine-readable status for:

- ready count and oldest ready episode;
- days of runway;
- posted today;
- active claim state;
- blocked count grouped by gate/reason;
- proposed count and preflight failures;
- Vercel deploy status;
- whether required secrets are present without revealing values;
- last successful post and last failed gate.

This should become a small JSON status artifact consumed by dashboard and Telegram, with a clear
timestamp, rather than parsing logs or queue JSON at multiple sites.

## What is already strong

- Source verification, review, licence, render, quality, frame, and post gates are explicit and
  fail closed.
- Voice caching and script checksum protection prevent avoidable paid regeneration.
- The upload ledger and day claim provide strong protection against duplicate posts.
- The repo preserves incident logs and proof data instead of burying failures in CI output.
- Targeted policy, episode-state, licence, source, and seed-gate self-tests pass.
- The dashboard compiles successfully with Next.js 15.5.29 and all seven dynamic API routes.
- Vercel Deployment Protection is designed to keep the Studio private.

## Validation performed

- Dashboard: `npm ci && npm run build` passes; all `/api/*` routes compile.
- Python: full tools tree compiles.
- Episode-state self-test: pass.
- Licence-policy self-test: 30 checks, 0 failures.
- Seed-gate self-test: 8/8 pass.
- Source-verification self-test: 4/4 pass.
- Reviewer self-test could not run because `SARVAM_API_KEY` is not set in this environment.
- Queue: 16 posted, 43 blocked, 10 proposed, 0 ready.
- Git: 64 remote branches; packed repository size about 623 MB.

## 30-day improvement sequence

1. Restore a 14-day ready backlog and make low-runway alerts actionable.
2. Add app-level auth, CSRF/rate limits, and a dedicated safe post confirmation flow.
3. Tighten config and slug validation.
4. Fix conflict-safe, atomic repository updates.
5. Add mutation E2E tests and reconcile stale operational docs.
6. Prune branches and move large generated media out of Git source history.
