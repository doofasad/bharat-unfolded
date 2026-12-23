// Ask AI: writes a question from the Studio dashboard into coordination/from_niyaz.md.
//
// The token lives in the Vercel project's environment as GH_TOKEN_DASH, falling back to GH_TOKEN
// (fine-grained, this repo only,
// Contents read and write). It is never in the browser: the page posts here and this route does the
// write. Nothing else is written, and nothing is dispatched.
import { NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const OWNER = 'doofasad';
const REPO = 'bharat-unfolded';
const PATH = 'coordination/from_niyaz.md';
const BRANCH = 'main';
const MAX_QUESTION = 2000;

function istStamp() {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata', day: '2-digit', month: 'long', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hour12: false,
  }).formatToParts(new Date()).reduce((acc, p) => { acc[p.type] = p.value; return acc; }, {});
  return `${parts.day} ${parts.month} ${parts.year}, ${parts.hour}:${parts.minute} IST`;
}

export async function POST(req) {
  let body;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: 'The body must be JSON.' }, { status: 400 });
  }

  const question = String(body?.question ?? '').trim();
  const episode = String(body?.episode ?? '').trim().slice(0, 120);
  if (!question) {
    return NextResponse.json({ error: 'The question is empty.' }, { status: 400 });
  }
  if (question.length > MAX_QUESTION) {
    return NextResponse.json(
      { error: `That question is ${question.length} characters; the limit is ${MAX_QUESTION}. Nothing was saved. Shorten it and send again.` },
      { status: 413 },
    );
  }

  // GH_TOKEN_DASH first, then GH_TOKEN: whichever name the project happens to use, no renaming.
  const tokenVar = process.env.GH_TOKEN_DASH ? 'GH_TOKEN_DASH' : 'GH_TOKEN';
  const rawToken = process.env.GH_TOKEN_DASH || process.env.GH_TOKEN || '';
  const token = rawToken.trim();
  if (!token) {
    return NextResponse.json(
      { error: 'Not configured yet: the server has neither GH_TOKEN_DASH nor GH_TOKEN, so nothing was saved.' },
      { status: 503 },
    );
  }

  // What the token looks like, never the token itself: enough to tell a paste problem from a
  // permissions problem without anyone having to share the secret.
  function tokenShape() {
    const prefix = token.startsWith('github_pat_') ? 'github_pat_ (fine-grained)'
      : token.startsWith('ghp_') ? 'ghp_ (classic personal access token)'
      : token.startsWith('gho_') ? 'gho_ (OAuth token)'
      : token.startsWith('ghs_') ? 'ghs_ (app installation token)'
      : 'an unrecognised prefix';
    const notes = [`${token.length} characters`, prefix, `read from ${tokenVar}`];
    if (rawToken !== token) notes.push('it arrived with whitespace around it, which has been trimmed');
    if (/\s/.test(token)) notes.push('it contains whitespace inside the value');
    return notes.join('; ');
  }

  function githubFailure(status, ghMessage, action = 'read the file') {
    const hint = status === 401
      ? 'GitHub did not recognise this token at all (401 is bad credentials, not a permission problem). The value in the server environment needs replacing.'
      : status === 403
        ? 'The token is valid but is not allowed to do this. It needs Contents: read and write on this repository.'
        : status === 404
          ? 'The token cannot see this repository. It needs repository access to it, which is why GitHub answers 404 on a private repo.'
          : `GitHub answered ${status}.`;
    return {
      error: `Could not ${action} ${PATH}: ${hint} GitHub said: ${ghMessage || 'no message'}. Token shape: ${tokenShape()}. Nothing was saved.`,
    };
  }

  const headers = {
    Authorization: `Bearer ${token}`,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
  };
  const url = `https://api.github.com/repos/${OWNER}/${REPO}/contents/${PATH}`;

  let current;
  try {
    const res = await fetch(`${url}?ref=${BRANCH}`, { headers, cache: 'no-store' });
    if (!res.ok) {
      const gh = await res.json().catch(() => ({}));
      return NextResponse.json(githubFailure(res.status, gh.message), { status: 502 });
    }
    current = await res.json();
  } catch {
    return NextResponse.json({ error: 'Could not reach GitHub to read the file.' }, { status: 502 });
  }

  const existing = Buffer.from(current.content || '', 'base64').toString('utf8');
  const entry = `\n## ${istStamp()} - ${episode || 'general'}\n\n**Question:** ${question}\n\n*Asked from the Studio dashboard.*\n`;
  const updated = existing.replace(/\s*$/, '\n') + entry;

  try {
    const res = await fetch(url, {
      method: 'PUT',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: `ask: question on ${episode || 'general'} from the Studio dashboard`,
        content: Buffer.from(updated, 'utf8').toString('base64'),
        sha: current.sha,
        branch: BRANCH,
      }),
    });
    if (!res.ok) {
      const gh = await res.json().catch(() => ({}));
      return NextResponse.json(githubFailure(res.status, gh.message, 'save the question to'), { status: 502 });
    }
    const out = await res.json();
    return NextResponse.json({ ok: true, commit: out?.commit?.sha || null, url: out?.commit?.html_url || null });
  } catch {
    return NextResponse.json({ error: 'Could not reach GitHub to save the question.' }, { status: 502 });
  }
}
