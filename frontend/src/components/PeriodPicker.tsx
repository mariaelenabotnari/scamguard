import { isSamePeriod, PERIOD_OPTIONS } from '../lib/period';
import { usePeriod } from '../lib/usePeriod';

/** Chooses the period for every page. */
export function PeriodPicker({ onChange }: { onChange?: () => void }) {
  const [period, setPeriod] = usePeriod();
  return (
    <div
      role="radiogroup"
      aria-label="Time period"
      className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5"
    >
      {PERIOD_OPTIONS.map((option) => {
        const isActive = isSamePeriod(option.period, period);
        return (
          <button
            key={option.label}
            type="button"
            role="radio"
            aria-checked={isActive}
            onClick={() => {
              setPeriod(option.period);
              onChange?.();
            }}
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
