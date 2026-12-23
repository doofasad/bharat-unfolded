import { NextResponse } from 'next/server';

export const OWNER = 'doofasad';
export const REPO = 'bharat-unfolded';
export const BRANCH = 'main';

export function getToken() {
  const tokenVar = process.env.GH_TOKEN_DASH ? 'GH_TOKEN_DASH' : 'GH_TOKEN';
  const rawToken = process.env.GH_TOKEN_DASH || process.env.GH_TOKEN || '';
  const token = rawToken.trim();
  if (!token) {
    return {
      error: NextResponse.json(
        { error: 'Not configured yet: the server has neither GH_TOKEN_DASH nor GH_TOKEN.' },
        { status: 503 },
      ),
    };
  }

  function tokenShape() {
    const prefix = token.startsWith('github_pat_') ? 'github_pat_ (fine-grained)'
      : token.startsWith('ghp_') ? 'ghp_ (classic personal access token)'
      : token.startsWith('gho_') ? 'gho_ (OAuth token)'
      : token.startsWith('ghs_') ? 'ghs_ (app installation token)'
      : 'an unrecognised prefix';
    const notes = [`${token.length} characters`, prefix, `read from ${tokenVar}`];
    if (rawToken !== token) notes.push('trimmed surrounding whitespace');
    if (/\s/.test(token)) notes.push('contains internal whitespace');
    return notes.join('; ');
  }

  function failure(status, ghMessage, action = 'update', target = 'repository') {
    const hint = status === 401
      ? 'GitHub did not recognise this token (401 bad credentials).'
      : status === 403
        ? 'The token lacks permission for this action (needs Contents: read & write, or Actions: read & write for workflow dispatch).'
        : status === 404
          ? 'The token cannot see this repository or resource.'
          : `GitHub answered ${status}.`;
    return NextResponse.json(
      { error: `Could not ${action} ${target}: ${hint} GitHub said: ${ghMessage || 'no message'}. Token shape: ${tokenShape()}.` },
      { status: 502 },
    );
  }

  const headers = {
    Authorization: `Bearer ${token}`,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
  };

  return { token, headers, failure };
}

export async function readRepoFile(path, auth) {
  const url = `https://api.github.com/repos/${OWNER}/${REPO}/contents/${path}`;
  const res = await fetch(`${url}?ref=${BRANCH}`, { headers: auth.headers, cache: 'no-store' });
  if (res.status === 404) {
    return { exists: false, text: '', sha: null };
  }
  if (!res.ok) {
    const gh = await res.json().catch(() => ({}));
    return { error: auth.failure(res.status, gh.message, 'read', path) };
  }
  const data = await res.json();
  const text = Buffer.from(data.content || '', 'base64').toString('utf8');
  return { exists: true, text, sha: data.sha };
}

export async function writeRepoFile(path, content, message, sha, auth) {
  const url = `https://api.github.com/repos/${OWNER}/${REPO}/contents/${path}`;
  const body = {
    message,
    content: Buffer.from(content, 'utf8').toString('base64'),
    branch: BRANCH,
  };
  if (sha) body.sha = sha;
  const res = await fetch(url, {
    method: 'PUT',
    headers: { ...auth.headers, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const gh = await res.json().catch(() => ({}));
    return { error: auth.failure(res.status, gh.message, 'write', path) };
  }
  const out = await res.json();
  return { ok: true, commit: out?.commit?.sha || null, url: out?.commit?.html_url || null };
}

export function cleanSlug(s) {
  return String(s || '').trim().replace(/\/+$/, '').split('/').pop() || '';
}

export function findEpisode(queueObj, slug) {
  const eps = Array.isArray(queueObj?.episodes) ? queueObj.episodes : [];
  return eps.find((e) => cleanSlug(e.dir || e.slug) === slug);
}

export function istNowISO() {
  const now = new Date();
  const ist = new Date(now.getTime() + 330 * 60000);
  return ist.toISOString().replace(/\.\d{3}Z$/, '+05:30');
}
