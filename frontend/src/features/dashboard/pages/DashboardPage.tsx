import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Button, Card, EmptyState } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';
import { groupService } from '../../../services/group.service';
import { GroupList } from '../../messages/components/GroupList';
import { plural } from '../../messages/wording';
import { ChannelPicker } from '../components/ChannelPicker';
import { PeriodPicker } from '../components/PeriodPicker';

const isFlagged = (group: PostGroupDto) => group.label.status === 'possible_narrative';

function CollectButton() {
  const client = useQueryClient();
  const collect = useMutation({
    mutationFn: channelService.collect,
    onSuccess: () => void client.invalidateQueries(),
  });
  const message = collect.isError
    ? errorText(collect.error)
    : collect.data
      ? (collect.data.errorMessage ??
        (collect.data.messagesSaved > 0
          ? `${plural(collect.data.messagesSaved, 'new post')} downloaded.`
          : 'No new posts.'))
      : null;
  return (
    <>
      {message ? (
        <span role="status" className="text-xs text-ink-muted">
          {message}
        </span>
      ) : null}
      <Button
        variant="outline"
        size="sm"
        leftIcon="rotate-right"
        isLoading={collect.isPending}
        onClick={() => collect.mutate()}
      >
        Get new posts
      </Button>
    </>
  );
}

export function DashboardPage() {
  const [days, setDays] = useState(7);
  const [selected, setSelected] = useState<readonly string[]>([]);
  const channels = useQuery({ queryKey: ['channels'], queryFn: channelService.list });
  const hasChannels = (channels.data?.length ?? 0) > 0;
  const groups = useQuery({
    queryKey: ['groups', { days, selected }],
    queryFn: () => groupService.list({ days, channelIds: selected }),
    enabled: hasChannels,
    placeholderData: keepPreviousData,
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Overview"
          description="Which messages do several of your channels push at once?"
          actions={hasChannels ? <CollectButton /> : undefined}
        />
        <QueryState query={channels} what="your channels">
          {(list) =>
            list.length === 0 ? (
              <EmptyState
                icon="tower-broadcast"
                title="No channels yet"
                description="Add the public Telegram channels you want to compare."
                action={
                  <Link
                    to="/channels"
                    className="inline-flex h-9 items-center rounded-badge bg-brand-700 px-4 text-xs font-semibold text-white hover:bg-brand-800"
                  >
                    Add channels
                  </Link>
                }
              />
            ) : (
              <>
                <Card padding="none" className="space-y-4 p-5">
                  <PeriodPicker days={days} onChange={setDays} />
                  <ChannelPicker channels={list} selected={selected} onChange={setSelected} />
                </Card>
                <QueryState query={groups} what="shared messages">
                  {(all) =>
                    all.length === 0 ? (
                      <EmptyState
                        icon="circle-check"
                        title="No shared messages"
                        description={
                          list.length === 1
                            ? 'Add another channel, so there is something to compare with.'
                            : 'No other channel posted the same messages in this period.'
                        }
                      />
                    ) : (
                      <section aria-label="Shared messages" className="space-y-4">
                        <p className="text-sm text-ink-secondary">
                          <strong className="text-ink-primary">
                            {plural(all.length, 'shared message')}
                          </strong>
                          , {all.filter(isFlagged).length} with a possible narrative.
                        </p>
                        <GroupList
                          key={`${days} ${selected.join()}`}
                          groups={[...all].sort(
                            (a, b) =>
                              Number(isFlagged(b)) - Number(isFlagged(a)) ||
                              b.channelsCount - a.channelsCount,
                          )}
                        />
                      </section>
                    )
                  }
                </QueryState>
                <p className="text-xs text-ink-muted">
                  “Possible narrative” means a message resembles known disinformation. It is a
                  reason to check it, not proof that it is false.
                </p>
              </>
            )
          }
        </QueryState>
      </div>
    </AppShell>
  );
}
