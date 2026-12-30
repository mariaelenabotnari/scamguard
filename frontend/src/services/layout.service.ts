import type { NavItemDto, ShellSummaryDto } from '../dtos/layout.dto';
import { httpClient } from '../lib/api/http-client';

export const NAV_ITEMS: readonly NavItemDto[] = [
  { id: 'channels', label: 'Channels', path: '/', icon: 'tower-broadcast' },
  { id: 'messages', label: 'Repeated messages', path: '/messages', icon: 'layer-group' },
  { id: 'single-posts', label: 'Posted by one channel', path: '/single-posts', icon: 'user' },
  { id: 'suggestions', label: 'Suggested channels', path: '/suggestions', icon: 'share-nodes' },
];

export const layoutService = {
  summary: () => httpClient.get<ShellSummaryDto>('/meta/shell-summary'),
};
