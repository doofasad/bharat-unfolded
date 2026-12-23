'use client';

import { useEffect, useState } from 'react';
import initialConfig from '../../content/production_config.json';

const REPO = 'doofasad/bharat-unfolded';

export default function Controls({ slugs = [], credits = null }) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState('queue');
  const [pat, setPat] = useState('');
  const [slug, setSlug] = useState(slugs[0] || '');
  const [newSlug, setNewSlug] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [cfg, setCfg] = useState(initialConfig || {});
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const creditLabel = credits
    ? `Sarvam: ₹${credits.balance_left.toFixed(2)} left${credits.days_left != null ? ` (~${credits.days_left}d)` : ''}`
    : 'Sarvam: no anchor';

  useEffect(() => {
    try {
      const saved = localStorage.getItem('bu_gh_pat');
      if (saved) setPat(saved);
    } catch {}
  }, []);

  function savePat(val) {
    setPat(val);
    try { localStorage.setItem('bu_gh_pat', val); } catch {}
  }

  async function dispatch(workflow, inputs) {
    if (!pat.trim()) {
      setMsg('Enter a GitHub PAT (repo + workflow scope) first.');
      return;
    }
    setBusy(true);
    setMsg('Sending...');
    try {
      const res = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${pat.trim()}`,
          Accept: 'application/vnd.github+json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ ref: 'main', inputs }),
      });
      if (res.status === 204) {
        setMsg(`Dispatched ${workflow} (${inputs.action || inputs.episode || 'ok'}).`);
      } else {
        const text = await res.text();
        setMsg(`GitHub ${res.status}: ${text.slice(0, 140)}`);
      }
    } catch (e) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="sr-panel">
      <div className="sr-bar">
        <button type="button" className="sr-toggle" onClick={() => setOpen(!open)}>
          {open ? 'Hide Controls & Style' : 'Controls & Style'}
        </button>
        <span className="sr-msg">{creditLabel} · Kokoro: Free</span>
        {msg ? <span className="sr-msg">{msg}</span> : null}
      </div>
      {open ? (
        <div className="sr-body">
          <div className="sr-row">
            <input
              type="password"
              placeholder="GitHub PAT (saved locally in browser)"
              value={pat}
              onChange={(e) => savePat(e.target.value)}
              className="sr-input"
            />
            <div className="sr-tabs">
              <button type="button" className={tab === 'queue' ? 'active' : ''} onClick={() => setTab('queue')}>Queue</button>
              <button type="button" className={tab === 'style' ? 'active' : ''} onClick={() => setTab('style')}>Video Style</button>
            </div>
          </div>

          {tab === 'queue' ? (
            <div className="sr-grid">
              <div className="sr-card">
                <strong>Episode Actions</strong>
                <input
                  list="bu-slugs"
                  placeholder="Episode slug (e.g. 67-milkmaid-vaccine)"
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  className="sr-input"
                />
                <datalist id="bu-slugs">
                  {slugs.map((s) => <option key={s} value={s} />)}
                </datalist>
                <div className="sr-btns">
                  <button type="button" disabled={busy || !slug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'prioritize', slug })}>Prioritize Next</button>
                  <button type="button" disabled={busy || !slug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'remove', slug })}>Remove</button>
                  <button type="button" disabled={busy || !slug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'restore', slug })}>Restore</button>
                  <button type="button" className="sr-primary" disabled={busy || !slug} onClick={() => dispatch('0-daily.yml', { episode: `episodes/${slug}`, post: 'yes', force: 'yes', window_override: 'yes' })}>Post Now</button>
                </div>
              </div>
              <div className="sr-card">
                <strong>Add New Topic</strong>
                <input placeholder="Slug (e.g. 70-microwave-oven)" value={newSlug} onChange={(e) => setNewSlug(e.target.value)} className="sr-input" />
                <input placeholder="Title (e.g. Microwave Oven: Melted Chocolate)" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} className="sr-input" />
                <button type="button" className="sr-primary" disabled={busy || !newSlug || !newTitle} onClick={() => dispatch('0d-queue-ops.yml', { action: 'add_topic', slug: newSlug, title: newTitle })}>Add to Register & Queue</button>
              </div>
            </div>
          ) : (
            <div className="sr-card">
              <strong>Production Style (`content/production_config.json`) · {creditLabel}</strong>
              <div className="sr-style-grid">
                <label>Voice Provider
                  <select value={cfg.voice_provider || 'auto'} onChange={(e) => setCfg({ ...cfg, voice_provider: e.target.value })}>
                    <option value="auto">auto (Sarvam → Kokoro)</option>
                    <option value="kokoro">kokoro (Free)</option>
                    <option value="sarvam">sarvam</option>
                  </select>
                </label>
                <label>Kokoro Voice
                  <select value={cfg.kokoro_voice || 'af_heart'} onChange={(e) => setCfg({ ...cfg, kokoro_voice: e.target.value })}>
                    <option value="af_heart">af_heart (Warm US Female)</option>
                    <option value="bf_emma">bf_emma (UK Female)</option>
                    <option value="bm_george">bm_george (UK Male)</option>
                    <option value="am_michael">am_michael (US Male)</option>
                  </select>
                </label>
                <label>Caption Size (px)
                  <input type="number" min={44} max={112} value={cfg.caption_size_px ?? 72} onChange={(e) => setCfg({ ...cfg, caption_size_px: Number(e.target.value) })} />
                </label>
                <label>Max Hold (s)
                  <input type="number" step="0.5" min={1.0} max={5.0} value={cfg.max_hold_seconds ?? 2.5} onChange={(e) => setCfg({ ...cfg, max_hold_seconds: Number(e.target.value) })} />
                </label>
                <label>Music Volume
                  <input type="number" step="0.02" min={0} max={0.5} value={cfg.music_volume ?? 0.14} onChange={(e) => setCfg({ ...cfg, music_volume: Number(e.target.value) })} />
                </label>
                <label className="sr-chk"><input type="checkbox" checked={cfg.enable_paper_cutout !== false} onChange={(e) => setCfg({ ...cfg, enable_paper_cutout: e.target.checked })} /> Paper Cutout</label>
                <label className="sr-chk"><input type="checkbox" checked={cfg.enable_overlays !== false} onChange={(e) => setCfg({ ...cfg, enable_overlays: e.target.checked })} /> Chrome Overlays</label>
                <label className="sr-chk"><input type="checkbox" checked={cfg.enable_broll !== false} onChange={(e) => setCfg({ ...cfg, enable_broll: e.target.checked })} /> Video B-Roll</label>
                <label className="sr-chk"><input type="checkbox" checked={cfg.enable_sound_cues !== false} onChange={(e) => setCfg({ ...cfg, enable_sound_cues: e.target.checked })} /> Sound Cues</label>
              </div>
              <button type="button" className="sr-primary" disabled={busy} onClick={() => dispatch('0d-queue-ops.yml', { action: 'set_config', config_json: JSON.stringify(cfg) })}>Save Style Settings</button>
            </div>
          )}
        </div>
      ) : null}
    </section>
  );
}
