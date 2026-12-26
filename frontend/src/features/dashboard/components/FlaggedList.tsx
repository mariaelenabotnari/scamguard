import { Link } from 'react-router-dom';
import { Badge, Card, Icon } from '../../../components/ui';
import type { ClusterSummaryDto } from '../../../dtos/cluster.dto';

export interface FlaggedListProps {
  flagged: readonly ClusterSummaryDto[];
  followedIds: ReadonlySet<string>;
}

function formatDelay(seconds: number): string {
  if (seconds <= 0) return 'first';
  if (seconds < 60) return `+${seconds}s`;
  if (seconds < 3600) return `+${Math.round(seconds / 60)} min`;
  return `+${Math.round(seconds / 3600)} h`;
}

function isDisinfoCategory(category: string): boolean {
  return category !== '' && !category.toLowerCase().startsWith('other');
}

/** Step 3: each flagged message, with every channel that posted something similar. */
export function FlaggedList({ flagged, followedIds }: FlaggedListProps) {
  return (
    <ul className="space-y-4">
      {flagged.map((cluster) => (
        <li key={cluster.id}>
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-bold text-ink-primary">
                Posted by {cluster.channelsCount} channels
                {cluster.spanMinutes > 0 ? ` within ${cluster.spanMinutes} min` : ''}
              </span>
              {isDisinfoCategory(cluster.narrativeCategory) ? (
                <Badge variant="medium">{cluster.narrativeCategory}</Badge>
              ) : null}
            </div>

            <blockquote className="rounded-badge bg-surface-muted/80 p-3.5 text-sm leading-relaxed text-ink-secondary">
              “{cluster.representativeSnippet}”
            </blockquote>

            <div>
              <p className="mb-2 text-xs font-semibold text-ink-muted">
                Similar messages in these channels
              </p>
              <ul className="divide-y divide-brand-100 rounded-badge border border-brand-100">
                {cluster.participants.map((p, index) => (
                  <li
                    key={`${p.channelId}-${p.postedAt}-${index}`}
                    className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-3.5 py-2 text-xs"
                  >
                    <span className="flex items-center gap-2 font-semibold text-ink-primary">
                      <Link
                        to={`/channels/${p.channelId}`}
                        className="hover:text-brand-700 hover:underline"
                      >
                        {p.handle}
                      </Link>
                      {followedIds.has(p.channelId) ? null : (
                        <span className="rounded-full bg-surface-muted px-2 py-0.5 text-[10px] font-medium text-ink-muted">
                          not followed
                        </span>
                      )}
                    </span>
                    <span className="flex items-center gap-4 text-ink-muted">
                      <span>{p.postedAt}</span>
                      <span className="w-14 text-right font-semibold text-ink-secondary">
                        {formatDelay(p.delaySeconds)}
                      </span>
                      <span className="w-20 text-right">
                        {p.delaySeconds <= 0
                          ? 'original'
                          : `${Math.round(p.similarityScore * 100)}% match`}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <Link
              to={`/clusters/${cluster.id}`}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
            >
              <span>Compare the full texts</span>
              <Icon name="arrow-right" className="text-[10px]" />
            </Link>
          </Card>
        </li>
      ))}
    </ul>
  );
}
