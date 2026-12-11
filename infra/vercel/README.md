# Telegram webhook on Vercel

The bot's buttons need something awake when he taps. GitHub Actions is not awake: `0e-replies` is a
15-minute cron, and GitHub drops those fires, which is why four taps went unanswered on 11 Dec 2026.

This folder holds the receiver. It runs on his Vercel, free tier, and does one thing: verify the request
came from Telegram, answer it, and dispatch the workflow that holds all the logic.

## What he has to do once

1. Create a Vercel project from this repo with root directory `infra/vercel`. Framework preset: Other.
2. Add three environment variables (Project, Settings, Environment Variables):
   - `TELEGRAM_WEBHOOK_SECRET` — any long random string, for example the output of `openssl rand -hex 32`.
   - `GITHUB_TOKEN` — a fine-grained token for `doofasad/bharat-unfolded` only, with Actions: write.
   - `GITHUB_REPO` — `doofasad/bharat-unfolded`, and `GITHUB_WORKFLOW` — `0e-replies.yml`.
3. Deploy, then point Telegram at it, once, from anywhere with curl:
   `curl "https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://<project>.vercel.app/api/telegram&secret_token=<SECRET>"`
4. Confirm with `curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"` — the URL should be there and
   `pending_update_count` should fall to zero.

## What changes when the webhook is on

`getUpdates` stops working (Telegram answers 409) while a webhook is set, so `0e-replies` must read the
update from its `update` input instead of polling. That switch is not made yet: the workflow still polls,
and the webhook is therefore **not** to be set until the input path is tested. Order matters:

1. Drain what is already queued: run `0e-replies` by hand with the webhook unset, confirm the offset moves
   past the pending taps and the messages edit in place.
2. Test the input path with a synthetic update: dispatch `0e-replies` with `update` set to a fake
   callback_query for the owner's chat and confirm it is handled and nothing else is read.
3. Only then set the webhook, and keep a once-an-hour cron as the reconciler in case the function breaks.

## What happens if Vercel lapses

Telegram retries an undelivered webhook for 24 hours and then drops the update. With no webhook set,
the cron keeps working as it does today. So a lapsed Vercel degrades to today's behaviour, not to silence,
provided the webhook is removed rather than left pointing at a dead URL.
