import type { PostGroupDto } from './group.dto';

export type WatchlistStatus = 'active' | 'paused';
/** `unknown`: nothing analysed yet, or no narrative model installed on the server. */
export type RiskBand = 'low' | 'medium' | 'high' | 'unknown';

export interface RiskPointsDto {
  narratives: number;
  partners: number;
  speed: number;
  sharedPosts: number;
}

export interface ChannelRiskDto {
  score: number;
  band: RiskBand;
  summary: string;
  points: RiskPointsDto;
  postsCount: number;
  sharedGroupsCount: number;
  flaggedGroupsCount: number;
  mainNarrative: string | null;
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
