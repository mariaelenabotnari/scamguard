import type { IconName } from '../components/ui';

export interface NavItemDto {
  id: string;
  label: string;
  path: string;
  icon: IconName;
}

export interface ShellSummaryDto {
  unreadAlertsCount: number;
}
