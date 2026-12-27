export interface ScoreTrendProps {
  scores: readonly number[];
  label: string;
}

/** A small line of the daily scores (0 to 100). Nothing until there are two days to compare. */
export function ScoreTrend({ scores, label }: ScoreTrendProps) {
  if (scores.length < 2) return <span className="text-xs text-ink-muted">No trend yet</span>;
  const points = scores
    .map((score, i) => `${(i / (scores.length - 1)) * 96 + 2},${28 - (score / 100) * 26}`)
    .join(' ');
  return (
    <svg
      viewBox="0 0 100 30"
      role="img"
      aria-label={`${label}: from ${scores[0]} to ${scores[scores.length - 1]}`}
      className="h-7 w-24 text-brand-600"
    >
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}
