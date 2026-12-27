import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Card } from '../../../components/ui';
import { groupService } from '../../../services/group.service';
import { formatDuration } from '../../messages/wording';
import { FollowButton } from './FollowButton';

const REFRESH_WHILE_DOWNLOADING_MS = 15_000;

/** Channels not on the list that posted the same messages in the chosen period. */
export function SuggestedChannels({ days }: { days: number }) {
  const { data } = useQuery({
    queryKey: ['suggestions', { days }],
    queryFn: () => groupService.suggestions(days),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.downloading ? REFRESH_WHILE_DOWNLOADING_MS : false,
  });
  if (!data || (data.channels.length === 0 && !data.downloading)) return null;
  return (
    <Card padding="none">
      <div className="space-y-1 border-b border-brand-100 px-5 py-4">
        <h2 className="text-sm font-bold text-ink-primary">Suggested channels</h2>
        <p className="text-xs text-ink-muted">
          Not on your list, but they posted the same messages as your channels. Sharing news is
          normal and says nothing bad about a channel.
        </p>
        {data.downloading ? (
          <p role="status" className="text-xs font-semibold text-brand-700">
            Downloading popular channels: {data.checkedChannels} of {data.listedChannels}…
          </p>
        ) : null}
      </div>
      <ul aria-label="Suggested channels" className="divide-y divide-brand-100">
        {data.channels.map((channel) => (
          <li
            key={channel.channelId}
            className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-xs"
          >
            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="text-sm font-bold text-ink-primary">
                <a
                  href={`https://t.me/${channel.handle.slice(1)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-brand-700 hover:underline"
                >
                  {channel.handle}
                </a>
                <span className="ml-2 text-xs font-medium text-ink-muted">
                  {channel.category ? `${channel.category} · ` : ''}
                  {channel.title}
                </span>
              </p>
              <p className="text-ink-secondary">
                <strong>{channel.sharedCount}</strong> of the same messages as{' '}
                {channel.withChannels.join(', ')}, usually{' '}
                {formatDuration(channel.medianGapSeconds)} apart
              </p>
              {channel.note && channel.sourceUrl ? (
                <a
                  href={channel.sourceUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="text-ink-muted underline hover:text-brand-700"
                >
                  {channel.note}
                </a>
              ) : null}
            </div>
            <FollowButton handle={channel.handle} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
