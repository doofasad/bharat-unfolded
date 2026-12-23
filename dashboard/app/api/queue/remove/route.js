import { NextResponse } from 'next/server';
import { cleanSlug, findEpisode, getToken, readRepoFile, writeRepoFile } from '../../_lib/github';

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

  const qRes = await readRepoFile('content/queue.json', auth);
  if (qRes.error) return qRes.error;
  let queue;
  try { queue = JSON.parse(qRes.text); } catch {
    return NextResponse.json({ error: 'content/queue.json is not valid JSON.' }, { status: 502 });
  }
  const ep = findEpisode(queue, slug);
  if (!ep) return NextResponse.json({ error: `${slug} was not found in content/queue.json.` }, { status: 404 });

  ep.shelved = 'removed from queue via Studio dashboard';
  const wq = await writeRepoFile('content/queue.json', JSON.stringify(queue, null, 2) + '\n', `ops: remove ${slug} from scheduled queue`, qRes.sha, auth);
  if (wq.error) return wq.error;

  const nextRes = await readRepoFile('content/next-episode', auth);
  if (!nextRes.error && nextRes.exists && cleanSlug(nextRes.text) === slug) {
    await writeRepoFile('content/next-episode', '', `ops: clear next-episode pin for removed ${slug}`, nextRes.sha, auth);
  }

  return NextResponse.json({ ok: true, slug, commit: wq.commit, url: wq.url });
}
