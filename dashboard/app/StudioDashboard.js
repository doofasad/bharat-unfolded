'use client';

import { useEffect, useMemo, useState } from 'react';
import initialConfig from '../../content/production_config.json';
import ThemeToggle from './theme-toggle';

const SORT_KEY = 'bharat-sort';
const VIEW_KEY = 'bharat-view';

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
  posted: { label: 'POSTED', cls: 'jk-badge-posted' },
  active: { label: 'IN PROGRESS', cls: 'jk-badge-active' },
  proposed: { label: 'IDEA', cls: 'jk-badge-idea' },
  blocked: { label: 'HELD', cls: 'jk-badge-blocked' },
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

export default function StudioDashboard({ episodes = [], credits = null }) {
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
  const [navOpen, setNavOpen] = useState(false);

  // Server action state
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
    } catch {}
  }, []);

  // Calm reveal: sections fade up once as they come into view. Without JS they stay visible.
  useEffect(() => {
    const nodes = Array.from(document.querySelectorAll('.jk-reveal'));
    if (!nodes.length) return undefined;
    if (typeof IntersectionObserver !== 'function') {
      nodes.forEach((node) => node.classList.add('is-in'));
      return undefined;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            io.unobserve(entry.target);
          }
        });
      },
      { rootMargin: '0px 0px -8% 0px', threshold: 0.08 }
    );
    nodes.forEach((node) => io.observe(node));
    return () => io.disconnect();
  }, [mainTab]);

  const setAndSaveSort = (next) => {
    setSort(next);
    try { localStorage.setItem(SORT_KEY, next); } catch {}
  };

  const setAndSaveView = (next) => {
    setViewMode(next);
    try { localStorage.setItem(VIEW_KEY, next); } catch {}
  };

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

    // Where the board actually ends up. One number per destination, nothing repeated.
    const dest = { posted: 0, moving: 0, held: 0, unstarted: 0 };
    const heldStops = {};
    for (const ep of episodes) {
      const stages = ep.stages || {};
      const touched = STAGES.some((st) => stages[st.key]);
      if (ep.status === 'posted') dest.posted += 1;
      else if (ep.status === 'blocked') {
        dest.held += 1;
        const at = ep.blocked_stage || 'unknown';
        heldStops[at] = (heldStops[at] || 0) + 1;
      } else if (touched) dest.moving += 1;
      else dest.unstarted += 1;
    }

    return { total: episodes.length, byBucket, stageCounts, blockedByStage, pctPosted, dest, heldStops };
  }, [episodes]);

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

  async function callApi(endpoint, payload, label) {
    setBusyKey(endpoint);
    setToast({ ok: true, text: `Running ${label}…` });
    const ts = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.ok) {
        setDispatchLog((prev) => [{ id: Date.now(), ts, label, status: 'OK', ok: true, url: data.url }, ...prev].slice(0, 12));
        setToast({
          ok: true,
          text: `${label} saved. Vercel will reflect updated snapshot shortly.`,
          href: data.url || null,
        });
        return true;
      }
      const errMsg = data?.error || `Request failed (${res.status})`;
      setDispatchLog((prev) => [{ id: Date.now(), ts, label, status: `HTTP ${res.status}`, ok: false }, ...prev].slice(0, 12));
      setToast({ ok: false, text: errMsg });
      return false;
    } catch {
      setToast({ ok: false, text: `Network error calling ${endpoint}.` });
      return false;
    } finally {
      setBusyKey('');
    }
  }

  async function askInstinct() {
    if (!askEpisode || !askText.trim()) return;
    const ok = await callApi('/api/ask', { question: askText.trim(), episode: askEpisode.slug }, `Ask AI on ${askEpisode.slug}`);
    if (ok) {
      setAskEpisode(null);
      setAskText('');
    }
  }

  const creditPct = credits ? Math.min(100, Math.max(6, Math.round((credits.days_left / 30) * 100))) : 0;

  return (
    <div className="jk-shell">
      {/* Announcement / Status Banner (gojinko.com style) */}
      <div className="jk-banner">
        <span className="jk-mono">{'AUTONOMOUS SHORTS INFRASTRUCTURE'}</span>
        <span className="jk-banner-sep" aria-hidden="true">·</span>
        <span>All times IST · Self-drive + Service Road active</span>
      </div>

      {/* Top Navigation */}
      <header className="jk-nav">
        <div className="jk-brand">
          <div className="jk-logo" aria-hidden="true">BU</div>
          <div className="jk-brand-text">
            <div className="jk-brand-name">Bharat Unfolded</div>
            <div className="jk-mono jk-brand-sub">{'STUDIO OPS'} · PIPELINE CONSOLE</div>
          </div>
        </div>

        <nav className={`jk-nav-tabs${navOpen ? ' is-open' : ''}`} aria-label="Dashboard sections">
          <button
            type="button"
            className={mainTab === 'pipeline' ? 'is-active' : ''}
            onClick={() => { setMainTab('pipeline'); setNavOpen(false); }}
          >
            {'PIPELINE'} <span className="jk-count">{episodes.length}</span>
          </button>
          <button
            type="button"
            className={mainTab === 'ops' ? 'is-active' : ''}
            onClick={() => { setMainTab('ops'); setNavOpen(false); }}
          >
            {'SERVICE ROAD'}
          </button>
          <button
            type="button"
            className={mainTab === 'config' ? 'is-active' : ''}
            onClick={() => { setMainTab('config'); setNavOpen(false); }}
          >
            {'STUDIO CONFIG'}
          </button>
        </nav>

        <div className="jk-nav-right">
          <span className="jk-live-pill">
            <span className="jk-dot" />
            <span>{'SERVER ROUTES'}</span>
          </span>
          <ThemeToggle />
          <button
            type="button"
            className="jk-nav-burger"
            aria-label={navOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={navOpen}
            onClick={() => setNavOpen((open) => !open)}
          >
            <span />
            <span />
            <span />
          </button>
        </div>
      </header>

      {/* Toast Notification */}
      {toast ? (
        <div className={`jk-toast ${toast.ok ? 'is-ok' : 'is-err'}`} role="status">
          <span className="jk-toast-msg">{toast.text}</span>
          <div className="jk-toast-actions">
            {toast.href ? (
              <a href={toast.href} target="_blank" rel="noreferrer" className="jk-toast-link">
                VIEW ↗
              </a>
            ) : null}
            <button type="button" className="jk-toast-close" onClick={() => setToast(null)} aria-label="Dismiss">×</button>
          </div>
        </div>
      ) : null}

      {/* Hero KPI Strip (gojinko.com architectural metric grid) */}
      <section className="jk-kpi-grid jk-reveal" aria-label="Pipeline metrics">
        <div className="jk-kpi">
          <div className="jk-kpi-top">
            <span className="jk-mono">{'OUTPUT'}</span>
            <span className="jk-kpi-pct">{stats.pctPosted}%</span>
          </div>
          <div className="jk-kpi-num">{stats.byBucket.posted}<span className="jk-kpi-den">/{stats.total}</span></div>
          <div className="jk-bar"><span className="jk-bar-fill is-green" style={{ width: `${stats.pctPosted}%` }} /></div>
          <div className="jk-kpi-sub">Published episodes</div>
        </div>

        <div className="jk-kpi is-held">
          <div className="jk-kpi-top">
            <span className="jk-mono">{'HELD'}</span>
          </div>
          <div className="jk-kpi-num">{stats.byBucket.blocked}</div>
          <div className="jk-kpi-sub">Blocked at a quality gate</div>
        </div>

        <div className="jk-kpi">
          <div className="jk-kpi-top">
            <span className="jk-mono">{'BACKLOG'}</span>
          </div>
          <div className="jk-kpi-num">{stats.byBucket.proposed}</div>
          <div className="jk-kpi-sub">Idea seeds · ~{stats.byBucket.proposed}d runway</div>
        </div>

        <div className="jk-kpi">
          <div className="jk-kpi-top">
            <span className="jk-mono">{'VOICE'}</span>
          </div>
          <div className="jk-kpi-num">{credits ? `₹${credits.balance_left.toFixed(0)}` : 'Free'}</div>
          <div className="jk-bar"><span className="jk-bar-fill is-blue" style={{ width: `${creditPct}%` }} /></div>
          <div className="jk-kpi-sub">
            {credits && credits.days_left != null ? `~${credits.days_left}d Sarvam runway` : 'No credit anchor'}
          </div>
        </div>
      </section>

      {/* Numbered 01-06 Funnel Strip (gojinko.com style) */}
      <section className="jk-funnel jk-reveal" aria-label="Where episodes leave the pipeline">
        <div className="jk-funnel-head">
          <span className="jk-mono">{'DROP-OFF'}</span>
          <span className="jk-funnel-hint">{`${stats.total} EPISODES ON THE BOARD`}</span>
        </div>

        <div className="jk-drop-bar" role="img" aria-label={`${stats.total} episodes: ${stats.dest.posted} posted, ${stats.dest.moving} in flight, ${stats.dest.held} held, ${stats.dest.unstarted} not started`}>
          {[
            ['posted', 'POSTED', stats.dest.posted, 'posted'],
            ['moving', 'IN FLIGHT', stats.dest.moving, 'active'],
            ['held', 'HELD', stats.dest.held, 'blocked'],
            ['unstarted', 'NOT STARTED', stats.dest.unstarted, 'proposed'],
          ].map(([key, label, count, bucketId]) => (
            <span
              key={key}
              className={`jk-drop-seg is-${key}${bucket === bucketId ? ' is-picked' : ''}`}
              style={{ flexGrow: count || 0 }}
              title={`${label}: ${count}`}
            />
          ))}
        </div>

        <div className="jk-drop-legend">
          {[
            ['posted', 'POSTED', stats.dest.posted, 'posted'],
            ['moving', 'IN FLIGHT', stats.dest.moving, 'active'],
            ['held', 'HELD', stats.dest.held, 'blocked'],
            ['unstarted', 'NOT STARTED', stats.dest.unstarted, 'proposed'],
          ].map(([key, label, count, bucketId]) => (
            <button
              key={key}
              type="button"
              className={`jk-drop-item${bucket === bucketId ? ' is-picked' : ''}`}
              aria-pressed={bucket === bucketId}
              onClick={() => { setBucket(bucket === bucketId ? 'all' : bucketId); setStageFilter('all'); setMainTab('pipeline'); }}
            >
              <span className={`jk-drop-swatch is-${key}`} aria-hidden="true" />
              <span className="jk-mono jk-drop-lbl">{`${label}`}</span>
              <span className="jk-drop-num">{count}</span>
              <span className="jk-mono jk-drop-pct">{Math.round((count / (stats.total || 1)) * 100)}%</span>
            </button>
          ))}
        </div>

        {stats.dest.held ? (
          <div className="jk-drop-stops">
            <span className="jk-mono">{'HELD STOPS'}</span>
            {['proposed', 'written', 'reviewed', 'voiced', 'built'].filter((k) => stats.heldStops[k]).map((k) => (
              <span key={k} className="jk-drop-stop">
                {k} <strong>{stats.heldStops[k]}</strong>
              </span>
            ))}
          </div>
        ) : null}
      </section>

      {/* TAB 1: PIPELINE & EPISODES */}
      {mainTab === 'pipeline' ? (
        <section className="jk-workspace jk-reveal">
          <div className="jk-toolbar">
            <div className="jk-search">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
              <input
                type="search"
                className="jk-search-input"
                placeholder="Search title, slug, or gate reason…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>

            <div className="jk-pills" role="tablist" aria-label="Status filter">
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
                  className={`jk-pill ${bucket === id ? 'is-active' : ''}`}
                  onClick={() => setBucket(id)}
                >
                  <span>{label}</span>
                  <span className="jk-pill-n">{count}</span>
                </button>
              ))}
            </div>

            <div className="jk-toolbar-right">
              <select
                className="jk-select"
                aria-label="Sort episodes"
                value={sort}
                onChange={(e) => setAndSaveSort(e.target.value)}
              >
                {SORTS.map(([id, label]) => (
                  <option key={id} value={id}>{label}</option>
                ))}
              </select>

              <div className="jk-view-toggle" role="group" aria-label="View mode">
                <button type="button" className={viewMode === 'grid' ? 'is-active' : ''} onClick={() => setAndSaveView('grid')}>
                  Grid
                </button>
                <button type="button" className={viewMode === 'table' ? 'is-active' : ''} onClick={() => setAndSaveView('table')}>
                  Table
                </button>
              </div>
            </div>
          </div>

          {filteredEpisodes.length === 0 ? (
            <div className="jk-empty">
              No episodes match your current filter.{' '}
              <button type="button" className="jk-link" onClick={() => { setBucket('all'); setStageFilter('all'); setQuery(''); }}>
                Reset filters
              </button>
            </div>
          ) : viewMode === 'grid' ? (
            <div className="jk-ep-grid">
              {filteredEpisodes.map((ep) => {
                const sm = STATUS_META[ep.bucket] || STATUS_META.proposed;
                return (
                  <article key={ep.slug} className={`jk-card ${ep.status === 'blocked' ? 'is-blocked' : ''}`}>
                    <div className="jk-card-head">
                      <span className="jk-slug">{ep.slug}</span>
                      <span className={`jk-badge ${sm.cls}`}>{sm.label}</span>
                    </div>

                    <h3 className="jk-card-title" onClick={() => setSelectedSlug(ep.slug)}>
                      {ep.title}
                    </h3>

                    <div className="jk-micro" aria-label="Stage progress">
                      {STAGES.map((st) => {
                        const state = stageState(ep, st.key);
                        return (
                          <div key={st.key} className={`jk-node is-${state}`} title={`${st.label}: ${formatIST(ep.stages?.[st.key])}`}>
                            <span className="jk-node-dot" />
                            <span className="jk-node-lbl">{st.short}</span>
                          </div>
                        );
                      })}
                    </div>

                    {ep.reason ? (
                      <div className="jk-reason" title={ep.reason}>
                        <strong>{ep.blocked_stage || 'Gate'}:</strong> {ep.reason}
                      </div>
                    ) : null}

                    <div className="jk-card-foot">
                      <span className="jk-age">
                        {ep.latest ? `Updated ${formatAge(ep.latest, nowMs)} ago` : 'Not started'}
                      </span>
                      <div className="jk-actions">
                        <button
                          type="button"
                          className="jk-btn-xs jk-btn-ai"
                          title="Ask Instinct about this episode"
                          onClick={() => { setAskEpisode(ep); setAskText(''); }}
                        >
                          AI
                        </button>
                        <button type="button" className="jk-btn-xs" onClick={() => setSelectedSlug(ep.slug)}>
                          Inspect
                        </button>
                        {ep.status !== 'posted' ? (
                          <button
                            type="button"
                            className="jk-btn-xs"
                            disabled={!!busyKey}
                            onClick={() => callApi('/api/queue/prioritize', { slug: ep.slug }, `Prioritize ${ep.slug}`)}
                          >
                            Prioritize
                          </button>
                        ) : null}
                        {ep.status === 'blocked' ? (
                          <button
                            type="button"
                            className="jk-btn-xs jk-btn-dark"
                            disabled={!!busyKey}
                            onClick={() => callApi('/api/queue/restore', { slug: ep.slug }, `Restore ${ep.slug}`)}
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
            <div className="jk-table-wrap">
              <table className="jk-table">
                <thead>
                  <tr>
                    <th>Episode</th>
                    <th>Status</th>
                    <th>Pipeline</th>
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
                          <button type="button" className="jk-table-title" onClick={() => setSelectedSlug(ep.slug)}>
                            {ep.title}
                          </button>
                          <div className="jk-slug">{ep.slug}</div>
                        </td>
                        <td><span className={`jk-badge ${sm.cls}`}>{sm.label}</span></td>
                        <td>
                          <div className="jk-tdots">
                            {STAGES.map((st) => (
                              <span
                                key={st.key}
                                className={`jk-tdot is-${stageState(ep, st.key)}`}
                                title={`${st.label}: ${formatIST(ep.stages?.[st.key])}`}
                              />
                            ))}
                          </div>
                        </td>
                        <td className="jk-mono jk-nowrap">{ep.latest ? formatAge(ep.latest, nowMs) : '—'}</td>
                        <td className="jk-reason-cell">{ep.reason || '—'}</td>
                        <td>
                          <div className="jk-actions">
                            <button type="button" className="jk-btn-xs jk-btn-ai" onClick={() => { setAskEpisode(ep); setAskText(''); }}>
                              AI
                            </button>
                            <button type="button" className="jk-btn-xs" onClick={() => setSelectedSlug(ep.slug)}>Inspect</button>
                            {ep.status !== 'posted' ? (
                              <button
                                type="button"
                                className="jk-btn-xs"
                                disabled={!!busyKey}
                                onClick={() => callApi('/api/queue/prioritize', { slug: ep.slug }, `Prioritize ${ep.slug}`)}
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
        <section className="jk-ops-grid jk-reveal">
          <div className="jk-panel">
            <div className="jk-mono jk-panel-tag">{'QUEUE STEERING'}</div>
            <h2 className="jk-panel-title">Episode Queue Controls</h2>
            <p className="jk-panel-desc">
              Directly updates <code>content/queue.json</code> and <code>content/next-episode</code> via server routes (0 Actions minutes), or triggers <code>0-daily.yml</code> for immediate publish.
            </p>
            <label className="jk-label" htmlFor="ops-slug-select">Target Episode</label>
            <input
              id="ops-slug-select"
              list="studio-slugs"
              className="jk-input"
              value={opsSlug}
              onChange={(e) => setOpsSlug(e.target.value)}
              placeholder="e.g. 67-milkmaid-vaccine"
            />
            <datalist id="studio-slugs">
              {episodes.map((e) => <option key={e.slug} value={e.slug}>{e.title}</option>)}
            </datalist>

            <div className="jk-btn-row">
              <button type="button" className="jk-btn-sec" disabled={!!busyKey || !opsSlug} onClick={() => callApi('/api/queue/prioritize', { slug: opsSlug }, `Prioritize ${opsSlug}`)}>
                Prioritize Next
              </button>
              <button type="button" className="jk-btn-sec" disabled={!!busyKey || !opsSlug} onClick={() => callApi('/api/queue/restore', { slug: opsSlug }, `Restore ${opsSlug}`)}>
                Restore
              </button>
              <button type="button" className="jk-btn-sec" disabled={!!busyKey || !opsSlug} onClick={() => callApi('/api/queue/remove', { slug: opsSlug }, `Remove ${opsSlug}`)}>
                Remove / Park
              </button>
              <button type="button" className="jk-btn-pri" disabled={!!busyKey || !opsSlug} onClick={() => callApi('/api/post', { slug: opsSlug }, `Post Now: ${opsSlug}`)}>
                Force Build &amp; Post Now
              </button>
            </div>
          </div>

          <div className="jk-panel">
            <div className="jk-mono jk-panel-tag">{'SEED REGISTER'}</div>
            <h2 className="jk-panel-title">Inject New Topic</h2>
            <p className="jk-panel-desc">
              Appends a new story to <code>docs/seed-register.csv</code> and creates a <code>proposed</code> entry in <code>content/queue.json</code>.
            </p>
            <div className="jk-stack">
              <label className="jk-label">Slug</label>
              <input className="jk-input" placeholder="e.g. 70-microwave-oven" value={newSlug} onChange={(e) => setNewSlug(e.target.value)} />
              <label className="jk-label">Title</label>
              <input className="jk-input" placeholder="e.g. Microwave Oven: The Melted Chocolate Bar" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} />
              <label className="jk-label">Aliases (optional)</label>
              <input className="jk-input" placeholder="Percy Spencer, radar magnetron" value={newAliases} onChange={(e) => setNewAliases(e.target.value)} />
              <button
                type="button"
                className="jk-btn-pri"
                disabled={!!busyKey || !newSlug.trim() || !newTitle.trim()}
                onClick={async () => {
                  const ok = await callApi(
                    '/api/queue/add-topic',
                    { slug: newSlug.trim(), title: newTitle.trim(), aliases: newAliases.trim() },
                    `Add ${newSlug.trim()}`
                  );
                  if (ok) {
                    setNewSlug('');
                    setNewTitle('');
                    setNewAliases('');
                  }
                }}
              >
                Add to Register &amp; Queue
              </button>
            </div>
          </div>

          <div className="jk-panel jk-panel-wide">
            <div className="jk-mono jk-panel-tag">{'ACTIVITY LOG'}</div>
            <h2 className="jk-panel-title">Session Activity</h2>
            {dispatchLog.length === 0 ? (
              <p className="jk-panel-desc">No actions triggered in this browser session yet.</p>
            ) : (
              <ul className="jk-log-list">
                {dispatchLog.map((item) => (
                  <li key={item.id} className="jk-log-item">
                    <span className="jk-mono">{item.ts}</span>
                    <span className="jk-log-lbl">{item.label}</span>
                    <span className={`jk-badge ${item.ok ? 'jk-badge-posted' : 'jk-badge-blocked'}`}>{item.status}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      ) : null}

      {/* TAB 3: STUDIO & VOICE CONFIG */}
      {mainTab === 'config' ? (
        <section className="jk-ops-grid jk-reveal">
          <div className="jk-panel">
            <div className="jk-mono jk-panel-tag">{'AUDIO ENGINE'}</div>
            <h2 className="jk-panel-title">Voice &amp; Audio Mix</h2>
            <p className="jk-panel-desc">
              Configure TTS provider and audio mix in <code>content/production_config.json</code>.
            </p>
            <div className="jk-stack">
              <label className="jk-label">Voice Provider</label>
              <select className="jk-input" value={cfg.voice_provider || 'auto'} onChange={(e) => setCfg({ ...cfg, voice_provider: e.target.value })}>
                <option value="auto">auto (Sarvam → Kokoro fallback)</option>
                <option value="kokoro">kokoro (100% Free Local TTS)</option>
                <option value="sarvam">sarvam (Paid Cloud TTS)</option>
              </select>

              <label className="jk-label">Kokoro Voice Profile</label>
              <select className="jk-input" value={cfg.kokoro_voice || 'af_heart'} onChange={(e) => setCfg({ ...cfg, kokoro_voice: e.target.value })}>
                <option value="af_heart">af_heart (Warm US Female)</option>
                <option value="bf_emma">bf_emma (UK Female)</option>
                <option value="bm_george">bm_george (UK Male)</option>
                <option value="am_michael">am_michael (US Male)</option>
                <option value="hf_alpha">hf_alpha (Hindi Female)</option>
              </select>

              <label className="jk-label">Music Bed Volume ({(cfg.music_volume ?? 0.14).toFixed(2)})</label>
              <input type="range" min={0} max={0.4} step={0.02} value={cfg.music_volume ?? 0.14} onChange={(e) => setCfg({ ...cfg, music_volume: Number(e.target.value) })} />

              <div className="jk-credit-box">
                <div><strong>Sarvam</strong><span>{credits ? `₹${credits.balance_left.toFixed(2)}` : 'No anchor'}</span></div>
                <div><strong>Runway</strong><span>{credits && credits.days_left != null ? `~${credits.days_left} days` : '—'}</span></div>
                <div><strong>Kokoro</strong><span>Free / Unlimited</span></div>
              </div>
            </div>
          </div>

          <div className="jk-panel">
            <div className="jk-mono jk-panel-tag">{'VISUAL DIRECTOR'}</div>
            <h2 className="jk-panel-title">Motion, Captions &amp; Layers</h2>
            <p className="jk-panel-desc">
              Control pacing, typography, and visual layers applied by <code>visual_director.py</code> &amp; <code>engine.py</code>.
            </p>
            <div className="jk-stack">
              <label className="jk-label">Caption Size ({cfg.caption_size_px ?? 72} px)</label>
              <input type="range" min={44} max={112} step={2} value={cfg.caption_size_px ?? 72} onChange={(e) => setCfg({ ...cfg, caption_size_px: Number(e.target.value) })} />

              <label className="jk-label">Max Scene Hold ({(cfg.max_hold_seconds ?? 2.5).toFixed(1)} s)</label>
              <input type="range" min={1.0} max={5.0} step={0.5} value={cfg.max_hold_seconds ?? 2.5} onChange={(e) => setCfg({ ...cfg, max_hold_seconds: Number(e.target.value) })} />

              <div className="jk-toggle-grid">
                {[
                  ['enable_paper_cutout', 'Paper Cutout Frames'],
                  ['enable_overlays', 'GSAP Chrome Overlays'],
                  ['enable_broll', 'Video B-Roll Clips'],
                  ['enable_sound_cues', 'Procedural SFX Cues'],
                ].map(([key, label]) => (
                  <label key={key} className="jk-switch">
                    <input type="checkbox" checked={cfg[key] !== false} onChange={(e) => setCfg({ ...cfg, [key]: e.target.checked })} />
                    <span>{label}</span>
                  </label>
                ))}
              </div>

              <div className="jk-btn-row">
                <button type="button" className="jk-btn-pri" disabled={!!busyKey} onClick={() => callApi('/api/config', { config: cfg }, 'Save Studio Config')}>
                  Save to production_config.json
                </button>
                <button type="button" className="jk-btn-ghost" onClick={() => setCfg(initialConfig || {})}>
                  Reset
                </button>
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {/* Slide-over Episode Inspector Drawer */}
      {selectedEpisode ? (
        <div className="jk-drawer-bg" onClick={() => setSelectedSlug(null)}>
          <aside className="jk-drawer" onClick={(e) => e.stopPropagation()} aria-label="Episode Inspector">
            <div className="jk-drawer-head">
              <div className="jk-min0">
                <div className="jk-slug">{selectedEpisode.slug}</div>
                <h2 className="jk-drawer-title">{selectedEpisode.title}</h2>
              </div>
              <button type="button" className="jk-btn-ghost" onClick={() => setSelectedSlug(null)} aria-label="Close inspector">×</button>
            </div>

            {selectedEpisode.reason ? (
              <div className="jk-reason jk-reason-full">
                <strong>Blocked at {selectedEpisode.blocked_stage || 'gate'}:</strong> {selectedEpisode.reason}
              </div>
            ) : null}

            <div className="jk-mono jk-drawer-sub">{'6 STAGE TIMELINE · IST'}</div>
            <ol className="jk-timeline">
              {STAGES.map((st) => {
                const state = stageState(selectedEpisode, st.key);
                const ts = selectedEpisode.stages?.[st.key];
                return (
                  <li key={st.key} className={`jk-tl-item is-${state}`}>
                    <span className="jk-tl-dot" />
                    <div className="jk-tl-body">
                      <div className="jk-tl-row">
                        <strong>{st.label}</strong>
                        <span className="jk-mono">{formatIST(ts)}</span>
                      </div>
                      <div className="jk-tl-state">
                        {state === 'done' ? 'Completed' : state === 'blocked' ? 'Blocked at this gate' : state === 'active' ? 'In progress' : 'Pending'}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ol>

            <div className="jk-drawer-actions">
              <button type="button" className="jk-btn-sec jk-btn-ai" onClick={() => { setAskEpisode(selectedEpisode); setAskText(''); }}>
                Ask AI
              </button>
              {selectedEpisode.status !== 'posted' ? (
                <button type="button" className="jk-btn-sec" disabled={!!busyKey} onClick={() => callApi('/api/queue/prioritize', { slug: selectedEpisode.slug }, `Prioritize ${selectedEpisode.slug}`)}>
                  Prioritize Next
                </button>
              ) : null}
              {selectedEpisode.status === 'blocked' ? (
                <button type="button" className="jk-btn-sec" disabled={!!busyKey} onClick={() => callApi('/api/queue/restore', { slug: selectedEpisode.slug }, `Restore ${selectedEpisode.slug}`)}>
                  Restore
                </button>
              ) : (
                <button type="button" className="jk-btn-sec" disabled={!!busyKey} onClick={() => callApi('/api/queue/remove', { slug: selectedEpisode.slug }, `Remove ${selectedEpisode.slug}`)}>
                  Remove / Park
                </button>
              )}
              <button type="button" className="jk-btn-pri" disabled={!!busyKey} onClick={() => callApi('/api/post', { slug: selectedEpisode.slug }, `Post Now: ${selectedEpisode.slug}`)}>
                Force Build &amp; Post Now
              </button>
            </div>
          </aside>
        </div>
      ) : null}

      {/* Ask AI Modal */}
      {askEpisode ? (
        <div className="jk-modal-bg" onClick={() => setAskEpisode(null)}>
          <div className="jk-modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Ask AI about episode">
            <div className="jk-drawer-head">
              <div className="jk-min0">
                <div className="jk-slug">{askEpisode.slug} · {askEpisode.status}</div>
                <h2 className="jk-drawer-title">Ask Instinct about this video</h2>
              </div>
              <button type="button" className="jk-btn-ghost" onClick={() => setAskEpisode(null)} aria-label="Close">×</button>
            </div>

            <div className="jk-ask-ctx">
              <div><strong>Title:</strong> {askEpisode.title}</div>
              <div><strong>Age:</strong> {askEpisode.latest ? `Updated ${formatAge(askEpisode.latest, nowMs)} ago` : 'Not started'}</div>
              {askEpisode.blocked_stage || askEpisode.reason ? (
                <div className="jk-ask-blk">
                  <strong>Blocked ({askEpisode.blocked_stage || 'gate'}):</strong> {askEpisode.reason}
                </div>
              ) : null}
              <div className="jk-ask-stages">
                {STAGES.map((st) => (
                  <span key={st.key} className="jk-stage-chip">
                    {st.short}: {formatIST(askEpisode.stages?.[st.key])}
                  </span>
                ))}
              </div>
            </div>

            <div className="jk-ask-presets">
              {[
                'Why is this taking so long?',
                'What is blocking this episode right now?',
                'How do we unblock and ship this next?',
              ].map((preset) => (
                <button key={preset} type="button" className="jk-btn-xs" onClick={() => setAskText(preset)}>
                  {preset}
                </button>
              ))}
            </div>

            <textarea
              className="jk-textarea"
              rows={4}
              placeholder="Ask your question for Instinct…"
              value={askText}
              onChange={(e) => setAskText(e.target.value)}
            />

            <div className="jk-modal-foot">
              <span className="jk-age">Writes to <code>coordination/from_niyaz.md</code></span>
              <div className="jk-actions">
                <button type="button" className="jk-btn-ghost" onClick={() => setAskEpisode(null)}>Cancel</button>
                <button type="button" className="jk-btn-pri" disabled={!!busyKey || !askText.trim()} onClick={askInstinct}>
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
