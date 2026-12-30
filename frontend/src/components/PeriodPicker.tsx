import { useState } from 'react';
import {
  datesProblem,
  isSamePeriod,
  PERIOD_OPTIONS,
  toDates,
  today,
  type Period,
} from '../lib/period';
import { usePeriod } from '../lib/usePeriod';
import { Input } from './ui';

interface DateRangeProps {
  initial: { from: string; to: string };
  onChange: (period: Period) => void;
}

/** Two dates. They are applied as soon as both can be used. */
function DateRange({ initial, onChange }: DateRangeProps) {
  const [dates, setDates] = useState({ from: initial.from, to: initial.to });
  const problem = datesProblem(dates.from, dates.to);

  const change = (part: Partial<typeof dates>) => {
    const next = { ...dates, ...part };
    setDates(next);
    if (!datesProblem(next.from, next.to)) onChange({ kind: 'dates', ...next });
  };

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Input
          type="date"
          label="From"
          value={dates.from}
          max={today()}
          onChange={(e) => change({ from: e.target.value })}
        />
        <Input
          type="date"
          label="To"
          value={dates.to}
          max={today()}
          onChange={(e) => change({ to: e.target.value })}
        />
      </div>
      {problem ? (
        <p role="alert" className="text-xs font-medium text-status-dangerText">
          {problem}
        </p>
      ) : (
        <p className="text-xs text-ink-muted">
          Both days are included. A new channel starts with its last 30 days of posts, so older
          dates can be empty.
        </p>
      )}
    </div>
  );
}

/** Chooses the period for every page. */
export function PeriodPicker({ onChange }: { onChange?: () => void }) {
  const [period, setPeriod] = usePeriod();
  const choose = (next: Period) => {
    setPeriod(next);
    onChange?.();
  };
  const options = [
    ...PERIOD_OPTIONS.map((option) => ({
      ...option,
      isActive: isSamePeriod(option.period, period),
    })),
    { label: 'Custom dates', period: toDates(period), isActive: period.kind === 'dates' },
  ];

  return (
    <div className="space-y-3">
      <div
        role="radiogroup"
        aria-label="Time period"
        className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5"
      >
        {options.map(({ label, period: option, isActive }) => (
          <button
            key={label}
            type="button"
            role="radio"
            aria-checked={isActive}
            onClick={() => choose(option)}
            className={`h-10 rounded-badge text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
              isActive
                ? 'bg-brand-700 text-white shadow-pill'
                : 'bg-surface-muted text-ink-secondary hover:bg-brand-100'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {period.kind === 'dates' ? <DateRange initial={period} onChange={choose} /> : null}
    </div>
  );
}
