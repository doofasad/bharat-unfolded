# Private Bharat Unfolded timeline

Vercel project root: `dashboard`. Next.js preset. Production branch: `main`. Before deploying, set Deployment Protection to Vercel Authentication, **All Deployments**, including production. Verify that a signed-out browser cannot open the page or `/status.json`. Do not deploy this data to an unprotected project or reconnect the Telegram bot project.

GitHub Actions produces `dashboard/public/status.json` from `content/queue.json` in the same commit as a stage change. Vercel builds the pushed snapshot. The page and static data have no token, secrets, or API calls. Vercel's GitHub App must only be granted the repository `doofasad/bharat-unfolded`.

`npm ci && npm run build` exports the static Next app. `?` means a historical time wasn't recorded, not a failure.
