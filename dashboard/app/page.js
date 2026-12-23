import status from '../public/status.json';
import View from './view';
import ThemeToggle from './theme-toggle';
import Controls from './Controls';

// His order and his words: All, Posted, Progress, Ideas, Held. The bucket ids and the status
// values behind them are unchanged; only the words the page shows are. The group heading and the
// balance line read from the same labels so nothing on the page calls a group by two names.
const GROUPS = [
  ['posted', 'Posted', 'posted'],
  ['active', 'In progress', 'progress'],
  ['proposed', 'Ideas', 'ideas'],
  ['blocked', 'Held', 'held'],
];

const BEYOND_PROPOSED = ['written', 'reviewed', 'voiced', 'built'];
const STAGE_ORDER = ['proposed', 'written', 'reviewed', 'voiced', 'built', 'posted'];

function bucket(row) {
  if (row.status === 'blocked') return 'blocked';
  if (row.status === 'posted') return 'posted';
  const stages = row.stages || {};
  return BEYOND_PROPOSED.some((key) => stages[key]) ? 'active' : 'proposed';
}

function latestActivity(row) {
  // Chronological, not lexicographic: "2026-12-13T01:00:00+05:30" sorts above
  // "2026-12-12T20:00:00Z" as text but is the earlier instant. Only the six stage keys count.
  const times = STAGE_ORDER.map((key) => (row.stages || {})[key])
    .filter(Boolean)
    .map((value) => Date.parse(value))
    .filter((ms) => !Number.isNaN(ms));
  if (!times.length) return '';
  const latest = new Date(Math.max(...times)).toISOString();
  return latest;
}

function startedCurrentStage(row) {
  const stages = row.stages || {};
  const done = STAGE_ORDER.filter((key) => stages[key]);
  if (row.status === 'posted') return stages.posted || latestActivity(row);
  if (row.status === 'blocked') {
    if (row.blocked_stage && stages[row.blocked_stage]) return stages[row.blocked_stage];
    return latestActivity(row);
  }
  const next = STAGE_ORDER.find((key) => !stages[key]);
  const lastDone = done.filter((key) => key !== 'posted').pop();
  return (next && stages[next]) || (lastDone && stages[lastDone]) || stages.proposed || '';
}



function episodeNumber(slug) {
  const match = /^(\d+)-/.exec(slug || '');
  return match ? Number(match[1]) : Number.MAX_SAFE_INTEGER;
}

function toRow(row) {
  // The start of the current stage travels as a timestamp; the age is computed in the browser
  // when the page renders. Computing it here froze every "stuck for N days" at build time, so a
  // long-lived deploy drifted further from the truth the longer it lived.
  return {
    slug: row.slug,
    title: row.title || row.slug,
    number: episodeNumber(row.slug),
    latest: latestActivity(row),
    started: startedCurrentStage(row) || '',
    episode: row,
  };
}

// A status file that is missing, null or not a list renders an empty page instead of throwing
// inside the module and taking the whole route down.
const EPISODES = Array.isArray(status && status.episodes) ? status.episodes : [];

// The heading keeps the full word ("In progress"); the balance line under the title uses the
// short one so it stays on a single line at 390. Both are his words, not a second vocabulary.
const allGroups = GROUPS.map(([id, label, countLabel]) => ({
  id,
  label,
  countLabel: countLabel || label.toLowerCase(),
  rows: EPISODES.filter((row) => bucket(row) === id).map(toRow),
}));

const groups = allGroups.filter((group) => group.rows.length > 0);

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
          {allGroups.filter((group) => group.rows.length > 0).map((group, i) => (
            <span key={group.id}>
              {i > 0 ? <span className="balance-sep" aria-hidden="true">·</span> : null}
              {group.rows.length} {group.countLabel}
            </span>
          ))}
        </p>
        <p>All times IST</p>
      </header>
      <Controls slugs={EPISODES.map((e) => e.slug)} credits={status && status.sarvam_credits} />
      <View groups={groups} />
      <footer>A dash means the completion time was not recorded.</footer>
    </main>
  );
}
