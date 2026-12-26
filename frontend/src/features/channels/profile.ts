import type { ChannelDetailDto } from '../../dtos/channel.dto';

export interface ChannelProfileSummary {
  repeatedCount: number;
  firstCount: number;
  followedCount: number;
  /** Median seconds this channel posts after the first channel, over the times it was not first. */
  medianDelaySeconds: number | null;
  hasEnoughData: boolean;
  levelLabel: string;
  levelTone: 'low' | 'medium' | 'high' | 'neutral';
}

const MIN_CLUSTERS_FOR_LEVEL = 3;

function median(values: readonly number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? Math.round((sorted[mid - 1] + sorted[mid]) / 2) : sorted[mid];
}

/** Plain-language facts about a channel, using only fields both mock and real API provide. */
export function summariseChannel(channel: ChannelDetailDto): ChannelProfileSummary {
  const joined = channel.joinedClusters;
  const followed = joined.filter((c) => c.delaySeconds > 0);
  const hasEnoughData = channel.hasSufficientData ?? joined.length >= MIN_CLUSTERS_FOR_LEVEL;

  const levelLabel = !hasEnoughData
    ? 'Not enough data yet'
    : channel.riskBand === 'high'
      ? 'High coordination'
      : channel.riskBand === 'medium'
        ? 'Medium coordination'
        : 'Low coordination';

  return {
    repeatedCount: joined.length,
    firstCount: joined.length - followed.length,
    followedCount: followed.length,
    medianDelaySeconds: median(followed.map((c) => c.delaySeconds)),
    hasEnoughData,
    levelLabel,
    levelTone: hasEnoughData ? channel.riskBand : 'neutral',
  };
}
