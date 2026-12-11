// Telegram webhook receiver for the Bharat Unfolded bot, deployed on the owner's Vercel.
//
// Why it exists: a GitHub Actions cron can only read Telegram every 15 minutes, and GitHub drops those
// fires, so a button tap could sit unread for hours. A webhook is pushed the moment he taps.
//
// What it does: verifies the request came from Telegram (secret token header), answers 200 immediately
// so Telegram does not retry, and dispatches the 0e-replies workflow with the update passed as an input.
// All the decision logic stays in the repo, in tools/telegram_replies.py; this function only delivers.
//
// Vercel project settings, all free tier:
//   TELEGRAM_WEBHOOK_SECRET  a random string you also give Telegram in setWebhook's secret_token
//   GITHUB_TOKEN             fine-grained token, this repo only, Actions: write
//   GITHUB_REPO              doofasad/bharat-unfolded
//   GITHUB_WORKFLOW          0e-replies.yml

const crypto = require('crypto');

function safeEqual(a, b) {
  const A = Buffer.from(String(a || ''));
  const B = Buffer.from(String(b || ''));
  return A.length === B.length && crypto.timingSafeEqual(A, B);
}

module.exports = async (req, res) => {
  if (req.method !== 'POST') {
    res.status(405).json({ ok: false, error: 'POST only' });
    return;
  }
  const secret = process.env.TELEGRAM_WEBHOOK_SECRET;
  const got = req.headers['x-telegram-bot-api-secret-token'];
  if (!secret || !safeEqual(secret, got)) {
    // A request without the header is not from Telegram. Refuse it and say nothing about why.
    res.status(401).json({ ok: false });
    return;
  }
  const update = req.body || {};
  // Answer Telegram first: an unanswered webhook makes it retry the same update for 24 hours.
  res.status(200).json({ ok: true });

  try {
    const r = await fetch(
      `https://api.github.com/repos/${process.env.GITHUB_REPO}/actions/workflows/${process.env.GITHUB_WORKFLOW}/dispatches`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${process.env.GITHUB_TOKEN}`,
          Accept: 'application/vnd.github+json',
          'Content-Type': 'application/json',
        },
        // The workflow reads the update from this input instead of calling getUpdates.
        body: JSON.stringify({ ref: 'main', inputs: { update: JSON.stringify(update).slice(0, 60000) } }),
      }
    );
    if (!r.ok) {
      console.error('dispatch failed', r.status, (await r.text()).slice(0, 200));
    }
  } catch (e) {
    console.error('dispatch threw', String(e).slice(0, 200));
  }
};
