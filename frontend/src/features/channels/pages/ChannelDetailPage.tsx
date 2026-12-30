import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Icon } from '../../../components/ui';
import { channelService } from '../../../services/channel.service';
import { GroupList } from '../../messages/components/GroupList';
import { formatDuration, plural } from '../../messages/wording';
import { OnlyThisChannel } from '../components/OnlyThisChannel';
import { RiskBadge } from '../components/RiskBadge';
import { RiskCard } from '../components/RiskCard';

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
              <RiskCard risk={data.risk} />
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
              <OnlyThisChannel key={channelId} channelId={channelId} />
            </>
          )}
        </QueryState>
      </div>
    </AppShell>
  );
}
