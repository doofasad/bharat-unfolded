import { NextResponse } from 'next/server';
import { getToken, readRepoFile, writeRepoFile } from '../_lib/github';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const ALLOWED = {
  voice_provider: ['auto', 'kokoro', 'sarvam'],
  kokoro_voice: ['af_heart', 'bf_emma', 'bm_george', 'am_michael', 'hf_alpha'],
  caption_style: ['centered_bold', 'compact_box'],
  caption_size_px: [44, 112, 'int'],
  caption_y: [800, 1300, 'int'],
  credit_y: [1350, 1480, 'int'],
  max_hold_seconds: [1.0, 5.0, 'float'],
  enable_paper_cutout: 'bool',
  enable_overlays: 'bool',
  enable_broll: 'bool',
  enable_sound_cues: 'bool',
  music_volume: [0.0, 0.5, 'float'],
};

export async function POST(req) {
  let body;
  try { body = await req.json(); } catch {
    return NextResponse.json({ error: 'The body must be JSON.' }, { status: 400 });
  }
  const patch = body?.config && typeof body.config === 'object' ? body.config : body;
  if (!patch || typeof patch !== 'object' || Array.isArray(patch)) {
    return NextResponse.json({ error: 'Config object is required.' }, { status: 400 });
  }

  const auth = getToken();
  if (auth.error) return auth.error;

  const res = await readRepoFile('content/production_config.json', auth);
  if (res.error) return res.error;
  let cfg = {};
  if (res.exists && res.text.trim()) {
    try { cfg = JSON.parse(res.text); } catch {
      return NextResponse.json({ error: 'content/production_config.json is not valid JSON.' }, { status: 502 });
    }
  }

  for (const [k, v] of Object.entries(patch)) {
    if (!(k in ALLOWED)) {
      return NextResponse.json({ error: `Unknown config key: ${k}` }, { status: 400 });
    }
    const spec = ALLOWED[k];
    if (spec === 'bool') {
      cfg[k] = Boolean(v);
    } else if (Array.isArray(spec) && typeof spec[0] === 'string') {
      if (!spec.includes(v)) {
        return NextResponse.json({ error: `${k} must be one of: ${spec.join(', ')}` }, { status: 400 });
      }
      cfg[k] = v;
    } else if (Array.isArray(spec)) {
      const num = spec[2] === 'int' ? parseInt(v, 10) : Number(v);
      if (Number.isNaN(num) || num < spec[0] || num > spec[1]) {
        return NextResponse.json({ error: `${k} must be between ${spec[0]} and ${spec[1]}.` }, { status: 400 });
      }
      cfg[k] = num;
    }
  }

  const w = await writeRepoFile('content/production_config.json', JSON.stringify(cfg, null, 2) + '\n', 'ops: update production_config.json from Studio dashboard', res.sha, auth);
  if (w.error) return w.error;
  return NextResponse.json({ ok: true, config: cfg, commit: w.commit, url: w.url });
}
