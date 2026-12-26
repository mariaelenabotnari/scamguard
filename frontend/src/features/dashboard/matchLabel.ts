export interface MatchLabel {
  text: string;
  tone: 'same' | 'close' | 'loose';
}

/** Plain-language version of a similarity score (0 to 1) against the first post. */
export function describeMatch(score: number, isFirst: boolean): MatchLabel {
  if (isFirst) return { text: 'First post', tone: 'same' };
  if (score >= 0.97) return { text: 'Identical', tone: 'same' };
  if (score >= 0.85) return { text: 'Almost identical', tone: 'close' };
  return { text: 'Reworded', tone: 'loose' };
}

export function formatDelay(seconds: number): string {
  if (seconds <= 0) return 'first';
  if (seconds < 60) return `${seconds} sec later`;
  if (seconds < 3600) return `${Math.round(seconds / 60)} min later`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h later`;
  return `${Math.round(seconds / 86400)} d later`;
}
