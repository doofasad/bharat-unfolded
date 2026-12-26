'use client';
import { useEffect, useMemo, useState } from 'react';
import ThemeToggle from './theme-toggle';
import './gojinko.css';

const RAW_QUEUE = 'https://raw.githubusercontent.com/doofasad/bharat-unfolded/main/content/queue.json';
const RAW_READINESS = 'https://raw.githubusercontent.com/doofasad/bharat-unfolded/main/content/readiness.json';
const ISSUE = 'https://github.com/doofasad/bharat-unfolded/issues/new';
const WRITES = 'Writes go through Telegram. Send the change there and the pipeline runs it.';

function slugOf(row) {
  return row.slug || (row.dir || '').split('/').pop();
}

function statusOf(row) {
  if (row.status === 'posted') return 'Posted';
  if (row.status === 'blocked') return 'Held';
  return 'Proposed';
}

export default function Studio({ episodes: initial = [], readiness: ready0 = null }) {
  const [rows, setRows] = useState(initial);
  const [readiness, setReadiness] = useState(ready0);
  const [live, setLive] = useState('build');
  const [query, setQuery] = useState('');

  useEffect(() => {
    let gone = false;
    fetch(RAW_QUEUE, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error('http ' + r.status))))
      .then((q) => {
        if (gone) return;
        const list = (q.episodes || []).map((row) => ({
          slug: slugOf(row),
          title: row.title || slugOf(row),
          status: row.status,
          reason: row.reason || '',
          updated: row.stages && (row.stages.posted || row.stages.reviewed || row.stages.proposed) || '',
        }));
        if (list.length) { setRows(list); setLive('live'); }
      })
      .catch(() => { if (!gone) setLive('build'); });
    fetch(RAW_READINESS, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error('http ' + r.status))))
      .then((d) => { if (!gone) setReadiness(d); })
      .catch(() => {});
    return () => { gone = true; };
  }, []);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q
      ? rows.filter((r) => (r.slug + ' ' + r.title + ' ' + (r.reason || '')).toLowerCase().includes(q))
      : rows;
    return list.slice().sort((a, b) => {
      const na = parseInt(a.slug, 10), nb = parseInt(b.slug, 10);
      return (isNaN(nb) ? -1 : nb) - (isNaN(na) ? -1 : na);
    });
  }, [rows, query]);

  const posted = readiness ? readiness.posted : rows.filter((r) => r.status === 'posted').length;
  const ready = readiness ? readiness.ready : 0;
  const runway = readiness ? readiness.runway_days : 0;
  const blocked = readiness ? readiness.blocked_total : rows.filter((r) => r.status === 'blocked').length;

  return (
    <>
      <div className="bu-wrap jk-root">
        <div className="bu-rule" aria-hidden="true" />
        <header className="bu-head bu-arrive">
          <div className="bu-brand">
            <span className="bu-brand-name">Bharat Unfolded</span>
            <span className="bu-live">{live === 'live' ? 'Live from repo' : 'Last build'}</span>
          </div>
          <nav className="bu-nav">
            <a href="#episodes">Episodes</a>
            <a className="is-primary" href={ISSUE + '?labels=ask-ai&title=' + encodeURIComponent('Ask AI')}>Ask AI</a>
            <ThemeToggle />
          </nav>
        </header>

        <section className="bu-figures bu-arrive" aria-label="Pipeline numbers">
          <div className="bu-fig">
            <span className="bu-fig-num">{posted}</span>
            <span className="bu-fig-lab">Posted</span>
            <span className="bu-fig-mark" aria-hidden="true" />
          </div>
          <div className="bu-fig">
            <span className="bu-fig-num">{ready}</span>
            <span className="bu-fig-lab">Ready to make</span>
          </div>
          <div className="bu-fig">
            <span className="bu-fig-num">{runway}</span>
            <span className="bu-fig-lab">Days of runway</span>
          </div>
          <div className="bu-fig">
            <span className="bu-fig-num">{blocked}</span>
            <span className="bu-fig-lab">Held at a gate</span>
          </div>
        </section>

        <div className="bu-search">
          <span className="bu-search-lab">Search</span>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="title, slug or gate reason"
            aria-label="Search episodes"
          />
          <span className="bu-row-m">{shown.length} shown</span>
        </div>

        <section id="episodes" className="bu-table bu-arrive" aria-label="Episodes">
          <div className="bu-row bu-row-head">
            <span>No.</span><span>Episode</span><span>Status</span><span>Reason</span><span />
          </div>
          {shown.map((r) => (
            <div className="bu-row" key={r.slug}>
              <span className="bu-row-n">{r.slug.split('-')[0]}</span>
              <span className="bu-row-t">{r.title}</span>
              <span className="bu-row-m">{statusOf(r)}</span>
              <span className="bu-row-m is-reason is-hide" title={r.reason || ''}>{r.reason || '—'}</span>
              <a className="bu-row-a is-hide" href={ISSUE + '?labels=ask-ai&title=' + encodeURIComponent('Ask AI: ' + r.slug)}>Ask</a>
            </div>
          ))}
          {!shown.length ? <div className="bu-note">Nothing matches that search.</div> : null}
        </section>
        <div className="bu-note">{WRITES}</div>
      </div>

      <div className="bu-band jk-root">
        <div className="bu-band-in">
          <span>Sarvam <b>{readiness ? readiness.sarvam : 'not read'}</b></span>
          <span>Gemini <b>{readiness ? readiness.gemini : 'free tier'}</b></span>
          <span>Updated <b>{readiness && readiness.updated_at ? readiness.updated_at.slice(0, 16).replace('T', ' ') : 'last build'}</b></span>
        </div>
      </div>
    </>
  );
}
