import { Link } from 'react-router-dom';
import { Icon } from '../../../components/ui';
import type { WatchlistChannelDto } from '../../../dtos/channel.dto';

export interface ChannelPickerProps {
  channels: readonly WatchlistChannelDto[];
}

/** Step 1: the channels being followed. Adding, pausing and removing happen on the Channels page. */
export function ChannelPicker({ channels }: ChannelPickerProps) {
  return (
    <div className="space-y-3">
      {channels.length > 0 ? (
        <ul className="flex flex-wrap gap-2" aria-label="Followed channels">
          {channels.map((channel) => (
            <li
              key={channel.id}
              title={channel.status === 'paused' ? 'Paused: not included below' : undefined}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                channel.status === 'active'
                  ? 'bg-brand-100 text-brand-800'
                  : 'bg-surface-muted text-ink-muted line-through'
              }`}
            >
              {channel.handle}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-ink-muted">You are not following any channels yet.</p>
      )}
      <Link
        to="/channels"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
      >
        <Icon name={channels.length > 0 ? 'gear' : 'plus'} className="text-[11px]" />
        <span>{channels.length > 0 ? 'Manage channels' : 'Add channels'}</span>
      </Link>
    </div>
  );
}
