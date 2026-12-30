import { PagedList } from '../../../components/PagedList';
import { Card, EmptyState, Icon } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { findChannelPairs } from '../channelPairs';
import { formatDuration, plural } from '../wording';

export interface ChannelPairsProps {
  groups: readonly PostGroupDto[];
  /** Opens the messages both channels posted. */
  onOpen: (channelIds: string) => void;
}

const PER_PAGE = 15;

export function ChannelPairs({ groups, onOpen }: ChannelPairsProps) {
  const pairs = findChannelPairs(groups);
  if (pairs.length === 0) {
    return (
      <EmptyState
        icon="share-nodes"
        title="No pairs"
        description="No two channels posted more than one of the same messages in this period."
      />
    );
  }
  return (
    <PagedList items={pairs} perPage={PER_PAGE}>
      {(visible) => (
        <Card padding="none">
          <ul aria-label="Channels that repeat each other" className="divide-y divide-brand-100">
            {visible.map((pair) => (
              <li key={pair.id}>
                <button
                  type="button"
                  onClick={() => onOpen(pair.id)}
                  className="flex w-full flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3.5 text-left text-xs transition-colors hover:bg-surface-muted"
                >
                  <span className="flex flex-wrap items-center gap-2 text-sm font-bold text-ink-primary">
                    {pair.channels[0].handle}
                    <Icon name="share-nodes" className="text-xs text-brand-400" />
                    {pair.channels[1].handle}
                  </span>
                  <span className="text-ink-secondary">
                    <strong>{plural(pair.messages, 'same message')}</strong>
                    {pair.flagged > 0 ? (
                      <span className="font-semibold text-status-dangerText">
                        , {pair.flagged} marked as possible disinformation
                      </span>
                    ) : null}
                    {' · usually '}
                    {formatDuration(pair.medianGapSeconds)} apart
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </PagedList>
  );
}
