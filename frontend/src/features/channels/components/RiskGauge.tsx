import type { ChannelRiskDto, RiskBand } from '../../../dtos/channel.dto';

const LEVELS: Record<Exclude<RiskBand, 'unknown'>, { name: string; meaning: string }> = {
  low: {
    name: 'Low',
    meaning: 'Rarely spreads the same possible disinformation as other channels.',
  },
  medium: {
    name: 'Medium',
    meaning: 'Sometimes spreads the same possible disinformation as other channels.',
  },
  high: {
    name: 'High',
    meaning: 'Often spreads the same possible disinformation as other channels.',
  },
};

/** Where low, medium and high start and end; the same limits as in `risk_score.py`. */
const ZONES = [
  { from: 0, to: 40, className: 'stroke-status-successText' },
  { from: 40, to: 70, className: 'stroke-amber-500' },
  { from: 70, to: 100, className: 'stroke-status-dangerText' },
];
const RADIUS = 80;

/** A point on the half circle: 0 is on the left, 100 on the right. */
function pointAt(value: number, radius: number): string {
  const angle = Math.PI * (1 - value / 100);
  return `${(100 + radius * Math.cos(angle)).toFixed(1)} ${(95 - radius * Math.sin(angle)).toFixed(1)}`;
}

/** A dial with a needle in the green, orange or red part. */
export function RiskGauge({ risk }: { risk: ChannelRiskDto }) {
  if (risk.band === 'unknown') return null;
  const { name, meaning } = LEVELS[risk.band];
  return (
    <div className="flex flex-col items-center text-center">
      <svg viewBox="0 0 200 105" role="img" aria-label={`Risk: ${name}`} className="w-48">
        {ZONES.map(({ from, to, className }) => (
          <path
            key={from}
            d={`M ${pointAt(from + (from ? 1 : 0), RADIUS)} A ${RADIUS} ${RADIUS} 0 0 1 ${pointAt(to - (to < 100 ? 1 : 0), RADIUS)}`}
            className={className}
            fill="none"
            strokeWidth="16"
          />
        ))}
        <path
          d={`M 100 95 L ${pointAt(risk.score, 62)}`}
          className="stroke-ink-primary"
          strokeWidth="4"
          strokeLinecap="round"
        />
        <circle cx="100" cy="95" r="7" className="fill-ink-primary" />
      </svg>
      <p aria-hidden="true" className="text-xl font-extrabold text-ink-primary">
        {name}
      </p>
      <p className="mt-1 max-w-56 text-xs text-ink-muted">{meaning}</p>
    </div>
  );
}
