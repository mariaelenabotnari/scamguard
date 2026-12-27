export interface PeriodOption {
  days: number;
  label: string;
}

export const PERIOD_OPTIONS: readonly PeriodOption[] = [
  { days: 1, label: '24 hours' },
  { days: 3, label: '3 days' },
  { days: 7, label: '7 days' },
  { days: 30, label: '30 days' },
];
