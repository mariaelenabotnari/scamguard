/** The time the account looks at. It is the same on every page. */
export type Period = { kind: 'days'; days: number } | { kind: 'all' };

export const DEFAULT_PERIOD: Period = { kind: 'days', days: 7 };

export const PERIOD_OPTIONS: readonly { period: Period; label: string }[] = [
  { period: { kind: 'days', days: 1 }, label: '24 hours' },
  { period: { kind: 'days', days: 3 }, label: '3 days' },
  { period: { kind: 'days', days: 7 }, label: '7 days' },
  { period: { kind: 'days', days: 30 }, label: '30 days' },
  { period: { kind: 'all' }, label: 'All time' },
];

/** The API's filter for a period; empty for all time. */
export function periodParams(period: Period): Record<string, string> {
  return period.kind === 'days' ? { days: String(period.days) } : {};
}

export function isSamePeriod(a: Period, b: Period): boolean {
  return JSON.stringify(periodParams(a)) === JSON.stringify(periodParams(b));
}

/** Reads a saved period. Anything unreadable, or from an older version, becomes the default. */
export function parsePeriod(saved: string | null): Period {
  try {
    const value = JSON.parse(saved ?? 'null') as Partial<Record<string, unknown>> | null;
    if (value?.kind === 'all') return { kind: 'all' };
    const known = PERIOD_OPTIONS.find(
      ({ period }) =>
        period.kind === 'days' && value?.kind === 'days' && period.days === value.days,
    );
    return known?.period ?? DEFAULT_PERIOD;
  } catch {
    return DEFAULT_PERIOD;
  }
}
