import type { GroupChannelDto, PostGroupDto } from '../../dtos/group.dto';
import { isFlagged } from './wording';

export interface ChannelPair {
  id: string;
  channels: readonly [GroupChannelDto, GroupChannelDto];
  messages: number;
  flagged: number;
  medianGapSeconds: number;
}

/** Pairs with one of your channels that posted at least two of the same messages. */
export function findChannelPairs(groups: readonly PostGroupDto[]): ChannelPair[] {
  const found = new Map<
    string,
    { channels: [GroupChannelDto, GroupChannelDto]; gaps: number[]; flagged: number }
  >();
  for (const group of groups) {
    const channels = [...group.channels].sort((a, b) => a.handle.localeCompare(b.handle));
    channels.forEach((a, i) => {
      for (const b of channels.slice(i + 1)) {
        // Two channels you don't follow are not your business.
        if (!a.followed && !b.followed) continue;
        const id = `${a.channelId},${b.channelId}`;
        const pair = found.get(id) ?? { channels: [a, b], gaps: [], flagged: 0 };
        pair.gaps.push(Math.abs(a.delaySeconds - b.delaySeconds));
        if (isFlagged(group)) pair.flagged += 1;
        found.set(id, pair);
      }
    });
  }
  return [...found]
    .filter(([, pair]) => pair.gaps.length >= 2)
    .map(([id, { channels, gaps, flagged }]) => ({
      id,
      channels,
      messages: gaps.length,
      flagged,
      medianGapSeconds: gaps.sort((a, b) => a - b)[Math.floor((gaps.length - 1) / 2)],
    }))
    .sort((a, b) => b.messages - a.messages || a.medianGapSeconds - b.medianGapSeconds);
}
