'use client';
import { useEffect, useRef, useState } from 'react';
import Stepper from './Stepper';

const SORTS = [
  ['newest', 'Newest activity'],
  ['oldest', 'Oldest activity'],
  ['number', 'Episode number'],
  ['title', 'Title A-Z'],
  ['stuck', 'Longest stuck'],
];

const SORT_KEY = 'bharat-sort';
// The order he gave, and his words for each group. A group with no rows is left out, so the row
// never offers a filter that shows nothing.
const FILTERS = [
  ['all', 'All'],
  ['posted', 'Posted'],
  ['active', 'Progress'],
  ['proposed', 'Ideas'],
  ['blocked', 'Held'],
];

// The age of a stage is measured when the page renders, not when it was built.
const stuckMs = (row) => {
  const started = Date.parse(row.started || '');
  return Number.isNaN(started) ? 0 : Math.max(0, Date.now() - started);
};

const text = (value) => (typeof value === 'string' ? value : '');

const COMPARE = {
  newest: (a, b) => text(b.latest).localeCompare(text(a.latest)),
  oldest: (a, b) => text(a.latest).localeCompare(text(b.latest)),
  number: (a, b) => a.number - b.number,
  title: (a, b) => text(a.title).localeCompare(text(b.title), 'en', { sensitivity: 'base' }),
  stuck: (a, b) => stuckMs(b) - stuckMs(a),
};

// A stored value like "toString" or "__proto__" resolves through Object.prototype; only the
// keys this component defines are accepted.
const isSort = (value) => SORTS.some(([id]) => id === value);

export default function View({ groups }) {
  const [bucket, setBucket] = useState('all');
  const [sort, setSort] = useState('newest');

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(SORT_KEY);
      if (stored && isSort(stored)) setSort(stored);
    } catch (error) {
      /* storage can be unavailable; the default order still applies */
    }
  }, []);

  const [sortOpen, setSortOpen] = useState(false);
  const sortWrap = useRef(null);
  const sortButton = useRef(null);

  useEffect(() => {
    if (!sortOpen) return undefined;
    // A tap anywhere else closes the menu; Escape closes it and puts focus back on the button,
    // which is where a keyboard user expects to be after dismissing a menu.
    const onDown = (event) => {
      if (sortWrap.current && !sortWrap.current.contains(event.target)) setSortOpen(false);
    };
    document.addEventListener('pointerdown', onDown);
    return () => document.removeEventListener('pointerdown', onDown);
  }, [sortOpen]);

  const closeSort = () => {
    setSortOpen(false);
    if (sortButton.current) sortButton.current.focus();
  };

  const moveSortFocus = (event) => {
    if (event.key === 'Escape') { setSortOpen(false); return; }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const items = [...(sortWrap.current ? sortWrap.current.querySelectorAll('[role=menuitem]') : [])];
    if (!items.length) return;
    const at = items.indexOf(document.activeElement);
    const next = event.key === 'ArrowDown' ? (at + 1) % items.length : (at - 1 + items.length) % items.length;
    items[at < 0 ? 0 : next].focus();
  };

  const chooseSort = (next) => {
    setSort(next);
    try {
      window.localStorage.setItem(SORT_KEY, next);
    } catch (error) {
      /* the choice still applies for this page view */
    }
  };

  const shown = bucket === 'all' ? groups : groups.filter((group) => group.id === bucket);
  const current = SORTS.find(([id]) => id === sort) || SORTS[0];

  return (
    <>
      <div className="controls">
        <nav className="filters" aria-label="Timeline filter">
          {FILTERS.filter(([id]) => id === 'all' || groups.some((group) => group.id === id)).map(([id, label]) => (
            <button key={id} type="button" aria-pressed={bucket === id} onClick={() => setBucket(id)} aria-label={`${label} episodes`}>{label}</button>
          ))}
        </nav>
        <div className="sort" ref={sortWrap} onKeyDown={moveSortFocus}>
          <button
            type="button"
            className="sort-button"
            ref={sortButton}
            aria-haspopup="menu"
            aria-expanded={sortOpen}
            // The text label is gone to fit beside five chips, so the name carries the order.
            aria-label={`Sort order: ${current[1]}`}
            title={`Sort order: ${current[1]}`}
            onClick={() => setSortOpen((open) => !open)}
            onKeyDown={(event) => {
              if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                setSortOpen(true);
              }
            }}
          >
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
              <path d="M7 4v16M7 4 4 7M7 4l3 3" />
              <path d="M17 20V4M17 20l-3-3M17 20l3-3" />
            </svg>
          </button>
          {sortOpen ? (
            <ul className="sort-menu" role="menu" aria-label={`Sort order: ${current[1]}`}>
              {SORTS.map(([id, label]) => (
                <li key={id} role="none">
                  <button
                    type="button"
                    role="menuitemradio"
                    aria-checked={id === sort}
                    onClick={() => { chooseSort(id); closeSort(); }}
                    onKeyDown={(event) => {
                      if (event.key === 'Escape') { event.stopPropagation(); closeSort(); }
                    }}
                  >
                    {label}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>
      <div className="groups">
        {shown.map((group) => (
          <section key={group.id} className="group" aria-label={`${group.label} episodes`}>
            <h2 className="group-head">{group.label}<span className="group-count">{group.rows.length}</span></h2>
            {[...group.rows].sort(COMPARE[sort]).map((row) => (
              <article key={row.slug} className="episode"><Stepper episode={row.episode} /></article>
            ))}
          </section>
        ))}
      </div>
    </>
  );
}
