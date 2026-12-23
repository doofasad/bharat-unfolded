import status from '../public/status.json';
import StudioDashboard from './StudioDashboard';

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

const RAW_EPISODES = Array.isArray(status && status.episodes) ? status.episodes : [];

const EPISODES = RAW_EPISODES.map((row) => ({
  slug: row.slug,
  title: row.title || row.slug,
  status: row.status,
  bucket: bucket(row),
  number: episodeNumber(row.slug),
  latest: latestActivity(row),
  started: startedCurrentStage(row) || '',
  stages: row.stages || {},
  reason: row.reason || '',
  blocked_stage: row.blocked_stage || '',
}));

export default function Page() {
  return (
    <StudioDashboard
      episodes={EPISODES}
      credits={(status && status.sarvam_credits) || null}
    />
  );
}
