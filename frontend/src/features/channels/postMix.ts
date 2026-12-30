export interface PostMix {
  flagged: number;
  shared: number;
  alone: number;
}

const DOTS = 100;

/**
 * Shares 100 dots between the kinds of posts. Every kind that exists gets at least one dot, so a
 * few suspicious posts among hundreds stay visible.
 */
export function toDots(mix: PostMix): PostMix {
  const total = mix.flagged + mix.shared + mix.alone;
  if (total === 0) return { flagged: 0, shared: 0, alone: 0 };
  const dots = (count: number) => (count ? Math.max(1, Math.round((count / total) * DOTS)) : 0);
  const result = { flagged: dots(mix.flagged), shared: dots(mix.shared), alone: dots(mix.alone) };
  // Rounding can give a few dots too many or too few; the largest kind takes the difference.
  const largest = (['alone', 'shared', 'flagged'] as const).reduce((a, b) =>
    result[b] > result[a] ? b : a,
  );
  result[largest] += DOTS - result.flagged - result.shared - result.alone;
  return result;
}
