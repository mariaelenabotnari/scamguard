import { describe, expect, it } from 'vitest';
import type { ChannelDetailDto } from '../../dtos/channel.dto';
import { DEFAULT_MOCK_CHANNEL_DETAIL } from '../../mocks/channel.mock';
import { summariseChannel } from './profile';

function withClusters(delays: number[], extra: Partial<ChannelDetailDto> = {}): ChannelDetailDto {
  return {
    ...DEFAULT_MOCK_CHANNEL_DETAIL,
    ...extra,
    joinedClusters: delays.map((d, i) => ({
      clusterId: `c${i}`,
      headlineSummary: 'x',
      narrativeCategory: 'y',
      postedAt: 't',
      delaySeconds: d,
      similarityScore: 0.9,
    })),
  };
}

describe('summariseChannel', () => {
  it('counts first posts vs follows and uses the median delay of the follows', () => {
    const s = summariseChannel(withClusters([0, 60, 120, 600]));
    expect(s.repeatedCount).toBe(4);
    expect(s.firstCount).toBe(1);
    expect(s.followedCount).toBe(3);
    expect(s.medianDelaySeconds).toBe(120);
  });

  it('says there is not enough data instead of showing a level', () => {
    const s = summariseChannel(withClusters([0], { riskBand: 'low' }));
    expect(s.hasEnoughData).toBe(false);
    expect(s.levelLabel).toBe('Not enough data yet');
    expect(s.levelTone).toBe('neutral');
  });

  it('trusts the backend flag when present', () => {
    const s = summariseChannel(withClusters([0, 30, 60], { hasSufficientData: false }));
    expect(s.hasEnoughData).toBe(false);
  });

  it('has no delay when the channel was always first', () => {
    expect(summariseChannel(withClusters([0, 0, 0])).medianDelaySeconds).toBeNull();
  });
});
