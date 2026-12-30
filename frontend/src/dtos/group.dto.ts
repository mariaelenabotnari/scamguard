import type { Period } from '../lib/period';
import type { FollowedChannelDto } from './channel.dto';

export type MatchKind = 'forward' | 'exact' | 'near' | 'reworded';

export interface NarrativeLabelDto {
  status: 'possible_narrative' | 'no_narrative' | 'not_checked';
  narrative: string | null;
  score: number | null;
}

/** One channel's first post of a message. */
export interface GroupChannelDto {
  channelId: string;
  handle: string;
  title: string;
  /** False for channels only other accounts follow. */
  followed: boolean;
  postedAt: string;
  delaySeconds: number;
  similarity: number;
  /** How it relates to the first post; null for the first post itself. */
  matchKind: MatchKind | null;
  url: string | null;
}

/** The same message, posted by at least two channels. */
export interface PostGroupDto {
  id: string;
  text: string;
  label: NarrativeLabelDto;
  matchKind: MatchKind;
  averageSimilarity: number;
  channelsCount: number;
  postsCount: number;
  spanSeconds: number;
  firstPostedAt: string;
  lastPostedAt: string;
  channels: readonly GroupChannelDto[];
}

export interface GroupPostDto extends GroupChannelDto {
  id: string;
  isDeletedAtSource: boolean;
  text: string;
  /** Word differences from the first post; empty when nothing useful can be marked. */
  diff: readonly { text: string; isChanged: boolean }[];
}

export interface PostGroupDetailDto extends PostGroupDto {
  posts: readonly GroupPostDto[];
}

export interface GroupFilterDto {
  period?: Period;
  channelIds?: readonly string[];
  narrative?: string;
  flaggedOnly?: boolean;
  query?: string;
}

/** A post that no other collected channel repeated. */
export interface SinglePostDto {
  id: string;
  channelId: string;
  handle: string;
  title: string;
  /** False for popular channels that are not on the account's list. */
  followed: boolean;
  postedAt: string;
  text: string;
  label: NarrativeLabelDto;
  url: string | null;
}

/** One page of single posts. */
export interface SinglePostsDto {
  total: number;
  /** Posts of the same channels and period without a label yet. */
  unchecked: number;
  checking: boolean;
  posts: readonly SinglePostDto[];
}

export interface SinglePostFilterDto {
  period: Period;
  channelId?: string;
  followedOnly?: boolean;
  flaggedOnly?: boolean;
  narrative?: string;
  query?: string;
  page: number;
  perPage: number;
}

export type AlertSeverity = 'high' | 'medium' | 'low';

/** A channel not on the list that posts the same messages as the channels on it. */
export interface SuggestionDto {
  channelId: string;
  handle: string;
  title: string;
  sharedCount: number;
  medianGapSeconds: number;
  withChannels: readonly string[];
  category: string | null;
  note: string | null;
  sourceUrl: string | null;
}

export interface SuggestionsDto {
  downloading: boolean;
  checkedChannels: number;
  listedChannels: number;
  channels: readonly SuggestionDto[];
}

export interface AlertDto {
  id: string;
  severity: AlertSeverity;
  createdAt: string;
  group: PostGroupDto;
}

export interface AnalysisStatusDto {
  state: 'idle' | 'running';
  stage: string | null;
  lastFinishedAt: string | null;
  failed: boolean;
  narrativeModelInstalled: boolean;
}

export interface SearchMessageHitDto {
  id: string;
  channelId: string;
  handle: string;
  postedAt: string;
  snippet: string;
  groupId: string | null;
  url: string | null;
}

export interface SearchResultsDto {
  query: string;
  channels: readonly FollowedChannelDto[];
  messages: readonly SearchMessageHitDto[];
  groups: readonly PostGroupDto[];
}
