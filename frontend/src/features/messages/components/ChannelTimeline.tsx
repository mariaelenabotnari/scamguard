import { Link } from 'react-router-dom';
import { Icon } from '../../../components/ui';
import type { GroupChannelDto } from '../../../dtos/group.dto';
import { FollowButton } from '../../channels/components/FollowButton';
import { formatDuration, MATCH_TEXT } from '../wording';

export interface ChannelTimelineProps {
  channels: readonly GroupChannelDto[];
  /** Show only the first channels and your own, with the number of hidden ones. */
  limit?: number;
}

/** Who posted the message, in order, and how long after the first channel. */
export function ChannelTimeline({ channels, limit = channels.length }: ChannelTimelineProps) {
  const shown = channels.filter((channel, index) => index < limit || channel.followed);
  const hidden = channels.length - shown.length;
  return (
    <ol
      aria-label="Who posted it, in order"
      className="ml-1.5 self-start border-l-2 border-brand-100"
    >
      {shown.map((channel, index) => (
        <li
          key={channel.channelId}
          className="relative flex flex-wrap items-center gap-x-3 gap-y-0.5 py-1.5 pl-5 text-xs"
        >
          <span
            aria-hidden="true"
            className={`absolute -left-[7px] h-3 w-3 rounded-full border-2 border-surface-card ${
              index === 0 ? 'bg-brand-700' : 'bg-brand-300'
            }`}
          />
          <span className="w-20 shrink-0 font-semibold text-ink-secondary" title={channel.postedAt}>
            {index === 0 ? 'First' : `+${formatDuration(channel.delaySeconds)}`}
          </span>
          {channel.followed ? (
            <Link
              to={`/channels/${channel.channelId}`}
              className="font-bold text-ink-primary hover:text-brand-700 hover:underline"
            >
              {channel.handle}
            </Link>
          ) : (
            <span className="inline-flex flex-wrap items-center gap-1.5 font-bold text-ink-secondary">
              {channel.handle}
              <span className="font-medium text-ink-muted">not on your list</span>
              <FollowButton handle={channel.handle} />
            </span>
          )}
          {channel.matchKind ? (
            <span className="text-ink-muted" title={MATCH_TEXT[channel.matchKind].explanation}>
              {MATCH_TEXT[channel.matchKind].label}
            </span>
          ) : null}
          {channel.url ? (
            <a
              href={channel.url}
              target="_blank"
              rel="noreferrer"
              aria-label={`Open the post of ${channel.handle} in Telegram`}
              className="ml-auto text-brand-600 hover:text-brand-800"
            >
              <Icon name="telegram" />
            </a>
          ) : null}
        </li>
      ))}
      {hidden > 0 ? (
        <li className="py-1.5 pl-5 text-xs text-ink-muted">and {hidden} more</li>
      ) : null}
    </ol>
  );
}
