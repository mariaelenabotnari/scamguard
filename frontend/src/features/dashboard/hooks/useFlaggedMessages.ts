import { useCallback, useEffect, useState } from 'react';
import type { ClusterSummaryDto } from '../../../dtos/cluster.dto';
import { clusterService, type IClusterService } from '../../../services/cluster.service';

export interface UseFlaggedMessagesResult {
  flagged: readonly ClusterSummaryDto[];
  isLoading: boolean;
  error: string | null;
  reload: () => void;
}

/** Loads the groups of near-identical posts for the followed channels and chosen period. */
export function useFlaggedMessages(
  channelIds: readonly string[],
  days: number,
  service: IClusterService = clusterService,
): UseFlaggedMessagesResult {
  const [flagged, setFlagged] = useState<readonly ClusterSummaryDto[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  const channelKey = channelIds.join(',');

  useEffect(() => {
    if (channelKey === '') {
      setFlagged([]);
      setIsLoading(false);
      setError(null);
      return;
    }
    let isCurrent = true;
    setIsLoading(true);
    setError(null);
    service
      .getClusters({ days, channelIds: channelKey.split(',') })
      .then((result) => {
        if (!isCurrent) return;
        // Widest spread first: a text pushed by many channels matters most.
        setFlagged([...result].sort((a, b) => b.channelsCount - a.channelsCount));
        setIsLoading(false);
      })
      .catch((err: unknown) => {
        if (!isCurrent) return;
        setError(err instanceof Error ? err.message : 'Could not load flagged messages.');
        setIsLoading(false);
      });
    return () => {
      isCurrent = false;
    };
  }, [channelKey, days, service, reloadToken]);

  const reload = useCallback(() => setReloadToken((n) => n + 1), []);

  return { flagged, isLoading, error, reload };
}
