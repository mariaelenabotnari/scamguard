import type { PostGroupDto } from './group.dto';

export type WatchlistStatus = 'active' | 'paused';
/** `unknown`: nothing analysed yet, or no narrative model installed on the server. */
export type RiskBand = 'low' | 'medium' | 'high' | 'unknown';

export interface ChannelRiskDto {
  score: number;
  band: RiskBand;
  summary: string;
  postsCount: number;
  sharedGroupsCount: number;
  flaggedGroupsCount: number;
  mainNarrative: string | null;
  /** Posts that other channels published too, and those of them that are possible disinformation. */
  sharedPostsCount: number;
  flaggedPostsCount: number;
  /** The channel that repeatedly posted the same possible disinformation. */
  topPartner: string | null;
  topPartnerCount: number;
  typicalGapSeconds: number | null;
}

export interface FollowedChannelDto {
  id: string;
  handle: string;
  title: string;
  language: 'RO' | 'RU' | 'MIXED';
  subscribersCount: number;
  lastCollectedAt: string | null;
  lastError: string | null;
  status: WatchlistStatus;
  addedAt: string;
  risk: ChannelRiskDto;
  /** Daily scores, oldest first. */
  scoreHistory: readonly number[];
}

export interface ChannelPartnerDto {
  channelId: string;
  handle: string;
  title: string;
  followed: boolean;
  sharedGroupsCount: number;
  flaggedGroupsCount: number;
  medianGapSeconds: number;
}

export interface ChannelDetailDto extends FollowedChannelDto {
  history: readonly { day: string; score: number }[];
  partners: readonly ChannelPartnerDto[];
  groups: readonly PostGroupDto[];
}
