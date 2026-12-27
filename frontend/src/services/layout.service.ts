import type { NavItemDto, ShellSummaryDto } from '../dtos/layout.dto';
import { httpClient } from '../lib/api/http-client';

export const NAV_ITEMS: readonly NavItemDto[] = [
  { id: 'overview', label: 'Overview', path: '/', icon: 'gauge-high' },
  { id: 'messages', label: 'Shared messages', path: '/messages', icon: 'diagram-project' },
  { id: 'channels', label: 'Channels', path: '/channels', icon: 'tower-broadcast' },
  { id: 'alerts', label: 'Alerts', path: '/alerts', icon: 'bell' },
];

export const layoutService = {
  summary: () => httpClient.get<ShellSummaryDto>('/meta/shell-summary'),
};
