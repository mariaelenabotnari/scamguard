import type { ChannelDetailDto, FollowedChannelDto } from '../dtos/channel.dto';
import { httpClient } from '../lib/api/http-client';

/** The channels on the signed-in account's list. */
export const channelService = {
  list: () => httpClient.get<readonly FollowedChannelDto[]>('/watchlist'),
  detail: (id: string) => httpClient.get<ChannelDetailDto>(`/watchlist/${encodeURIComponent(id)}`),
  add: (handleOrUrl: string) =>
    httpClient.post<{ handleOrUrl: string }, FollowedChannelDto>('/watchlist', { handleOrUrl }),
  toggle: (id: string) =>
    httpClient.post<object, FollowedChannelDto>(`/watchlist/${encodeURIComponent(id)}/toggle`, {}),
  remove: (id: string) => httpClient.delete(`/watchlist/${encodeURIComponent(id)}`),
  /** Downloads new posts from Telegram; the server then analyses them in the background. */
  collect: () =>
    httpClient.post<object, { messagesSaved: number; errorMessage: string | null }>(
      '/collector/run',
      {},
    ),
};
