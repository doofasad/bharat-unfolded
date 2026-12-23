'use client';

import { useEffect, useMemo, useState } from 'react';
import initialConfig from '../../content/production_config.json';
import ThemeToggle from './theme-toggle';

const REPO = 'doofasad/bharat-unfolded';
const SORT_KEY = 'bharat-sort';
const VIEW_KEY = 'bharat-view';
const PAT_KEY = 'bu_gh_pat';

const STAGES = [
  { key: 'proposed', label: 'Proposed', short: 'PROP' },
  { key: 'written', label: 'Written', short: 'WRIT' },
  { key: 'reviewed', label: 'Reviewed', short: 'REVW' },
  { key: 'voiced', label: 'Voiced', short: 'VOIC' },
  { key: 'built', label: 'Built', short: 'BULT' },
  { key: 'posted', label: 'Posted', short: 'POST' },
];

const SORTS = [
  ['newest', 'Newest activity'],
  ['stuck', 'Longest stuck'],
  ['number', 'Episode #'],
  ['title', 'Title A–Z'],
  ['oldest', 'Oldest activity'],
];

const STATUS_META = {
  posted: { label: 'Posted', cls: 'badge-posted' },
  active: { label: 'In Progress', cls: 'badge-active' },
  proposed: { label: 'Idea', cls: 'badge-idea' },
  blocked: { label: 'Held', cls: 'badge-blocked' },
};

const dateOnlyFmt = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
  year: 'numeric',
});

const dateTimeFmt = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  hour12: true,
});

function formatIST(iso) {
  if (!iso) return '—';
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return iso;
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso.trim())) {
    return dateOnlyFmt.format(new Date(ms));
  }
  return dateTimeFmt.format(new Date(ms));
}

