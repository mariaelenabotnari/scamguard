import { Card } from '../../../components/ui';
import type { ChannelRiskDto } from '../../../dtos/channel.dto';
import { plural } from '../../messages/wording';

interface Part {
  label: string;
  explanation: string;
  points: number;
  max: number;
}

/** What each part of the score counts, in the order and with the limits of `risk_score.py`. */
function scoreParts(risk: ChannelRiskDto): Part[] {
  const { points } = risk;
  const nothingFound =
    risk.flaggedGroupsCount === 0
      ? 'No points: none of its messages look like known disinformation.'
      : null;
  return [
    {
      label: 'It posts possible disinformation',
      explanation: `${risk.flaggedGroupsCount} of the ${plural(risk.sharedGroupsCount, 'message')} it has in common with other channels look like known disinformation. All 50 points from 5 messages, if that is at least a quarter of them.`,
      points: points.narratives,
      max: 50,
    },
    {
      label: 'It repeats that disinformation with the same channel',
      explanation:
        nothingFound ??
        'Points when one other channel posted at least 2 of those messages too. All 20 points from 5 messages.',
      points: points.partners,
      max: 20,
    },
    {
      label: 'It posts that disinformation at almost the same time as others',
      explanation:
        nothingFound ??
        'All 15 points when the posts are usually less than 5 minutes apart, none when it is over 2 hours.',
      points: points.speed,
      max: 15,
    },
    {
      label: 'Its posts also appear in other channels',
      explanation: `Counts all of its ${plural(risk.postsCount, 'post')}, also ordinary news. All 15 points when 30% of them appear elsewhere.`,
      points: points.sharedPosts,
      max: 15,
    },
  ];
}

export function RiskCard({ risk }: { risk: ChannelRiskDto }) {
  const isScored = risk.band !== 'unknown';
  return (
    <Card className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-sm font-bold text-ink-primary">
          {isScored ? `Why the risk score is ${risk.score} out of 100` : 'No risk score yet'}
        </h2>
        <p className="text-xs text-ink-muted">From its posts of the last 30 days.</p>
      </div>
      <p className="text-sm text-ink-secondary">{risk.summary}</p>
      {isScored ? (
        <dl className="space-y-4">
          {scoreParts(risk).map(({ label, explanation, points, max }) => (
            <div key={label} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-xs">
              <dt className="text-sm font-semibold text-ink-primary">{label}</dt>
              <dd className="font-semibold text-ink-primary">
                {points} of {max} points
              </dd>
              <dd className="col-span-2 text-ink-muted">{explanation}</dd>
              <dd aria-hidden="true" className="col-span-2 mt-0.5 h-1.5 rounded-full bg-brand-100">
                <div
                  className="h-full rounded-full bg-brand-600"
                  style={{ width: `${(points / max) * 100}%` }}
                />
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </Card>
  );
}
