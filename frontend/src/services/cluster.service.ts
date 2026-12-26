import type {
  ClusterDetailDto,
  ClusterFilterDto,
  ClusterSummaryDto,
} from '../dtos/cluster.dto';
import { httpClient, isMockMode, type IHttpClient } from '../lib/api/http-client';
import {
  DEFAULT_CLUSTER_DETAIL,
  MOCK_CLUSTERS,
  NARRATIVE_CATEGORIES,
} from '../mocks/cluster.mock';

export interface IClusterService {
  getClusters(filter?: ClusterFilterDto): Promise<readonly ClusterSummaryDto[]>;
  getClusterDetail(clusterId: string): Promise<ClusterDetailDto>;
  /** Pulls the newest Telegram posts and re-runs the analysis (needs a signed-in account). */
  refreshFromTelegram(): Promise<void>;
  getNarrativeCategories(): readonly string[];
}

export class ClusterService implements IClusterService {
  constructor(private readonly client: IHttpClient = httpClient) {}

  getNarrativeCategories(): readonly string[] {
    return NARRATIVE_CATEGORIES;
  }

  async getClusters(filter: ClusterFilterDto = {}): Promise<readonly ClusterSummaryDto[]> {
    const { category = 'all', query = '', days, channelIds } = filter;

    if (isMockMode()) {
      const normalizedQuery = query.trim().toLowerCase();
      const filtered = MOCK_CLUSTERS.filter((cluster) => {
        const matchesCategory =
          !category || category === 'all' || cluster.narrativeCategory === category;
        const matchesQuery =
          !normalizedQuery ||
          cluster.headlineSummary.toLowerCase().includes(normalizedQuery) ||
          cluster.representativeSnippet.toLowerCase().includes(normalizedQuery) ||
          cluster.narrativeCategory.toLowerCase().includes(normalizedQuery) ||
          cluster.participants.some((p) =>
            p.handle.toLowerCase().includes(normalizedQuery),
          );
        const matchesChannels =
          !channelIds ||
          channelIds.length === 0 ||
          cluster.participants.some((p) => channelIds.includes(p.channelId));
        return matchesCategory && matchesQuery && matchesChannels;
      });
      return Promise.resolve(filtered);
    }

    const params = new URLSearchParams();
    if (category && category !== 'all') params.set('category', category);
    if (query.trim()) params.set('q', query.trim());
    if (days) params.set('days', String(days));
    if (channelIds && channelIds.length > 0) params.set('channels', channelIds.join(','));
    const qs = params.toString();
    return this.client.get<readonly ClusterSummaryDto[]>(
      `/clusters${qs ? `?${qs}` : ''}`,
    );
  }

  async refreshFromTelegram(): Promise<void> {
    if (isMockMode()) {
      return Promise.resolve();
    }
    await this.client.post<Record<string, never>, unknown>('/collector/run', {});
    await this.client.post<Record<string, never>, unknown>('/analysis/run', {});
  }

  async getClusterDetail(clusterId: string): Promise<ClusterDetailDto> {
    if (isMockMode()) {
      const summary = MOCK_CLUSTERS.find((c) => c.id === clusterId) ?? MOCK_CLUSTERS[0];
      return Promise.resolve({
        ...DEFAULT_CLUSTER_DETAIL,
        summary,
      });
    }
    return this.client.get<ClusterDetailDto>(`/clusters/${clusterId}`);
  }
}

export const clusterService: IClusterService = new ClusterService();
