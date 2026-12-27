import { PERIOD_OPTIONS } from './periods';

export interface PeriodPickerProps {
  days: number;
  onChange: (days: number) => void;
}

/** How far back to look. */
export function PeriodPicker({ days, onChange }: PeriodPickerProps) {
  return (
    <div
      role="radiogroup"
      aria-label="Time period"
      className="grid grid-cols-2 gap-2 sm:grid-cols-4"
    >
      {PERIOD_OPTIONS.map((option) => {
        const isActive = option.days === days;
        return (
          <button
            key={option.days}
            type="button"
            role="radio"
            aria-checked={isActive}
            onClick={() => onChange(option.days)}
            className={`h-10 rounded-badge text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
              isActive
                ? 'bg-brand-700 text-white shadow-pill'
                : 'bg-surface-muted text-ink-secondary hover:bg-brand-100'
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
