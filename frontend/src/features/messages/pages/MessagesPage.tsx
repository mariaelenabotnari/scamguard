import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useDeferredValue, useState } from 'react';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Input, Select } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { groupService } from '../../../services/group.service';
import { ExportModal } from '../../export/components/ExportModal';
import { GroupList } from '../components/GroupList';

type SortKey = 'newest' | 'channels' | 'fastest';

const SORTS: Record<SortKey, (a: PostGroupDto, b: PostGroupDto) => number> = {
  newest: (a, b) => b.firstPostedAt.localeCompare(a.firstPostedAt),
  channels: (a, b) => b.channelsCount - a.channelsCount || SORTS.newest(a, b),
  fastest: (a, b) => a.spanSeconds - b.spanSeconds,
};

export function MessagesPage() {
  const [show, setShow] = useState('all');
  const [search, setSearch] = useState('');
  const [minChannels, setMinChannels] = useState('2');
  const [sort, setSort] = useState<SortKey>('newest');
  const query = useDeferredValue(search);

  const narratives = useQuery({ queryKey: ['narratives'], queryFn: groupService.narratives });
  const groups = useQuery({
    queryKey: ['groups', { show, query }],
    queryFn: () =>
      groupService.list({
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
          title="Shared messages"
          description="Messages that several channels posted, with who posted first."
          actions={<ExportModal defaultScope="groups" />}
        />
        <Card padding="sm" className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            aria-label="Search shared messages"
            placeholder="Search text or channel"
            leftIcon="magnifying-glass"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Select
            aria-label="Which messages"
            value={show}
            onChange={(e) => setShow(e.target.value)}
            options={[
              { value: 'all', label: 'All messages' },
              { value: 'flagged', label: 'Possible narratives' },
              ...Object.entries(narratives.data ?? {}).map(([value, label]) => ({ value, label })),
            ]}
          />
          <Select
            aria-label="Number of channels"
            value={minChannels}
            onChange={(e) => setMinChannels(e.target.value)}
            options={['2', '3', '4', '5'].map((n) => ({
              value: n,
              label: `${n} or more channels`,
            }))}
          />
          <Select
            aria-label="Sort by"
            value={sort}
            onChange={(e) => setSort(e.target.value as SortKey)}
            options={[
              { value: 'newest', label: 'Newest first' },
              { value: 'channels', label: 'Most channels' },
              { value: 'fastest', label: 'Fastest spread' },
            ]}
          />
        </Card>
        <QueryState query={groups} what="shared messages">
          {(all) => {
            const shown = all
              .filter((g) => g.channelsCount >= Number(minChannels))
              .sort(SORTS[sort]);
            return shown.length > 0 ? (
              <GroupList key={`${show} ${query} ${minChannels} ${sort}`} groups={shown} />
            ) : (
              <EmptyState
                icon="diagram-project"
                title="No shared messages"
                description="No message of your channels that matches these filters was posted by another channel."
              />
            );
          }}
        </QueryState>
      </div>
    </AppShell>
  );
}
