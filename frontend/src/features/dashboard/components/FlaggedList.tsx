import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Card, Icon } from '../../../components/ui';
import type { ClusterSummaryDto } from '../../../dtos/cluster.dto';
import { clusterService, type IClusterService } from '../../../services/cluster.service';
import { describeMatch, formatDelay, type MatchLabel } from '../matchLabel';
import { ChannelWording } from './ChannelWording';

export interface FlaggedListProps {
  flagged: readonly ClusterSummaryDto[];
  followedIds: ReadonlySet<string>;
  service?: IClusterService;
}

const TONE_STYLES: Record<MatchLabel['tone'], string> = {
  same: 'bg-status-dangerBg text-status-dangerText',
  close: 'bg-status-warningBg text-status-warningText',
  loose: 'bg-status-infoBg text-status-infoText',
};

function isDisinfoCategory(category: string): boolean {
  return category !== '' && !category.toLowerCase().startsWith('other');
}

function FlaggedCard({
  cluster,
  followedIds,
  service,
}: {
  cluster: ClusterSummaryDto;
  followedIds: ReadonlySet<string>;
  service: IClusterService;
}) {
  const [showWording, setShowWording] = useState(false);
  const first = cluster.participants[0];

  return (
    <Card className="space-y-4">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-base font-bold text-ink-primary">
            {cluster.channelsCount} channels posted the same message
          </h3>
          {isDisinfoCategory(cluster.narrativeCategory) ? (
            <Badge variant="medium">{cluster.narrativeCategory}</Badge>
          ) : null}
        </div>
        <p className="mt-0.5 text-xs text-ink-muted">
          {cluster.firstPostedAt}
          {cluster.spanMinutes > 0 ? ` · all within ${cluster.spanMinutes} min` : ''}
        </p>
      </div>

      <figure className="rounded-badge bg-surface-muted/80 p-3.5">
        <blockquote className="text-sm leading-relaxed text-ink-primary">
          “{cluster.representativeSnippet}”
        </blockquote>
        {first ? (
          <figcaption className="mt-1.5 text-xs text-ink-muted">
            First posted by {first.handle}
          </figcaption>
        ) : null}
      </figure>

      <ol aria-label="Who posted it, in order" className="space-y-1.5">
        {cluster.participants.map((p, index) => {
          const match = describeMatch(p.similarityScore, index === 0);
          return (
            <li
              key={`${p.channelId}-${p.postedAt}-${index}`}
              className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs"
            >
              <span
                aria-hidden="true"
                className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-100 text-[10px] font-bold text-brand-800"
              >
                {index + 1}
              </span>
              <Link
                to={`/channels/${p.channelId}`}
                className="font-semibold text-ink-primary hover:text-brand-700 hover:underline"
              >
                {p.handle}
              </Link>
              {followedIds.has(p.channelId) ? null : (
                <span className="rounded-full bg-surface-muted px-2 py-0.5 text-[10px] font-medium text-ink-muted">
                  not followed
                </span>
              )}
              <span className="text-ink-muted">
                {p.postedAt} · {formatDelay(index === 0 ? 0 : p.delaySeconds)}
              </span>
              <span
                title={`${Math.round(p.similarityScore * 100)}% similar to the first post`}
                className={`ml-auto rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${TONE_STYLES[match.tone]}`}
              >
                {match.text}
              </span>
            </li>
          );
        })}
      </ol>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-brand-100 pt-3">
        <button
          type="button"
          onClick={() => setShowWording((v) => !v)}
          aria-expanded={showWording}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
        >
          <Icon name={showWording ? 'chevron-up' : 'chevron-down'} className="text-[10px]" />
          <span>{showWording ? 'Hide' : 'Show'} each channel&apos;s wording</span>
        </button>
        <Link
          to={`/clusters/${cluster.id}`}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted hover:text-brand-700 hover:underline"
        >
          <span>Full comparison</span>
          <Icon name="arrow-right" className="text-[10px]" />
        </Link>
      </div>

      {showWording ? <ChannelWording clusterId={cluster.id} service={service} /> : null}
    </Card>
  );
}

/** Step 3: each flagged message, with every channel that posted something similar. */
export function FlaggedList({ flagged, followedIds, service = clusterService }: FlaggedListProps) {
  return (
    <ul className="space-y-4">
      {flagged.map((cluster) => (
        <li key={cluster.id}>
          <FlaggedCard cluster={cluster} followedIds={followedIds} service={service} />
        </li>
      ))}
    </ul>
  );
}
