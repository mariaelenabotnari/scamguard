import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Icon } from '../../../components/ui';
import type { ChannelRiskDto } from '../../../dtos/channel.dto';
import { channelService } from '../../../services/channel.service';
import { GroupList } from '../../messages/components/GroupList';
import { formatDuration, plural } from '../../messages/wording';
import { RiskBadge } from '../components/RiskBadge';
import { ScoreTrend } from '../components/ScoreTrend';

const PARTS: readonly { key: keyof ChannelRiskDto['points']; label: string; max: number }[] = [
  { key: 'narratives', label: 'Shares possible disinformation', max: 50 },
  { key: 'partners', label: 'Same partner again and again', max: 20 },
  { key: 'speed', label: 'Posted close together', max: 15 },
  { key: 'sharedPosts', label: 'Part of its posts that is shared', max: 15 },
];

function RiskCard({ risk, history }: { risk: ChannelRiskDto; history: readonly number[] }) {
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-bold text-ink-primary">Risk score, last 30 days</h2>
        <ScoreTrend scores={history} label="Daily risk score" />
      </div>
      <p className="text-sm text-ink-secondary">{risk.summary}</p>
      {risk.band !== 'unknown' ? (
        <dl className="space-y-2.5">
          {PARTS.map(({ key, label, max }) => (
            <div
              key={key}
              className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 text-xs"
            >
              <dt className="text-ink-secondary">{label}</dt>
              <dd className="font-semibold text-ink-primary">
                {risk.points[key]} of {max}
              </dd>
              <div aria-hidden="true" className="col-span-2 h-1.5 rounded-full bg-brand-100">
                <div
                  className="h-full rounded-full bg-brand-600"
                  style={{ width: `${(risk.points[key] / max) * 100}%` }}
                />
              </div>
            </div>
          ))}
        </dl>
      ) : null}
    </Card>
  );
}

export function ChannelDetailPage() {
  const { channelId = '' } = useParams<{ channelId: string }>();
  const channel = useQuery({
    queryKey: ['channels', channelId],
    queryFn: () => channelService.detail(channelId),
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted hover:text-brand-700"
        >
          <Icon name="chevron-left" className="text-[10px]" />
          Channels
        </Link>
        <QueryState query={channel} what="this channel">
          {(data) => (
            <>
              <PageHeader
                title={data.title}
                description={[
                  data.handle,
                  data.subscribersCount > 0
                    ? `${data.subscribersCount.toLocaleString('en-US')} subscribers`
                    : null,
                  `${data.status === 'active' ? 'followed' : 'paused, followed'} since ${data.addedAt}`,
                ]
                  .filter(Boolean)
                  .join(' · ')}
                actions={<RiskBadge risk={data.risk} />}
              />
              <RiskCard risk={data.risk} history={data.scoreHistory} />
              {data.partners.length > 0 ? (
                <Card className="space-y-3">
                  <h2 className="text-sm font-bold text-ink-primary">Posts the same messages as</h2>
                  <ul className="divide-y divide-brand-100">
                    {data.partners.slice(0, 10).map((partner) => (
                      <li
                        key={partner.channelId}
                        className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                      >
                        {partner.followed ? (
                          <Link
                            to={`/channels/${partner.channelId}`}
                            className="text-sm font-semibold text-ink-primary hover:text-brand-700 hover:underline"
                          >
                            {partner.handle}
                          </Link>
                        ) : (
                          <span className="text-sm font-semibold text-ink-secondary">
                            {partner.handle}
                          </span>
                        )}
                        <span className="text-ink-muted">
                          {plural(partner.sharedGroupsCount, 'message')}
                          {partner.flaggedGroupsCount > 0
                            ? `, ${partner.flaggedGroupsCount} marked as possible disinformation`
                            : ''}
                          {' · usually '}
                          {formatDuration(partner.medianGapSeconds)} apart
                        </span>
                      </li>
                    ))}
                  </ul>
                </Card>
              ) : null}
              <section aria-label="Repeated messages of this channel" className="space-y-4">
                <h2 className="text-sm font-bold text-ink-primary">
                  Messages other channels also posted
                </h2>
                {data.groups.length > 0 ? (
                  <GroupList groups={data.groups} />
                ) : (
                  <EmptyState
                    icon="circle-check"
                    title="None so far"
                    description="No other collected channel posted the same messages."
                  />
                )}
              </section>
            </>
          )}
        </QueryState>
      </div>
    </AppShell>
  );
}
