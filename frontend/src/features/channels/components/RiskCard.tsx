import { Card, Icon, type IconName } from '../../../components/ui';
import type { ChannelRiskDto } from '../../../dtos/channel.dto';
import type { Period } from '../../../lib/period';
import { useSinglePosts } from '../../messages/useSinglePosts';
import { formatDuration } from '../../messages/wording';
import type { PostMix } from '../postMix';
import { PostDots } from './PostDots';
import { RiskGauge } from './RiskGauge';

const SCORED_PERIOD: Period = { kind: 'days', days: 30 };

function Fact({ icon, label, value }: { icon: IconName; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 rounded-badge bg-surface-muted px-4 py-3">
      <span className="text-lg text-brand-600">
        <Icon name={icon} />
      </span>
      <div className="min-w-0">
        <dt className="text-xs text-ink-muted">{label}</dt>
        <dd className="truncate text-sm font-bold text-ink-primary">{value}</dd>
      </div>
    </div>
  );
}

/** How risky a channel is and what it posts, as pictures. */
export function RiskCard({ risk, channelId }: { risk: ChannelRiskDto; channelId: string }) {
  // Suspicious posts that nobody repeated are counted apart from the risk.
  const single = useSinglePosts({
    period: SCORED_PERIOD,
    channelId,
    flaggedOnly: true,
    page: 1,
    perPage: 1,
  });
  if (risk.band === 'unknown') {
    return (
      <Card className="space-y-1">
        <h2 className="text-sm font-bold text-ink-primary">No risk level yet</h2>
        <p className="text-sm text-ink-secondary">{risk.summary}</p>
      </Card>
    );
  }
  const shared = Math.min(risk.sharedPostsCount, risk.postsCount);
  const flaggedAlone = Math.min(single.data?.total ?? 0, risk.postsCount - shared);
  const mix: PostMix = {
    flagged: risk.flaggedPostsCount + flaggedAlone,
    shared: shared - risk.flaggedPostsCount,
    alone: risk.postsCount - shared - flaggedAlone,
  };
  return (
    <Card className="space-y-6">
      <h2 className="text-sm font-bold text-ink-primary">
        Last 30 days: {risk.postsCount.toLocaleString('en-US')}{' '}
        {risk.postsCount === 1 ? 'post' : 'posts'}
      </h2>
      <div className="grid items-center gap-8 md:grid-cols-[14rem_1fr]">
        <RiskGauge risk={risk} />
        <PostDots mix={mix} />
      </div>
      {risk.flaggedPostsCount > 0 && risk.typicalGapSeconds !== null ? (
        <dl aria-label="Possible disinformation it shares" className="grid gap-3 sm:grid-cols-2">
          {risk.topPartner ? (
            <Fact
              icon="users"
              label="Shares possible disinformation most with"
              value={`${risk.topPartner} (${risk.topPartnerCount} times)`}
            />
          ) : null}
          <Fact
            icon="clock"
            label="Usual time between their posts"
            value={formatDuration(risk.typicalGapSeconds)}
          />
        </dl>
      ) : null}
    </Card>
  );
}
