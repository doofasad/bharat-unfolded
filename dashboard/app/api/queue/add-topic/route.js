import { NextResponse } from 'next/server';
import { cleanSlug, findEpisode, getToken, istNowISO, readRepoFile, writeRepoFile } from '../../_lib/github';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

function csvEscape(v) {
  const s = String(v || '');
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export async function POST(req) {
  let body;
  try { body = await req.json(); } catch {
    return NextResponse.json({ error: 'The body must be JSON.' }, { status: 400 });
  }
  const slug = cleanSlug(body?.slug);
  const title = String(body?.title || '').trim();
  const aliases = String(body?.aliases || '').trim();
  const subjectType = String(body?.subject_type || 'other').trim() || 'other';
  if (!slug || !title) {
    return NextResponse.json({ error: 'Both slug and title are required.' }, { status: 400 });
  }

  const auth = getToken();
  if (auth.error) return auth.error;

  // 1. Append to docs/seed-register.csv if not already present
  const regRes = await readRepoFile('docs/seed-register.csv', auth);
  if (regRes.error) return regRes.error;
  const lines = regRes.text ? regRes.text.split(/\r?\n/) : [];
  const existsInCsv = lines.some((l) => l.split(',')[0].replace(/^"|"$/g, '').trim() === slug);
  if (!existsInCsv) {
    const row = [slug, title, aliases, subjectType].map(csvEscape).join(',');
    const updatedCsv = (regRes.text ? regRes.text.replace(/\s*$/, '\n') : '') + row + '\n';
    const wr = await writeRepoFile('docs/seed-register.csv', updatedCsv, `ops: register ${slug}`, regRes.sha, auth);
    if (wr.error) return wr.error;
  }

  // 2. Add proposed entry to content/queue.json if not already present
  const qRes = await readRepoFile('content/queue.json', auth);
  if (qRes.error) return qRes.error;
  let queue;
  try { queue = JSON.parse(qRes.text); } catch {
    return NextResponse.json({ error: 'content/queue.json is not valid JSON.' }, { status: 502 });
  }
  if (!findEpisode(queue, slug)) {
    queue.episodes = Array.isArray(queue.episodes) ? queue.episodes : [];
    queue.episodes.push({
      dir: `episodes/${slug}`,
      title,
      status: 'proposed',
      stages: { proposed: istNowISO() },
    });
    const wq = await writeRepoFile('content/queue.json', JSON.stringify(queue, null, 2) + '\n', `ops: add ${slug} to queue`, qRes.sha, auth);
    if (wq.error) return wq.error;
    return NextResponse.json({ ok: true, slug, commit: wq.commit, url: wq.url });
  }

  return NextResponse.json({ ok: true, slug, note: 'Already present in queue.json' });
}
