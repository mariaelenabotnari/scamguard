import { Card } from '../../../components/ui';
import type { SuggestionDto } from '../../../dtos/group.dto';
import { formatDuration } from '../../messages/wording';
import { FollowButton } from './FollowButton';

/** Channels not on the list that posted the same messages in the chosen period. */
export function SuggestedChannels({ channels }: { channels: readonly SuggestionDto[] }) {
  return (
    <Card padding="none">
      <ul aria-label="Suggested channels" className="divide-y divide-brand-100">
        {channels.map((channel) => (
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
