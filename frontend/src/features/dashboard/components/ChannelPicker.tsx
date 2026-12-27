import type { FollowedChannelDto } from '../../../dtos/channel.dto';

export interface ChannelPickerProps {
  channels: readonly FollowedChannelDto[];
  /** Channel ids; empty means all channels. */
  selected: readonly string[];
  onChange: (selected: readonly string[]) => void;
}

export function ChannelPicker({ channels, selected, onChange }: ChannelPickerProps) {
  const chip = (isOn: boolean) =>
    `rounded-full px-3 py-1 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
      isOn ? 'bg-brand-700 text-white' : 'bg-surface-muted text-ink-secondary hover:bg-brand-100'
    }`;
  return (
    <div role="group" aria-label="Channels" className="flex flex-wrap gap-2">
      <button
        type="button"
        aria-pressed={selected.length === 0}
        onClick={() => onChange([])}
        className={chip(selected.length === 0)}
      >
        All channels
      </button>
      {channels.map(({ id, handle }) => {
        const isOn = selected.includes(id);
        return (
          <button
            key={id}
            type="button"
            aria-pressed={isOn}
            onClick={() => onChange(isOn ? selected.filter((s) => s !== id) : [...selected, id])}
            className={chip(isOn)}
          >
            {handle}
          </button>
        );
      })}
    </div>
  );
}
