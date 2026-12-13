'use client';
import { useState } from 'react';
import Stepper from './Stepper';

const MODES = [['all', 'All episodes'], ['outcomes', 'Posted & blocked']];
const OUTCOME_GROUPS = ['blocked', 'posted'];

export default function View({ groups }) {
  const [mode, setMode] = useState('all');
  const shown = mode === 'all' ? groups : groups.filter((group) => OUTCOME_GROUPS.includes(group.id));
  return (
    <>
      <nav className="filters" aria-label="Timeline filter">
        {MODES.map(([id, label]) => (
          <button key={id} type="button" aria-pressed={id === mode} onClick={() => setMode(id)}>{label}</button>
        ))}
      </nav>
      <div className="groups">
        {shown.map((group) => (
          <section key={group.id} className="group" aria-label={`${group.label} episodes`}>
            <h2 className="group-head">{group.label}<span className="group-count">{group.rows.length}</span></h2>
            {group.rows.map((row) => (
              <article key={row.slug} className="episode"><Stepper episode={row} /></article>
            ))}
          </section>
        ))}
      </div>
    </>
  );
}
