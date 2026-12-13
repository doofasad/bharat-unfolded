import status from '../public/status.json';
import View from './view';
import ThemeToggle from './theme-toggle';

const GROUPS = [
  ['blocked', 'Blocked'],
  ['active', 'In progress'],
  ['proposed', 'Proposed'],
  ['posted', 'Posted'],
];

const BEYOND_PROPOSED = ['written', 'reviewed', 'voiced', 'built'];

function bucket(row) {
  if (row.status === 'blocked') return 'blocked';
  if (row.status === 'posted') return 'posted';
  const stages = row.stages || {};
  return BEYOND_PROPOSED.some((key) => stages[key]) ? 'active' : 'proposed';
}

function latestActivity(row) {
  const stages = row.stages || {};
  const times = Object.values(stages).filter(Boolean);
  return times.length ? times.sort()[times.length - 1] : '';
}

const groups = GROUPS.map(([id, label]) => ({
  id,
  label,
  rows: status.episodes
    .filter((row) => bucket(row) === id)
    .sort((a, b) => latestActivity(b).localeCompare(latestActivity(a))),
})).filter((group) => group.rows.length > 0);

export default function Page() {
  return (
    <main>
      <header>
        <div className="page-tools">
          <p className="eyebrow"><span /> FUNDA MENTALITY</p>
          <ThemeToggle />
        </div>
        <h1>Bharat Unfolded</h1>
        <p className="balance">
          {[['proposed', 'proposed'], ['built', 'built'], ['posted', 'posted'], ['blocked', 'blocked']].map(([state, label], i) => (
            <span key={state}>{i > 0 ? ' · ' : ''}{status.episodes.filter((row) => row.status === state).length} {label}</span>
          ))}
        </p>
        <p>All times IST</p>
      </header>
      <View groups={groups} />
      <footer>A dash means the completion time was not recorded.</footer>
    </main>
  );
}
