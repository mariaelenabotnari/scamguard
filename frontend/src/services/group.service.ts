import type {
  AlertDto,
  AnalysisStatusDto,
  GroupFilterDto,
  PostGroupDetailDto,
  PostGroupDto,
  SearchResultsDto,
  SinglePostFilterDto,
  SinglePostsDto,
  SuggestionsDto,
} from '../dtos/group.dto';
import { periodParams, type Period } from '../lib/period';
import { httpClient } from '../lib/api/http-client';

function toQuery(filter: GroupFilterDto): string {
  const params = new URLSearchParams(filter.period && periodParams(filter.period));
  if (filter.channelIds?.length) params.set('channels', filter.channelIds.join(','));
  if (filter.narrative) params.set('narrative', filter.narrative);
  if (filter.flaggedOnly) params.set('flagged', 'true');
  if (filter.query?.trim()) params.set('q', filter.query.trim());
  const query = params.toString();
  return query ? `?${query}` : '';
}

function toSinglePostsQuery(filter: SinglePostFilterDto): string {
  const params = new URLSearchParams(periodParams(filter.period));
  if (filter.channelId) params.set('channels', filter.channelId);
  if (filter.followedOnly) params.set('followed', 'true');
  if (filter.narrative) params.set('narrative', filter.narrative);
  if (filter.flaggedOnly) params.set('flagged', 'true');
  if (filter.query?.trim()) params.set('q', filter.query.trim());
  params.set('page', String(filter.page));
  params.set('perPage', String(filter.perPage));
  return `?${params.toString()}`;
}

/** Messages that several channels posted, and what was found about them. */
export const groupService = {
  list: (filter: GroupFilterDto = {}) =>
    httpClient.get<readonly PostGroupDto[]>(`/groups${toQuery(filter)}`),
  detail: (id: string) => httpClient.get<PostGroupDetailDto>(`/groups/${encodeURIComponent(id)}`),
  singlePosts: (filter: SinglePostFilterDto) =>
    httpClient.get<SinglePostsDto>(`/single-posts${toSinglePostsQuery(filter)}`),
  suggestions: (period: Period) =>
    httpClient.get<SuggestionsDto>(`/suggestions${toQuery({ period })}`),
  narratives: () => httpClient.get<Readonly<Record<string, string>>>('/narratives'),
  alerts: () => httpClient.get<readonly AlertDto[]>('/alerts'),
  dismissAlert: (id: string) =>
    httpClient.post<object, void>(`/alerts/${encodeURIComponent(id)}/dismiss`, {}),
  dismissAllAlerts: () => httpClient.post<object, void>('/alerts/dismiss-all', {}),
  status: () => httpClient.get<AnalysisStatusDto>('/analysis/status'),
  search: (query: string) =>
    httpClient.get<SearchResultsDto>(`/search?q=${encodeURIComponent(query)}`),
};