function formatAge(iso, nowMs) {
  if (!iso || !nowMs) return '—';
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return '—';
  const diff = Math.max(0, nowMs - ms);
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins}m`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return `${hrs}h`;
  const days = Math.floor(hrs / 24);
  const remH = hrs % 24;
  return remH ? `${days}d ${remH}h` : `${days}d`;
}

function stageState(row, stageKey) {
  const stages = row.stages || {};
  if (stages[stageKey]) return 'done';
  if (row.status === 'blocked' && row.blocked_stage === stageKey) return 'blocked';
  if (row.status !== 'posted' && row.status !== 'blocked') {
    const firstPending = STAGES.find((s) => !stages[s.key]);
    if (firstPending && firstPending.key === stageKey && STAGES.some((s) => s.key !== 'proposed' && stages[s.key])) {
      return 'active';
    }
  }
  return 'pending';
}

export default function StudioDashboard({ episodes = [], groups = [], credits = null }) {
  const [nowMs, setNowMs] = useState(0);
  const [mainTab, setMainTab] = useState('pipeline'); // pipeline | ops | config
  const [bucket, setBucket] = useState('all');
  const [stageFilter, setStageFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState('newest');
  const [viewMode, setViewMode] = useState('grid'); // grid | table
  const [selectedSlug, setSelectedSlug] = useState(null);
  const [askEpisode, setAskEpisode] = useState(null);
  const [askText, setAskText] = useState('');

  // Service road & GitHub dispatch state
  const [pat, setPat] = useState('');
  const [patOpen, setPatOpen] = useState(false);
  const [busyKey, setBusyKey] = useState('');
  const [toast, setToast] = useState(null);
  const [dispatchLog, setDispatchLog] = useState([]);

  // Add topic form
  const [newSlug, setNewSlug] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [newAliases, setNewAliases] = useState('');
  const [opsSlug, setOpsSlug] = useState(episodes[0]?.slug || '');

  // Production config
  const [cfg, setCfg] = useState(initialConfig || {});

  useEffect(() => {
    setNowMs(Date.now());
    try {
      const s = localStorage.getItem(SORT_KEY);
      if (s && SORTS.some(([id]) => id === s)) setSort(s);
      const v = localStorage.getItem(VIEW_KEY);
      if (v === 'grid' || v === 'table') setViewMode(v);
      const p = localStorage.getItem(PAT_KEY);
      if (p) setPat(p);
    } catch {}
  }, []);

  const savePat = (val) => {
    setPat(val);
    try {
      localStorage.setItem(PAT_KEY, val);
    } catch {}
  };

  const setAndSaveSort = (next) => {
    setSort(next);
    try {
      localStorage.setItem(SORT_KEY, next);
    } catch {}
  };

  const setAndSaveView = (next) => {
    setViewMode(next);
    try {
      localStorage.setItem(VIEW_KEY, next);
    } catch {}
  };

  // Compute KPIs & Funnel
  const stats = useMemo(() => {
    const byBucket = { posted: 0, active: 0, proposed: 0, blocked: 0 };
    const stageCounts = Object.fromEntries(STAGES.map((s) => [s.key, 0]));
    const blockedByStage = {};
    for (const ep of episodes) {
      byBucket[ep.bucket] = (byBucket[ep.bucket] || 0) + 1;
      for (const s of STAGES) {
        if (ep.stages && ep.stages[s.key]) stageCounts[s.key] += 1;
      }
      if (ep.status === 'blocked') {
        const bs = ep.blocked_stage || 'unknown';
        blockedByStage[bs] = (blockedByStage[bs] || 0) + 1;
      }
    }
    const total = episodes.length || 1;
    const pctPosted = Math.round((byBucket.posted / total) * 100);
    return { total: episodes.length, byBucket, stageCounts, blockedByStage, pctPosted };
  }, [episodes]);

  // Filter + sort episodes
  const filteredEpisodes = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = episodes.filter((ep) => {
      if (bucket !== 'all' && ep.bucket !== bucket) return false;
      if (stageFilter !== 'all') {
        const st = stageState(ep, stageFilter);
        if (st !== 'done' && st !== 'blocked' && st !== 'active') return false;
        if (stageFilter === 'blocked' && ep.status !== 'blocked') return false;
      }
      if (q) {
        const hay = `${ep.slug} ${ep.title || ''} ${ep.reason || ''} ${ep.blocked_stage || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const text = (v) => (typeof v === 'string' ? v : '');
    const stuckMs = (ep) => {
      const started = Date.parse(ep.started || '');
      return Number.isNaN(started) || !nowMs ? 0 : Math.max(0, nowMs - started);
    };

    const cmp = {
      newest: (a, b) => text(b.latest).localeCompare(text(a.latest)),
      oldest: (a, b) => text(a.latest).localeCompare(text(b.latest)),
      number: (a, b) => a.number - b.number,
      title: (a, b) => text(a.title).localeCompare(text(b.title), 'en', { sensitivity: 'base' }),
      stuck: (a, b) => stuckMs(b) - stuckMs(a),
    }[sort];

    return [...list].sort(cmp);
  }, [episodes, bucket, stageFilter, query, sort, nowMs]);

  const selectedEpisode = useMemo(
    () => episodes.find((e) => e.slug === selectedSlug) || null,
    [episodes, selectedSlug]
  );

  async function dispatch(workflow, inputs, label) {
    if (!pat.trim()) {
      setPatOpen(true);
      setToast({ ok: false, text: 'Connect your GitHub PAT (repo + workflow scope) to trigger actions.' });
      return;
    }
    const key = `${workflow}:${inputs.action || inputs.episode || 'run'}`;
    setBusyKey(key);
    setToast({ ok: true, text: `Dispatching ${label || workflow}…` });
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
      const ts = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
      if (res.status === 204) {
        const entry = { id: Date.now(), ts, workflow, label: label || inputs.action || workflow, status: '204 Dispatched', ok: true };
        setDispatchLog((prev) => [entry, ...prev].slice(0, 12));
        setToast({
          ok: true,
          text: `Triggered ${entry.label}`,
          href: `https://github.com/${REPO}/actions/workflows/${workflow}`,
        });
      } else {
        const body = await res.text();
        const entry = { id: Date.now(), ts, workflow, label: label || workflow, status: `HTTP ${res.status}`, ok: false };
        setDispatchLog((prev) => [entry, ...prev].slice(0, 12));
        setToast({ ok: false, text: `GitHub ${res.status}: ${body.slice(0, 120)}` });
      }
    } catch (err) {
      setToast({ ok: false, text: `Network error: ${err.message}` });
    } finally {
      setBusyKey('');
    }
  }

  const creditPct = credits ? Math.min(100, Math.max(4, Math.round((credits.days_left / 30) * 100))) : 0;

  return (
    <div className="studio-shell">
      {/* Top Studio Navbar */}
      <header className="topbar">
        <div className="topbar-left">
          <div className="brand-mark" aria-hidden="true">BU</div>
          <div>
            <div className="brand-row">
              <span className="brand-name">BHARAT UNFOLDED</span>
              <span className="env-pill">STUDIO OPS</span>
            </div>
            <p className="brand-sub">Autonomous Shorts Production &amp; Publishing Console · IST</p>
          </div>
        </div>

        <div className="topbar-right">
          <button
            type="button"
            className={`pat-pill ${pat.trim() ? 'pat-connected' : ''}`}
            onClick={() => setPatOpen((v) => !v)}
          >
            <span className="dot" />
            <span>{pat.trim() ? 'GitHub Connected' : 'Connect GitHub PAT'}</span>
          </button>
          <ThemeToggle />
        </div>
      </header>

      {/* Collapsible PAT Bar */}
      {patOpen ? (
        <div className="pat-drawer">
          <div className="pat-drawer-inner">
            <label htmlFor="gh-pat-input" className="pat-label">
              GitHub Fine-Grained / Classic PAT (<code>repo</code> + <code>workflow</code>, stored only in your browser)
            </label>
            <div className="pat-input-row">
              <input
                id="gh-pat-input"
                type="password"
                className="input"
                placeholder="ghp_... or github_pat_..."
                value={pat}
                onChange={(e) => savePat(e.target.value)}
              />
              <button type="button" className="btn-ghost" onClick={() => setPatOpen(false)}>Done</button>
            </div>
          </div>
        </div>
      ) : null}

      {/* Toast Notification */}
      {toast ? (
        <div className={`toast ${toast.ok ? 'toast-ok' : 'toast-err'}`} role="status">
          <span>{toast.text}</span>
          <div className="toast-actions">
            {toast.href ? (
              <a href={toast.href} target="_blank" rel="noreferrer" className="toast-link">
                View Run ↗
              </a>
            ) : null}
            <button type="button" className="toast-close" onClick={() => setToast(null)} aria-label="Dismiss">×</button>
          </div>
        </div>
      ) : null}

      {/* Executive KPI Command Strip */}
      <section className="kpi-grid" aria-label="Pipeline metrics">
        <div className="kpi-card">
          <div className="kpi-label">Published Output</div>
          <div className="kpi-val-row">
            <span className="kpi-val">{stats.byBucket.posted}</span>
            <span className="kpi-unit">/ {stats.total} episodes</span>
          </div>
          <div className="kpi-bar"><span style={{ width: `${stats.pctPosted}%` }} className="kpi-bar-fill fill-green" /></div>
          <div className="kpi-foot">{stats.pctPosted}% catalog shipped</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">In-Flight Pipeline</div>
          <div className="kpi-val-row">
            <span className="kpi-val">{stats.byBucket.active}</span>
            <span className="kpi-unit">active</span>
          </div>
          <div className="kpi-foot">Currently between Written → Built</div>
        </div>

        <div className="kpi-card kpi-alert">
          <div className="kpi-label">Held / Quality Gates</div>
          <div className="kpi-val-row">
            <span className="kpi-val">{stats.byBucket.blocked}</span>
            <span className="kpi-unit">blocked</span>
          </div>
          <div className="kpi-foot">
            {Object.entries(stats.blockedByStage).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'No gate blocks'}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Idea Backlog</div>
          <div className="kpi-val-row">
            <span className="kpi-val">{stats.byBucket.proposed}</span>
            <span className="kpi-unit">seeds</span>
          </div>
          <div className="kpi-foot">~{stats.byBucket.proposed} days queue depth</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Voice Engine &amp; Credits</div>
          <div className="kpi-val-row">
            <span className="kpi-val">{credits ? `₹${credits.balance_left.toFixed(0)}` : 'Free'}</span>
            <span className="kpi-unit">
              {credits && credits.days_left != null ? `~${credits.days_left}d runway` : 'Kokoro ready'}
            </span>
          </div>
          <div className="kpi-bar"><span style={{ width: `${creditPct}%` }} className="kpi-bar-fill fill-cyan" /></div>
          <div className="kpi-foot">
            Mode: <strong>{cfg.voice_provider || 'auto'}</strong> · Kokoro fallback: Free
          </div>
        </div>
      </section>

      {/* 6-Stage Studio Funnel */}
      <section className="funnel-card" aria-label="Stage progression funnel">
        <div className="funnel-head">
          <span className="funnel-title">PRODUCTION PIPELINE FUNNEL</span>
          {stageFilter !== 'all' ? (
            <button type="button" className="btn-link" onClick={() => setStageFilter('all')}>
              Clear stage filter ({stageFilter}) ×
            </button>
          ) : (
            <span className="funnel-hint">Click any stage to filter episodes</span>
          )}
        </div>
        <div className="funnel-steps">
          {STAGES.map((st, idx) => {
            const count = stats.stageCounts[st.key] || 0;
            const active = stageFilter === st.key;
            return (
              <button
                key={st.key}
                type="button"
                className={`funnel-step ${active ? 'funnel-step-active' : ''}`}
                onClick={() => {
                  setStageFilter(active ? 'all' : st.key);
                  setMainTab('pipeline');
                }}
              >
                <div className="funnel-step-top">
                  <span className="funnel-step-idx">0{idx + 1}</span>
                  <span className="funnel-step-label">{st.label}</span>
                </div>
                <div className="funnel-step-count">{count}</div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Primary Studio Navigation Tabs */}
      <nav className="studio-tabs" aria-label="Dashboard sections">
        <button type="button" className={mainTab === 'pipeline' ? 'tab-active' : ''} onClick={() => setMainTab('pipeline')}>
          Pipeline &amp; Episodes <span className="tab-badge">{episodes.length}</span>
        </button>
        <button type="button" className={mainTab === 'ops' ? 'tab-active' : ''} onClick={() => setMainTab('ops')}>
          Service Road &amp; Queue
        </button>
        <button type="button" className={mainTab === 'config' ? 'tab-active' : ''} onClick={() => setMainTab('config')}>
          Studio &amp; Voice Config
        </button>
      </nav>

      {/* TAB 1: PIPELINE & EPISODES */}
      {mainTab === 'pipeline' ? (
        <section className="workspace">
          <div className="toolbar">
            <div className="search-wrap">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
              <input
                type="search"
                className="search-input"
                placeholder="Search title, slug, or gate reason…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>

            <div className="filter-pills" role="tablist" aria-label="Status filter">
              {[
                ['all', 'All', stats.total],
                ['active', 'In Progress', stats.byBucket.active],
                ['blocked', 'Held', stats.byBucket.blocked],
                ['proposed', 'Ideas', stats.byBucket.proposed],
                ['posted', 'Posted', stats.byBucket.posted],
              ].map(([id, label, count]) => (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={bucket === id}
                  className={`pill ${bucket === id ? 'pill-active' : ''}`}
                  onClick={() => setBucket(id)}
                >
                  <span>{label}</span>
                  <span className="pill-count">{count}</span>
                </button>
              ))}
            </div>

            <div className="toolbar-right">
              <select
                className="select-compact"
                aria-label="Sort episodes"
                value={sort}
                onChange={(e) => setAndSaveSort(e.target.value)}
              >
                {SORTS.map(([id, label]) => (
                  <option key={id} value={id}>{label}</option>
                ))}
              </select>

              <div className="view-switch" role="group" aria-label="View mode">
                <button
                  type="button"
                  className={viewMode === 'grid' ? 'active' : ''}
                  onClick={() => setAndSaveView('grid')}
                  title="Card Grid"
                >
                  Grid
                </button>
                <button
                  type="button"
                  className={viewMode === 'table' ? 'active' : ''}
                  onClick={() => setAndSaveView('table')}
                  title="Operations Table"
                >
                  Table
                </button>
              </div>
            </div>
          </div>

          {filteredEpisodes.length === 0 ? (
            <div className="empty-state">
              No episodes match your current filter.{' '}
              <button type="button" className="btn-link" onClick={() => { setBucket('all'); setStageFilter('all'); setQuery(''); }}>
                Reset filters
              </button>
            </div>
          ) : viewMode === 'grid' ? (
            <div className="episode-grid">
              {filteredEpisodes.map((ep) => {
                const sm = STATUS_META[ep.bucket] || STATUS_META.proposed;
                return (
                  <article key={ep.slug} className={`ep-card ${ep.status === 'blocked' ? 'ep-card-blocked' : ''}`}>
                    <div className="ep-card-top">
                      <span className="ep-slug">{ep.slug}</span>
                      <span className={`badge ${sm.cls}`}>{sm.label}</span>
                    </div>

                    <h3 className="ep-title" onClick={() => setSelectedSlug(ep.slug)}>
                      {ep.title}
                    </h3>

                    {/* 6-Stage Horizontal Micro-Pipeline */}
                    <div className="micro-pipe" aria-label="Stage progress">
                      {STAGES.map((st) => {
                        const state = stageState(ep, st.key);
                        return (
                          <div key={st.key} className={`micro-node node-${state}`} title={`${st.label}: ${formatIST(ep.stages?.[st.key])}`}>
                            <span className="micro-dot" />
                            <span className="micro-lbl">{st.short}</span>
                          </div>
                        );
                      })}
                    </div>

                    {ep.reason ? (
                      <div className="ep-reason" title={ep.reason}>
                        <strong>{ep.blocked_stage || 'Gate'}:</strong> {ep.reason}
                      </div>
                    ) : null}

                    <div className="ep-card-foot">
                      <span className="ep-age">
                        {ep.latest ? `Updated ${formatAge(ep.latest, nowMs)} ago` : 'Not started'}
                      </span>
                      <div className="ep-actions">
                        <button
                          type="button"
                          className="btn-xs btn-xs-ai"
                          title="Ask Instinct about this video"
                          onClick={() => { setAskEpisode(ep); setAskText(''); }}
                        >
                          AI
                        </button>
                        <button type="button" className="btn-xs" onClick={() => setSelectedSlug(ep.slug)}>
                          Inspect
                        </button>
                        {ep.status !== 'posted' ? (
                          <button
                            type="button"
                            className="btn-xs"
                            disabled={!!busyKey}
                            onClick={() => dispatch('0d-queue-ops.yml', { action: 'prioritize', slug: ep.slug }, `Prioritize ${ep.slug}`)}
                          >
                            Prioritize
                          </button>
                        ) : null}
                        {ep.status === 'blocked' ? (
                          <button
                            type="button"
                            className="btn-xs btn-xs-accent"
                            disabled={!!busyKey}
                            onClick={() => dispatch('0d-queue-ops.yml', { action: 'restore', slug: ep.slug }, `Restore ${ep.slug}`)}
                          >
                            Restore
                          </button>
                        ) : null}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="table-wrap">
              <table className="ops-table">
                <thead>
                  <tr>
                    <th>Episode</th>
                    <th>Status</th>
                    <th>Pipeline (Prop → Post)</th>
                    <th>Age</th>
                    <th>Gate / Note</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredEpisodes.map((ep) => {
                    const sm = STATUS_META[ep.bucket] || STATUS_META.proposed;
                    return (
                      <tr key={ep.slug}>
                        <td>
                          <button type="button" className="table-title-btn" onClick={() => setSelectedSlug(ep.slug)}>
                            {ep.title}
                          </button>
                          <div className="ep-slug">{ep.slug}</div>
                        </td>
                        <td><span className={`badge ${sm.cls}`}>{sm.label}</span></td>
                        <td>
                          <div className="table-dots">
                            {STAGES.map((st) => (
                              <span
                                key={st.key}
                                className={`tdot node-${stageState(ep, st.key)}`}
                                title={`${st.label}: ${formatIST(ep.stages?.[st.key])}`}
                              />
                            ))}
                          </div>
                        </td>
                        <td className="mono-cell">{ep.latest ? formatAge(ep.latest, nowMs) : '—'}</td>
                        <td className="reason-cell">{ep.reason || '—'}</td>
                        <td>
                          <div className="ep-actions">
                            <button
                              type="button"
                              className="btn-xs btn-xs-ai"
                              title="Ask Instinct about this video"
                              onClick={() => { setAskEpisode(ep); setAskText(''); }}
                            >
                              AI
                            </button>
                            <button type="button" className="btn-xs" onClick={() => setSelectedSlug(ep.slug)}>Inspect</button>
                            {ep.status !== 'posted' ? (
                              <button
                                type="button"
                                className="btn-xs"
                                disabled={!!busyKey}
                                onClick={() => dispatch('0d-queue-ops.yml', { action: 'prioritize', slug: ep.slug }, `Prioritize ${ep.slug}`)}
                              >
                                Prioritize
                              </button>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : null}

      {/* TAB 2: SERVICE ROAD & QUEUE OPS */}
      {mainTab === 'ops' ? (
        <section className="ops-grid">
          <div className="panel-card">
            <h2 className="panel-title">Episode Queue Controls</h2>
            <p className="panel-desc">
              Manually steer the autonomous queue via <code>0d-queue-ops.yml</code> or trigger an immediate build &amp; upload via <code>0-daily.yml</code>.
            </p>
            <label className="field-label" htmlFor="ops-slug-select">Target Episode</label>
            <input
              id="ops-slug-select"
              list="studio-slugs"
              className="input"
              value={opsSlug}
              onChange={(e) => setOpsSlug(e.target.value)}
              placeholder="e.g. 67-milkmaid-vaccine"
            />
            <datalist id="studio-slugs">
              {episodes.map((e) => <option key={e.slug} value={e.slug}>{e.title}</option>)}
            </datalist>

            <div className="btn-cluster">
              <button type="button" className="btn-secondary" disabled={!!busyKey || !opsSlug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'prioritize', slug: opsSlug }, `Prioritize ${opsSlug}`)}>
                Prioritize Next
              </button>
              <button type="button" className="btn-secondary" disabled={!!busyKey || !opsSlug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'restore', slug: opsSlug }, `Restore ${opsSlug}`)}>
                Restore to Queue
              </button>
              <button type="button" className="btn-secondary" disabled={!!busyKey || !opsSlug} onClick={() => dispatch('0d-queue-ops.yml', { action: 'remove', slug: opsSlug }, `Remove ${opsSlug}`)}>
                Remove / Park
              </button>
              <button type="button" className="btn-primary" disabled={!!busyKey || !opsSlug} onClick={() => dispatch('0-daily.yml', { episode: `episodes/${opsSlug}`, post: 'yes', force: 'yes', window_override: 'yes' }, `Post Now: ${opsSlug}`)}>
                Force Build &amp; Post Now
              </button>
            </div>
          </div>

          <div className="panel-card">
            <h2 className="panel-title">Inject New Topic (Seed Register)</h2>
            <p className="panel-desc">
              Add a new story directly into <code>docs/seed-register.csv</code> and <code>content/queue.json</code>.
            </p>
            <div className="form-stack">
              <label className="field-label">Slug</label>
              <input className="input" placeholder="e.g. 70-microwave-oven" value={newSlug} onChange={(e) => setNewSlug(e.target.value)} />
              <label className="field-label">Title</label>
              <input className="input" placeholder="e.g. Microwave Oven: The Melted Chocolate Bar" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} />
              <label className="field-label">Aliases (optional)</label>
              <input className="input" placeholder="Percy Spencer, radar magnetron" value={newAliases} onChange={(e) => setNewAliases(e.target.value)} />
              <button
                type="button"
                className="btn-primary"
                disabled={!!busyKey || !newSlug.trim() || !newTitle.trim()}
                onClick={() => dispatch('0d-queue-ops.yml', { action: 'add_topic', slug: newSlug.trim(), title: newTitle.trim(), aliases: newAliases.trim() }, `Add ${newSlug}`)}
              >
                Add to Register &amp; Queue
              </button>
            </div>
          </div>

          <div className="panel-card panel-wide">
            <h2 className="panel-title">Session Dispatch Log</h2>
            {dispatchLog.length === 0 ? (
              <p className="panel-desc">No manual dispatches triggered in this browser session yet.</p>
            ) : (
              <ul className="log-list">
                {dispatchLog.map((item) => (
                  <li key={item.id} className="log-item">
                    <span className="mono-cell">{item.ts}</span>
                    <span>{item.label}</span>
                    <span className={`badge ${item.ok ? 'badge-posted' : 'badge-blocked'}`}>{item.status}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      ) : null}

      {/* TAB 3: STUDIO & VOICE CONFIG */}
      {mainTab === 'config' ? (
        <section className="ops-grid">
          <div className="panel-card">
            <h2 className="panel-title">Voice &amp; Audio Engine</h2>
            <p className="panel-desc">
              Configure TTS provider and audio mix in <code>content/production_config.json</code>.
            </p>
            <div className="form-stack">
              <label className="field-label">Voice Provider</label>
              <select className="input" value={cfg.voice_provider || 'auto'} onChange={(e) => setCfg({ ...cfg, voice_provider: e.target.value })}>
                <option value="auto">auto (Sarvam → Kokoro fallback)</option>
                <option value="kokoro">kokoro (100% Free Local TTS)</option>
                <option value="sarvam">sarvam (Paid Cloud TTS)</option>
              </select>

              <label className="field-label">Kokoro Voice Profile</label>
              <select className="input" value={cfg.kokoro_voice || 'af_heart'} onChange={(e) => setCfg({ ...cfg, kokoro_voice: e.target.value })}>
                <option value="af_heart">af_heart (Warm US Female)</option>
                <option value="bf_emma">bf_emma (UK Female)</option>
                <option value="bm_george">bm_george (UK Male)</option>
                <option value="am_michael">am_michael (US Male)</option>
              </select>

              <label className="field-label">Music Bed Volume ({(cfg.music_volume ?? 0.14).toFixed(2)})</label>
              <input type="range" min={0} max={0.4} step={0.02} value={cfg.music_volume ?? 0.14} onChange={(e) => setCfg({ ...cfg, music_volume: Number(e.target.value) })} />

              <div className="credit-box">
                <div><strong>Sarvam Balance:</strong> {credits ? `₹${credits.balance_left.toFixed(2)}` : 'No anchor'}</div>
                <div><strong>Runway:</strong> {credits && credits.days_left != null ? `~${credits.days_left} days` : '—'}</div>
                <div><strong>Kokoro:</strong> Unlimited / Free</div>
              </div>
            </div>
          </div>

          <div className="panel-card">
            <h2 className="panel-title">Visual Director &amp; Motion</h2>
            <p className="panel-desc">
              Control pacing, typography, and visual layers applied by <code>visual_director.py</code> &amp; <code>engine.py</code>.
            </p>
            <div className="form-stack">
              <label className="field-label">Caption Size ({cfg.caption_size_px ?? 72} px)</label>
              <input type="range" min={44} max={112} step={2} value={cfg.caption_size_px ?? 72} onChange={(e) => setCfg({ ...cfg, caption_size_px: Number(e.target.value) })} />

              <label className="field-label">Max Scene Hold ({(cfg.max_hold_seconds ?? 2.5).toFixed(1)} s)</label>
              <input type="range" min={1.0} max={5.0} step={0.5} value={cfg.max_hold_seconds ?? 2.5} onChange={(e) => setCfg({ ...cfg, max_hold_seconds: Number(e.target.value) })} />

              <div className="toggle-grid">
                {[
                  ['enable_paper_cutout', 'Paper Cutout Frames'],
                  ['enable_overlays', 'GSAP Chrome Overlays'],
                  ['enable_broll', 'Video B-Roll Clips'],
                  ['enable_sound_cues', 'Procedural SFX Cues'],
                ].map(([key, label]) => (
                  <label key={key} className="switch-row">
                    <input type="checkbox" checked={cfg[key] !== false} onChange={(e) => setCfg({ ...cfg, [key]: e.target.checked })} />
                    <span>{label}</span>
                  </label>
                ))}
              </div>

              <div className="btn-cluster">
                <button type="button" className="btn-primary" disabled={!!busyKey} onClick={() => dispatch('0d-queue-ops.yml', { action: 'set_config', config_json: JSON.stringify(cfg) }, 'Save Studio Config')}>
                  Save to production_config.json
                </button>
                <button type="button" className="btn-ghost" onClick={() => setCfg(initialConfig || {})}>
                  Reset
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {/* Slide-over Episode Inspector Drawer */}
      {selectedEpisode ? (
        <div className="drawer-backdrop" onClick={() => setSelectedSlug(null)}>
          <aside className="drawer" onClick={(e) => e.stopPropagation()} aria-label="Episode Inspector">
            <div className="drawer-head">
              <div>
                <div className="ep-slug">{selectedEpisode.slug}</div>
                <h2 className="drawer-title">{selectedEpisode.title}</h2>
              </div>
              <button type="button" className="btn-ghost" onClick={() => setSelectedSlug(null)} aria-label="Close inspector">×</button>
            </div>

            {selectedEpisode.reason ? (
              <div className="ep-reason drawer-reason">
                <strong>Blocked at {selectedEpisode.blocked_stage || 'gate'}:</strong> {selectedEpisode.reason}
              </div>
            ) : null}

            <h3 className="drawer-sub">6-Stage Production Timeline (IST)</h3>
            <ol className="timeline">
              {STAGES.map((st) => {
                const state = stageState(selectedEpisode, st.key);
                const ts = selectedEpisode.stages?.[st.key];
                return (
                  <li key={st.key} className={`tl-item tl-${state}`}>
                    <span className="tl-marker" />
                    <div className="tl-body">
                      <div className="tl-row">
                        <strong>{st.label}</strong>
                        <span className="mono-cell">{formatIST(ts)}</span>
                      </div>
                      <div className="tl-state">
                        {state === 'done' ? 'Completed' : state === 'blocked' ? 'Blocked at this gate' : state === 'active' ? 'In progress' : 'Pending'}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ol>

            <div className="drawer-actions">
              <button
                type="button"
                className="btn-secondary btn-xs-ai"
                onClick={() => { setAskEpisode(selectedEpisode); setAskText(''); }}
              >
                Ask AI
              </button>
              {selectedEpisode.status !== 'posted' ? (
                <button type="button" className="btn-secondary" disabled={!!busyKey} onClick={() => dispatch('0d-queue-ops.yml', { action: 'prioritize', slug: selectedEpisode.slug }, `Prioritize ${selectedEpisode.slug}`)}>
                  Prioritize Next
                </button>
              ) : null}
              {selectedEpisode.status === 'blocked' ? (
                <button type="button" className="btn-secondary" disabled={!!busyKey} onClick={() => dispatch('0d-queue-ops.yml', { action: 'restore', slug: selectedEpisode.slug }, `Restore ${selectedEpisode.slug}`)}>
                  Restore
                </button>
              ) : (
                <button type="button" className="btn-secondary" disabled={!!busyKey} onClick={() => dispatch('0d-queue-ops.yml', { action: 'remove', slug: selectedEpisode.slug }, `Remove ${selectedEpisode.slug}`)}>
                  Remove / Park
                </button>
              )}
              <button type="button" className="btn-primary" disabled={!!busyKey} onClick={() => dispatch('0-daily.yml', { episode: `episodes/${selectedEpisode.slug}`, post: 'yes', force: 'yes', window_override: 'yes' }, `Post Now: ${selectedEpisode.slug}`)}>
                Force Build &amp; Post Now
              </button>
            </div>
          </aside>
        </div>
      ) : null}

      {/* Ask AI Modal (writes to coordination/from_niyaz.md via 0d-queue-ops.yml) */}
      {askEpisode ? (
        <div className="modal-backdrop" onClick={() => setAskEpisode(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Ask AI about episode">
            <div className="drawer-head">
              <div>
                <div className="ep-slug">{askEpisode.slug} · {askEpisode.status}</div>
                <h2 className="drawer-title">Ask Instinct about this video</h2>
              </div>
              <button type="button" className="btn-ghost" onClick={() => setAskEpisode(null)} aria-label="Close">×</button>
            </div>

            <div className="ask-context">
              <div><strong>Title:</strong> {askEpisode.title}</div>
              <div><strong>Age:</strong> {askEpisode.latest ? `Updated ${formatAge(askEpisode.latest, nowMs)} ago` : 'Not started'}</div>
              {askEpisode.blocked_stage || askEpisode.reason ? (
                <div className="ask-block">
                  <strong>Blocked ({askEpisode.blocked_stage || 'gate'}):</strong> {askEpisode.reason}
                </div>
              ) : null}
              <div className="ask-stages">
                {STAGES.map((st) => (
                  <span key={st.key} className="ask-stage-chip">
                    {st.short}: {formatIST(askEpisode.stages?.[st.key])}
                  </span>
                ))}
              </div>
            </div>

            <div className="ask-presets">
              {[
                'Why is this taking so long?',
                'What is blocking this episode right now?',
                'How do we unblock and ship this next?',
              ].map((preset) => (
                <button key={preset} type="button" className="btn-xs" onClick={() => setAskText(preset)}>
                  {preset}
                </button>
              ))}
            </div>

            <textarea
              className="textarea"
              rows={4}
              placeholder="Ask your question for Instinct… (Full episode metadata, status, and dates will be attached automatically to coordination/from_niyaz.md)"
              value={askText}
              onChange={(e) => setAskText(e.target.value)}
            />

            <div className="modal-foot">
              <span className="ep-age">Saves to <code>coordination/from_niyaz.md</code></span>
              <div className="ep-actions">
                <button type="button" className="btn-ghost" onClick={() => setAskEpisode(null)}>Cancel</button>
                <button
                  type="button"
                  className="btn-primary"
                  disabled={!!busyKey || !askText.trim()}
                  onClick={async () => {
                    const payload = {
                      question: askText.trim(),
                      slug: askEpisode.slug,
                      title: askEpisode.title,
                      status: askEpisode.status,
                      bucket: askEpisode.bucket,
                      blocked_stage: askEpisode.blocked_stage,
                      reason: askEpisode.reason,
                      stages: askEpisode.stages,
                      latest: askEpisode.latest,
                      started: askEpisode.started,
                      age: askEpisode.latest ? `Updated ${formatAge(askEpisode.latest, nowMs)} ago` : 'Not started',
                    };
                    await dispatch(
                      '0d-queue-ops.yml',
                      { action: 'ask_question', slug: askEpisode.slug, question_json: JSON.stringify(payload) },
                      `Question on ${askEpisode.slug}`
                    );
                    setAskEpisode(null);
                    setAskText('');
                  }}
                >
                  Send to Instinct
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
