import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { Badge, Button, Card, EmptyState, Icon, Skeleton } from '../../../components/ui';
import type { IChannelService } from '../../../services/channel.service';
import { formatDelay } from '../../dashboard/matchLabel';
import { useChannelDetail } from '../hooks/useChannelDetail';
import { summariseChannel } from '../profile';

export interface ChannelDetailPageProps {
  service?: IChannelService;
}

const VISIBLE_MESSAGES = 5;

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-badge bg-surface-muted p-4">
      <p className="text-2xl font-extrabold text-ink-primary">{value}</p>
      <p className="mt-0.5 text-xs text-ink-muted">{label}</p>
    </div>
  );
}

export function ChannelDetailPage({ service }: ChannelDetailPageProps) {
  const { channelId = 'ch-moldova-pulse' } = useParams<{ channelId: string }>();
  const { channel, isLoading, error, reload } = useChannelDetail(channelId, service);
  const [showAll, setShowAll] = useState(false);

  return (
    <AppShell>
      <div className="mx-auto flex max-w-4xl flex-col gap-6">
        {isLoading ? (
          <div aria-label="Loading channel profile" className="space-y-4">
            <Skeleton variant="block" className="h-28 w-full" />
            <Skeleton variant="block" className="h-40 w-full" />
            <Skeleton variant="block" className="h-40 w-full" />
          </div>
        ) : error || !channel ? (
          <EmptyState
            icon="triangle-exclamation"
            title="Unable to load this channel"
            description={error ?? 'Channel not found.'}
            action={
              <Button variant="primary" size="sm" leftIcon="rotate-right" onClick={reload}>
                Try again
              </Button>
            }
          />
        ) : (
          (() => {
            const summary = summariseChannel(channel);
            const messages = showAll
              ? channel.joinedClusters
              : channel.joinedClusters.slice(0, VISIBLE_MESSAGES);
            const hiddenCount = channel.joinedClusters.length - messages.length;

            return (
              <>
                <Link
                  to="/channels"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted hover:text-brand-700"
                >
                  <Icon name="chevron-left" className="text-[10px]" />
                  <span>All channels</span>
                </Link>

                <Card
                  tone="banner"
                  padding="lg"
                  className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start"
                >
                  <div>
                    <h1 className="text-2xl font-extrabold tracking-tight text-ink-primary">
                      {channel.handle}
                    </h1>
                    <p className="mt-1 text-sm text-ink-secondary">{channel.title}</p>
                    <p className="mt-1 text-xs text-ink-muted">
                      {channel.language} ·{' '}
                      {channel.subscribersCount > 0
                        ? `${channel.subscribersCount.toLocaleString()} subscribers · `
                        : ''}
                      {channel.status === 'active' ? 'Followed' : 'Paused'} since {channel.addedAt}
                    </p>
                  </div>
                  <div className="sm:text-right">
                    <Badge
                      variant={summary.levelTone === 'neutral' ? 'neutral' : summary.levelTone}
                    >
                      {summary.levelLabel}
                    </Badge>
                    <p className="mt-1.5 max-w-[16rem] text-[11px] text-ink-muted sm:ml-auto">
                      Based on how many of its posts other channels also posted, and how soon after
                      them.
                    </p>
                  </div>
                </Card>

                <Card className="space-y-4" data-testid="channel-summary">
                  <h2 className="text-sm font-bold text-ink-primary">In short</h2>
                  {summary.repeatedCount === 0 ? (
                    <p className="text-sm text-ink-secondary">
                      No message from this channel has been found in other channels yet. Fetch the
                      newest posts from Overview to check again.
                    </p>
                  ) : (
                    <>
                      <p className="text-sm leading-relaxed text-ink-secondary">
                        {channel.handle} shared {summary.repeatedCount} message
                        {summary.repeatedCount === 1 ? '' : 's'} that other channels also posted.
                        {summary.followedCount > 0 && summary.medianDelaySeconds !== null
                          ? ` When it was not the first, it posted about ${formatDelay(summary.medianDelaySeconds).replace(' later', '')} after the first channel.`
                          : ' It was the first to post each time.'}
                      </p>
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <Stat
                          value={String(summary.repeatedCount)}
                          label="Messages also posted elsewhere"
                        />
                        <Stat value={String(summary.firstCount)} label="Times it posted first" />
                        <Stat
                          value={String(summary.followedCount)}
                          label="Times it posted after others"
                        />
                      </div>
                    </>
                  )}
                </Card>

                {channel.coMovingChannels.length > 0 ? (
                  <Card className="space-y-3">
                    <div>
                      <h2 className="text-sm font-bold text-ink-primary">
                        Posts the same things as
                      </h2>
                      <p className="text-xs text-ink-muted">
                        Channels that repeatedly posted the same messages as {channel.handle}.
                      </p>
                    </div>
                    <ul className="divide-y divide-brand-100 rounded-badge border border-brand-100">
                      {channel.coMovingChannels.map((peer) => (
                        <li
                          key={peer.channelId}
                          className="flex flex-wrap items-center justify-between gap-2 px-4 py-3"
                        >
                          <Link
                            to={`/channels/${peer.channelId}`}
                            className="text-sm font-semibold text-ink-primary hover:text-brand-700 hover:underline"
                          >
                            {peer.handle}
                          </Link>
                          <span className="text-xs text-ink-muted">
                            {peer.sharedClustersCount} shared message
                            {peer.sharedClustersCount === 1 ? '' : 's'} · usually{' '}
                            {formatDelay(peer.medianTimeDiffSeconds).replace(' later', '')} apart
                          </span>
                        </li>
                      ))}
                    </ul>
                  </Card>
                ) : null}

                {channel.joinedClusters.length > 0 ? (
                  <Card className="space-y-3">
                    <div>
                      <h2 className="text-sm font-bold text-ink-primary">
                        Messages also posted by other channels
                      </h2>
                      <p className="text-xs text-ink-muted">Newest first.</p>
                    </div>
                    <ul className="space-y-2">
                      {messages.map((cl) => (
                        <li
                          key={cl.clusterId}
                          className="flex flex-wrap items-center justify-between gap-3 rounded-badge bg-surface-muted p-3.5"
                        >
                          <div className="min-w-0">
                            <p className="text-sm font-semibold text-ink-primary">
                              {cl.headlineSummary}
                            </p>
                            <p className="mt-0.5 text-xs text-ink-muted">
                              {cl.postedAt} ·{' '}
                              {cl.delaySeconds > 0
                                ? `posted ${formatDelay(cl.delaySeconds)}`
                                : 'posted first'}
                              {cl.narrativeCategory &&
                              !cl.narrativeCategory.toLowerCase().startsWith('other')
                                ? ` · ${cl.narrativeCategory}`
                                : ''}
                            </p>
                          </div>
                          <Link
                            to={`/clusters/${cl.clusterId}`}
                            className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
                          >
                            <span>See who else posted it</span>
                            <Icon name="arrow-right" className="text-[10px]" />
                          </Link>
                        </li>
                      ))}
                    </ul>
                    {hiddenCount > 0 ? (
                      <Button variant="ghost" size="sm" onClick={() => setShowAll(true)}>
                        Show {hiddenCount} more
                      </Button>
                    ) : null}
                  </Card>
                ) : null}
              </>
            );
          })()
        )}
      </div>
    </AppShell>
  );
}
