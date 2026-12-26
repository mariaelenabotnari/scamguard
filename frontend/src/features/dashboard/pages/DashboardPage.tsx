import { useCallback, useEffect, useMemo, useState } from 'react';
import { AppShell } from '../../../components/layout';
import { Button, Card, EmptyState, Icon, Skeleton } from '../../../components/ui';
import type { WatchlistChannelDto } from '../../../dtos/channel.dto';
import { authService } from '../../../services/auth.service';
import { channelService, type IChannelService } from '../../../services/channel.service';
import { clusterService, type IClusterService } from '../../../services/cluster.service';
import { ChannelPicker } from '../components/ChannelPicker';
import { FlaggedList } from '../components/FlaggedList';
import { PeriodPicker } from '../components/PeriodPicker';
import { useFlaggedMessages } from '../hooks/useFlaggedMessages';
import { PERIOD_OPTIONS } from '../periods';

export interface DashboardPageProps {
  channelsService?: IChannelService;
  clustersService?: IClusterService;
}

function StepTitle({ number, title }: { number: number; title: string }) {
  return (
    <h2 className="mb-3 flex items-center gap-2.5 text-sm font-bold text-ink-primary">
      <span
        aria-hidden="true"
        className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-brand-700 text-[11px] text-white"
      >
        {number}
      </span>
      {title}
    </h2>
  );
}

export function DashboardPage({
  channelsService = channelService,
  clustersService = clusterService,
}: DashboardPageProps) {
  const [channels, setChannels] = useState<readonly WatchlistChannelDto[] | null>(null);
  const [channelsError, setChannelsError] = useState<string | null>(null);
  const [days, setDays] = useState<number>(7);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [refreshMessage, setRefreshMessage] = useState<string | null>(null);

  const loadChannels = useCallback(() => {
    setChannelsError(null);
    channelsService
      .getWatchlist()
      .then(setChannels)
      .catch((err: unknown) =>
        setChannelsError(err instanceof Error ? err.message : 'Could not load your channels.'),
      );
  }, [channelsService]);

  useEffect(() => {
    loadChannels();
  }, [loadChannels]);

  const activeChannels = useMemo(
    () => (channels ?? []).filter((c) => c.status === 'active'),
    [channels],
  );
  const activeIds = useMemo(() => activeChannels.map((c) => c.id), [activeChannels]);
  const followedIds = useMemo(() => new Set(activeIds), [activeIds]);

  const { flagged, isLoading, error, reload } = useFlaggedMessages(
    activeIds,
    days,
    clustersService,
  );

  const periodLabel = PERIOD_OPTIONS.find((p) => p.days === days)?.label ?? `${days} days`;

  const handleAdd = async (handleOrUrl: string) => {
    await channelsService.addWatchlistChannel({ handleOrUrl, title: '', language: 'RO' });
    loadChannels();
  };

  const handleRemove = async (channel: WatchlistChannelDto) => {
    await channelsService.removeWatchlistChannel(channel.id);
    loadChannels();
  };

  const handleRefresh = async () => {
    if (!authService.hasSession()) {
      setRefreshMessage('Sign in to fetch the newest posts from Telegram.');
      return;
    }
    setIsRefreshing(true);
    setRefreshMessage(null);
    try {
      await clustersService.refreshFromTelegram();
      setRefreshMessage('Up to date.');
      reload();
    } catch (err: unknown) {
      setRefreshMessage(err instanceof Error ? err.message : 'Could not fetch new posts.');
    } finally {
      setIsRefreshing(false);
    }
  };

  const hasChannels = activeChannels.length > 0;

  return (
    <AppShell>
      <div className="mx-auto flex max-w-4xl flex-col gap-6">
        <header>
          <h1 className="text-2xl font-extrabold text-ink-primary">Overview</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Follow Telegram channels, choose a period, and see which messages were posted by several
            channels.
          </p>
        </header>

        <Card className="grid gap-6 md:grid-cols-[1fr_16rem]">
          <section aria-label="Channels to follow">
            <StepTitle number={1} title="Channels to follow" />
            {channels === null && !channelsError ? (
              <Skeleton variant="block" className="h-24 w-full" />
            ) : (
              <ChannelPicker channels={channels ?? []} onAdd={handleAdd} onRemove={handleRemove} />
            )}
            {channelsError ? (
              <p role="alert" className="mt-2 text-xs font-medium text-status-dangerText">
                {channelsError}
              </p>
            ) : null}
          </section>

          <section aria-label="Time period">
            <StepTitle number={2} title="Look back" />
            <PeriodPicker days={days} onChange={setDays} />
          </section>
        </Card>

        <section aria-label="Flagged messages" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2.5 text-sm font-bold text-ink-primary">
              <span
                aria-hidden="true"
                className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-brand-700 text-[11px] text-white"
              >
                3
              </span>
              Flagged messages
              {hasChannels && !isLoading && !error ? (
                <span className="font-medium text-ink-muted">
                  · {flagged.length} in the last {periodLabel}
                </span>
              ) : null}
            </h2>
            <div className="flex items-center gap-3">
              {refreshMessage ? (
                <span role="status" className="text-xs font-medium text-ink-muted">
                  {refreshMessage}
                </span>
              ) : null}
              <Button
                variant="outline"
                size="sm"
                leftIcon="rotate-right"
                isLoading={isRefreshing}
                disabled={!hasChannels}
                onClick={() => void handleRefresh()}
              >
                Fetch newest posts
              </Button>
            </div>
          </div>

          {!hasChannels && channels !== null ? (
            <EmptyState
              icon="tower-broadcast"
              title="No channels yet"
              description="Add at least one public Telegram channel above to start looking for repeated messages."
            />
          ) : isLoading ? (
            <div aria-label="Loading flagged messages" className="space-y-4">
              <Skeleton variant="block" className="h-48 w-full" />
              <Skeleton variant="block" className="h-48 w-full" />
            </div>
          ) : error ? (
            <EmptyState
              icon="triangle-exclamation"
              title="Could not load flagged messages"
              description={error}
              action={
                <Button variant="primary" size="sm" leftIcon="rotate-right" onClick={reload}>
                  Try again
                </Button>
              }
            />
          ) : hasChannels && flagged.length === 0 ? (
            <EmptyState
              icon="circle-check"
              title="Nothing flagged"
              description={`No message was posted by several channels in the last ${periodLabel}. Try a longer period or fetch the newest posts.`}
            />
          ) : (
            <FlaggedList flagged={flagged} followedIds={followedIds} service={clustersService} />
          )}
        </section>

        <p className="flex items-start gap-2 text-xs text-ink-muted">
          <Icon name="circle-info" className="mt-0.5" />
          <span>
            A flag means several channels posted almost the same text. It is not a verdict on
            whether the text is true.
          </span>
        </p>
      </div>
    </AppShell>
  );
}
