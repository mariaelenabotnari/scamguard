import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { PeriodPicker } from '../../../components/PeriodPicker';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Icon } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { channelService } from '../../../services/channel.service';
import { groupService } from '../../../services/group.service';
import { ExportModal } from '../../export/components/ExportModal';
import { isFlagged, plural } from '../../messages/wording';
import { AddChannelModal } from '../components/AddChannelModal';
import { ChannelRow } from '../components/ChannelRow';
import { CollectButton } from '../components/CollectButton';
import { SuggestedChannels } from '../components/SuggestedChannels';

function countByChannel(groups: readonly PostGroupDto[]) {
  const counts = new Map<string, { total: number; flagged: number }>();
  for (const group of groups) {
    for (const { channelId } of group.channels) {
      const count = counts.get(channelId) ?? { total: 0, flagged: 0 };
      count.total += 1;
      if (isFlagged(group)) count.flagged += 1;
      counts.set(channelId, count);
    }
  }
  return counts;
}

/** The start page: the account's channels and what they repeated in the chosen period. */
export function ChannelsPage() {
  const [days, setDays] = useState(7);
  const channels = useQuery({ queryKey: ['channels'], queryFn: channelService.list });
  const hasChannels = (channels.data?.length ?? 0) > 0;
  const groups = useQuery({
    queryKey: ['groups', { days }],
    queryFn: () => groupService.list({ days }),
    enabled: hasChannels,
    placeholderData: keepPreviousData,
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Channels"
          description="Your Telegram channels, riskiest first."
          actions={
            <>
              {hasChannels ? <CollectButton /> : null}
              {hasChannels ? <ExportModal defaultScope="channels" /> : null}
              <AddChannelModal />
            </>
          }
        />
        <QueryState query={channels} what="your channels">
          {(list) =>
            list.length === 0 ? (
              <EmptyState
                icon="tower-broadcast"
                title="No channels yet"
                description="Add at least two channels to see which messages they repeat."
              />
            ) : (
              <>
                <PeriodPicker days={days} onChange={setDays} />
                <QueryState query={groups} what="repeated messages">
                  {(all) => (
                    <Link
                      to={`/messages?days=${days}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-card bg-surface-banner px-5 py-4 text-sm text-ink-primary transition-colors hover:bg-surface-panel"
                    >
                      <span>
                        <strong>{plural(all.length, 'message')}</strong> posted by several channels,{' '}
                        <strong>{all.filter(isFlagged).length}</strong> marked as possible
                        disinformation
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700">
                        See them <Icon name="arrow-right" className="text-[10px]" />
                      </span>
                    </Link>
                  )}
                </QueryState>
                <Card padding="none">
                  <ul aria-label="Your channels" className="divide-y divide-brand-100">
                    {[...list]
                      .sort((a, b) => b.risk.score - a.risk.score)
                      .map((channel) => (
                        <ChannelRow
                          key={channel.id}
                          channel={channel}
                          days={days}
                          repeated={
                            groups.data &&
                            (countByChannel(groups.data).get(channel.id) ?? {
                              total: 0,
                              flagged: 0,
                            })
                          }
                        />
                      ))}
                  </ul>
                </Card>
                <SuggestedChannels days={days} />
                <p className="text-xs text-ink-muted">
                  The risk score always covers the last 30 days. Open a channel to see what it is
                  made of.
                </p>
              </>
            )
          }
        </QueryState>
      </div>
    </AppShell>
  );
}
