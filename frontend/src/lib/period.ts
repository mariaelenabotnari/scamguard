/** The time the account looks at. It is the same on every page. */
export type Period =
  | { kind: 'days'; days: number }
  | { kind: 'all' }
  /** Dates like 2026-12-01, both included. */
  | { kind: 'dates'; from: string; to: string };

export const DEFAULT_PERIOD: Period = { kind: 'days', days: 7 };

export const PERIOD_OPTIONS: readonly { period: Period; label: string }[] = [
  { period: { kind: 'days', days: 1 }, label: '24 hours' },
  { period: { kind: 'days', days: 3 }, label: '3 days' },
  { period: { kind: 'days', days: 7 }, label: '7 days' },
  { period: { kind: 'days', days: 30 }, label: '30 days' },
  { period: { kind: 'all' }, label: 'All time' },
];

const FIRST_DATE = '2013-01-01'; // the year Telegram started
const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Today in Moldova, where the server's days start and end. */
export function today(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Chisinau' }).format(new Date());
}

function daysBefore(day: string, days: number): string {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
}

/** What to tell the user about two dates that can't be used, or null when they are fine. */
export function datesProblem(from: string, to: string): string | null {
  if (!DATE.test(from) || !DATE.test(to)) return 'Choose both dates.';
  if (from < FIRST_DATE || to < FIRST_DATE) return 'Choose dates from 2013 or later.';
  if (from > to) return 'The first date must not be after the last date.';
  if (to > today()) return "The last date can't be in the future.";
  return null;
}

/** The dates to start from when someone switches to choosing their own. */
export function toDates(period: Period): Period {
  if (period.kind === 'dates') return period;
  const to = today();
  return { kind: 'dates', from: daysBefore(to, period.kind === 'days' ? period.days : 30), to };
}

/** The API's filter for a period; empty for all time. */
export function periodParams(period: Period): Record<string, string> {
  if (period.kind === 'dates') return { from: period.from, to: period.to };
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
    if (value?.kind === 'dates') {
      const [from, to] = [String(value.from), String(value.to)];
      return datesProblem(from, to) ? DEFAULT_PERIOD : { kind: 'dates', from, to };
    }
    const known = PERIOD_OPTIONS.find(
      ({ period }) =>
        period.kind === 'days' && value?.kind === 'days' && period.days === value.days,
    );
    return known?.period ?? DEFAULT_PERIOD;
  } catch {
    return DEFAULT_PERIOD;
  }
}
