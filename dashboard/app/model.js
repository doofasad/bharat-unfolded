// One place for how a queue row becomes a dashboard row, because the page is now built twice: once at
// build time from public/status.json, and once in the browser from the repo's own content/queue.json.
// The browser fetch is the live one (owner, 26 Dec 2026: "Fetch from the repo's own raw paths, not a
// hand-copied snapshot"), so both paths have to bucket and date a row identically.

const BEYOND_PROPOSED = ['written', 'reviewed', 'voiced', 'built'];
const STAGE_ORDER = ['proposed', 'written', 'reviewed', 'voiced', 'built', 'posted'];

function bucket(row) {
  if (row.status === 'blocked') return 'blocked';
  if (row.status === 'posted') return 'posted';
  const stages = row.stages || {};
  return BEYOND_PROPOSED.some((key) => stages[key]) ? 'active' : 'proposed';
}

function latestActivity(row) {
  const times = STAGE_ORDER.map((key) => (row.stages || {})[key])
    .filter(Boolean)
    .map((value) => Date.parse(value))
    .filter((ms) => !Number.isNaN(ms));
  if (!times.length) return '';
  return new Date(Math.max(...times)).toISOString();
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

export const RAW_READINESS = 'https://raw.githubusercontent.com/doofasad/bharat-unfolded/main/content/readiness.json';

export const RAW_QUEUE = 'https://raw.githubusercontent.com/doofasad/bharat-unfolded/main/content/queue.json';

export function mapRow(row) {
  const slug = row.slug || (row.dir || '').split('/').pop();
  return {
    slug,
    title: row.title || slug,
    status: row.status,
    bucket: bucket(row),
    number: episodeNumber(slug),
    latest: latestActivity(row),
    started: startedCurrentStage(row) || '',
    stages: row.stages || {},
    reason: row.reason || '',
    blocked_stage: row.blocked_stage || '',
  };
}

export function mapQueue(queue) {
  const rows = Array.isArray(queue && queue.episodes) ? queue.episodes : [];
  return rows.map(mapRow);
}
