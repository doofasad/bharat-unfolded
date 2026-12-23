import { NextResponse } from 'next/server';
import { BRANCH, OWNER, REPO, cleanSlug, getToken } from '../_lib/github';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req) {
  let body;
  try { body = await req.json(); } catch {
    return NextResponse.json({ error: 'The body must be JSON.' }, { status: 400 });
  }
  const slug = cleanSlug(body?.slug);
  if (!slug) return NextResponse.json({ error: 'Episode slug is required.' }, { status: 400 });

  const auth = getToken();
  if (auth.error) return auth.error;

  const url = `https://api.github.com/repos/${OWNER}/${REPO}/actions/workflows/0-daily.yml/dispatches`;
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { ...auth.headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ref: BRANCH,
        inputs: {
          episode: `episodes/${slug}`,
          post: 'yes',
          force: 'yes',
          window_override: 'yes',
        },
      }),
    });
    if (res.status === 204) {
      return NextResponse.json({
        ok: true,
        slug,
        url: `https://github.com/${OWNER}/${REPO}/actions/workflows/0-daily.yml`,
      });
    }
    const gh = await res.json().catch(() => ({}));
    return auth.failure(res.status, gh.message, 'dispatch', '0-daily.yml');
  } catch {
    return NextResponse.json({ error: 'Could not reach GitHub Actions to dispatch 0-daily.yml.' }, { status: 502 });
  }
}
