import type { NavItemDto, ShellSummaryDto } from '../dtos/layout.dto';

export const PRIMARY_NAV_ITEMS: readonly NavItemDto[] = [
  { id: 'overview', label: 'Overview', path: '/', icon: 'gauge-high' },
  { id: 'clusters', label: 'Clusters', path: '/clusters', icon: 'diagram-project' },
  { id: 'channels', label: 'Channels', path: '/channels', icon: 'tower-broadcast' },
  { id: 'alerts', label: 'Alerts', path: '/alerts', icon: 'bell' },
];

export const MOCK_SHELL_SUMMARY: ShellSummaryDto = { unreadAlertsCount: 3 };
