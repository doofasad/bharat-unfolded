import status from '../public/status.json';
import StudioDashboard from './StudioDashboard';
import { mapRow } from './model';

const RAW_EPISODES = Array.isArray(status && status.episodes) ? status.episodes : [];

const EPISODES = RAW_EPISODES.map(mapRow);

export default function Page() {
  return (
    <StudioDashboard
      episodes={EPISODES}
      credits={(status && status.sarvam_credits) || null}
    />
  );
}
