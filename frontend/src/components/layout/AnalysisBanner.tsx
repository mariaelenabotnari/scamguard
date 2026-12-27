import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { groupService } from '../../services/group.service';
import { Icon } from '../ui';

const ANALYSIS_KEY = ['analysis'];

/** Says when posts are being compared, and reloads the page's data as results come in. */
export function AnalysisBanner() {
  const client = useQueryClient();
  const { data } = useQuery({
    queryKey: ANALYSIS_KEY,
    queryFn: groupService.status,
    refetchInterval: (query) => (query.state.data?.state === 'running' ? 3000 : false),
  });

  const finishedAt = data?.lastFinishedAt;
  const shownResults = useRef(finishedAt);
  useEffect(() => {
    if (shownResults.current !== undefined && shownResults.current !== finishedAt) {
      void client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== ANALYSIS_KEY[0] });
    }
    shownResults.current = finishedAt;
  }, [finishedAt, client]);

  if (!data) return null;
  if (data.state === 'running') {
    return (
      <p
        role="status"
        className="mb-5 flex items-center gap-2.5 rounded-badge bg-surface-banner px-4 py-2.5 text-xs font-medium text-ink-primary"
      >
        <Icon name="spinner" spin />
        <span>{data.stage ?? 'Analysing posts'}… Results appear here by themselves.</span>
      </p>
    );
  }
  if (!data.failed && data.narrativeModelInstalled) return null;
  return (
    <p
      role="status"
      className="mb-5 flex items-center gap-2.5 rounded-badge bg-status-warningBg px-4 py-2.5 text-xs font-medium text-status-warningText"
    >
      <Icon name="triangle-exclamation" />
      <span>
        {data.failed
          ? 'The last analysis stopped with an error, so results may be incomplete. The server log has the details.'
          : 'No detection model is installed on the server: messages are grouped but not checked for disinformation.'}
      </span>
    </p>
  );
}
