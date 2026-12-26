import { useState } from 'react';
import { Button, Icon } from '../../../components/ui';
import type { WatchlistChannelDto } from '../../../dtos/channel.dto';
import { normalizeTelegramHandle } from '../../../services/channel.service';

export interface ChannelPickerProps {
  channels: readonly WatchlistChannelDto[];
  onAdd: (handleOrUrl: string) => Promise<void>;
  onRemove: (channel: WatchlistChannelDto) => Promise<void>;
}

/** Step 1: the channels being followed, as removable chips, plus one box to add more. */
export function ChannelPicker({ channels, onAdd, onRemove }: ChannelPickerProps) {
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!normalizeTelegramHandle(value)) {
      setError('Use @channel_name or a t.me/channel_name link.');
      return;
    }
    setIsBusy(true);
    setError(null);
    try {
      await onAdd(value);
      setValue('');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not add this channel.');
    } finally {
      setIsBusy(false);
    }
  };

  const remove = async (channel: WatchlistChannelDto) => {
    setError(null);
    try {
      await onRemove(channel);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not remove this channel.');
    }
  };

  return (
    <div className="space-y-3">
      {channels.length > 0 ? (
        <ul className="flex flex-wrap gap-2" aria-label="Followed channels">
          {channels.map((channel) => (
            <li
              key={channel.id}
              className={`inline-flex items-center gap-1.5 rounded-full py-1 pl-3 pr-1.5 text-xs font-semibold ${
                channel.status === 'active'
                  ? 'bg-brand-100 text-brand-800'
                  : 'bg-surface-muted text-ink-muted'
              }`}
            >
              <span>{channel.handle}</span>
              <button
                type="button"
                onClick={() => void remove(channel)}
                aria-label={`Stop following ${channel.handle}`}
                className="inline-flex h-5 w-5 items-center justify-center rounded-full hover:bg-black/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
              >
                <Icon name="xmark" className="text-[10px]" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      <form onSubmit={(e) => void submit(e)} className="flex gap-2">
        <input
          type="text"
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            setError(null);
          }}
          placeholder="@channel_name or t.me link"
          aria-label="Add a Telegram channel"
          aria-invalid={Boolean(error)}
          className="h-10 min-w-0 flex-1 rounded-badge border border-brand-200 bg-surface-card px-3.5 text-sm text-ink-primary placeholder:text-ink-muted focus:border-brand-700 focus:outline-none focus:ring-2 focus:ring-brand-200"
        />
        <Button type="submit" variant="secondary" leftIcon="plus" isLoading={isBusy}>
          Add
        </Button>
      </form>
      {error ? (
        <p role="alert" className="text-xs font-medium text-status-dangerText">
          {error}
        </p>
      ) : null}
    </div>
  );
}
