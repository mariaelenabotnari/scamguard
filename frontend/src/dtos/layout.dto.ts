import type { IconName } from '../components/ui';

export interface NavItemDto {
  id: string;
  label: string;
  path: string;
  icon: IconName;
  badgeCount?: number;
}

export interface ShellSummaryDto {
  unreadAlertsCount: number;
}
