import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDeferredValue } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { PERIOD_OPTIONS } from '../../../components/periods';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Icon, Input, Select, Tabs } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { groupService } from '../../../services/group.service';
import { ExportModal } from '../../export/components/ExportModal';
import { ChannelPairs } from '../components/ChannelPairs';
import { GroupList } from '../components/GroupList';
import { isFlagged } from '../wording';

type SortKey = 'flagged' | 'newest' | 'channels' | 'fastest';

const newest = (a: PostGroupDto, b: PostGroupDto) => b.firstPostedAt.localeCompare(a.firstPostedAt);
const SORTS: Record<SortKey, (a: PostGroupDto, b: PostGroupDto) => number> = {
  flagged: (a, b) => Number(isFlagged(b)) - Number(isFlagged(a)) || newest(a, b),
  newest,
  channels: (a, b) => b.channelsCount - a.channelsCount || newest(a, b),
  fastest: (a, b) => a.spanSeconds - b.spanSeconds,
};

const isSortKey = (value: string): value is SortKey => value in SORTS;

const DEFAULT_DAYS = '7';

export function MessagesPage() {
  // The filters are in the address, so other pages can link to a filtered list and Back restores it.
  const [params, setParams] = useSearchParams();

  const show = params.get('show') ?? 'all';
  const search = params.get('q') ?? '';
  const query = useDeferredValue(search);
  const wantedSort = params.get('sort') ?? '';
  const sort = isSortKey(wantedSort) ? wantedSort : 'flagged';
  const days = params.get('days') ?? DEFAULT_DAYS;
  const channels = params.get('channels') ?? '';
  const channelIds = channels ? channels.split(',') : [];
  const view = params.get('view') === 'channels' ? 'channels' : 'messages';
  /** Changes filters and goes back to the first page. An empty value removes the filter. */
  const update = (changes: Record<string, string>, options?: { replace: boolean }) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      Object.entries(changes).forEach(([key, value]) =>
        value ? next.set(key, value) : next.delete(key),
      );
      next.delete('page');
      return next;
    }, options);

  const topics = useQuery({ queryKey: ['narratives'], queryFn: groupService.narratives });
  const groups = useQuery({
    queryKey: ['groups', { days, channels, show, query }],
    queryFn: () =>
      groupService.list({
        days: Number(days) || undefined,
        channelIds,
        query,
        flaggedOnly: show !== 'all',
        narrative: show === 'all' || show === 'flagged' ? undefined : show,
      }),
    placeholderData: keepPreviousData,
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Repeated messages"
          description="The same message, posted by more than one channel."
          actions={<ExportModal defaultScope="groups" />}
        />
        <Card padding="sm" className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            aria-label="Search repeated messages"
            placeholder="Search text or channel"
            leftIcon="magnifying-glass"
            value={search}
            onChange={(e) => update({ q: e.target.value }, { replace: true })}
          />
          <Select
            aria-label="Period"
            value={days}
            onChange={(e) => update({ days: e.target.value })}
            options={[
              ...PERIOD_OPTIONS.map((p) => ({ value: String(p.days), label: `Last ${p.label}` })),
              { value: 'all', label: 'All time' },
            ]}
          />
          <Select
            aria-label="Which messages"
            value={show}
            onChange={(e) => update({ show: e.target.value === 'all' ? '' : e.target.value })}
            options={[
              { value: 'all', label: 'All messages' },
              { value: 'flagged', label: 'Possible disinformation, any topic' },
              {
                label: 'Possible disinformation about',
                options: Object.entries(topics.data ?? {}).map(([value, label]) => ({
                  value,
                  label,
                })),
              },
            ]}
          />
          <Select
            aria-label="Sort by"
            value={sort}
            onChange={(e) => update({ sort: e.target.value })}
            options={[
              { value: 'flagged', label: 'Possible disinformation first' },
              { value: 'newest', label: 'Newest first' },
              { value: 'channels', label: 'Most channels' },
              { value: 'fastest', label: 'Fastest spread' },
            ]}
          />
        </Card>
        <QueryState query={groups} what="repeated messages">
          {(all) => {
            // The server returns messages of any of these channels; a pair needs both.
            const matching = all.filter((g) =>
              channelIds.every((id) => g.channels.some((c) => c.channelId === id)),
            );
            const chosen = channelIds.map(
              (id) =>
                matching.flatMap((g) => g.channels).find((c) => c.channelId === id)?.handle ?? id,
            );
            return (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <Tabs
                    ariaLabel="Group by"
                    variant="soft"
                    value={view}
                    onChange={(value) => update({ view: value === 'channels' ? value : '' })}
                    items={[
                      { value: 'messages', label: 'By message', count: matching.length },
                      { value: 'channels', label: 'By channels' },
                    ]}
                  />
                  {chosen.length > 0 ? (
                    <button
                      type="button"
                      onClick={() => update({ channels: '' })}
                      aria-label={`Stop showing only ${chosen.join(' and ')}`}
                      className="inline-flex items-center gap-2 rounded-full bg-brand-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-800"
                    >
                      {chosen.join(' + ')} <Icon name="xmark" />
                    </button>
                  ) : null}
                </div>
                {view === 'channels' ? (
                  <ChannelPairs
                    groups={matching}
                    onOpen={(ids) => update({ channels: ids, view: '' })}
                  />
                ) : matching.length > 0 ? (
                  <GroupList groups={[...matching].sort(SORTS[sort])} />
                ) : (
                  <EmptyState
                    icon="layer-group"
                    title="No repeated messages"
                    description="Nothing matches. Try a longer period, or add more channels to compare."
                  />
                )}
              </>
            );
          }}
        </QueryState>
      </div>
    </AppShell>
  );
}
