import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { PeriodPicker } from '../../../components/PeriodPicker';
import { QueryState } from '../../../components/QueryState';
import { EmptyState } from '../../../components/ui';
import { groupService } from '../../../services/group.service';
import { SuggestedChannels } from '../components/SuggestedChannels';

const REFRESH_WHILE_DOWNLOADING_MS = 15_000;

/** Popular channels that post the same messages as the account's channels. */
export function SuggestionsPage() {
  const [days, setDays] = useState(7);
  const suggestions = useQuery({
    queryKey: ['suggestions', { days }],
    queryFn: () => groupService.suggestions(days),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.downloading ? REFRESH_WHILE_DOWNLOADING_MS : false,
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Suggested channels"
          description="Not on your list, but they posted the same messages as your channels."
        />
        <PeriodPicker days={days} onChange={setDays} />
        <QueryState query={suggestions} what="suggested channels">
          {(data) => (
            <>
              {data.downloading ? (
                <p role="status" className="text-xs font-semibold text-brand-700">
                  Downloading popular channels: {data.checkedChannels} of {data.listedChannels}…
                </p>
              ) : null}
              {data.channels.length === 0 ? (
                <EmptyState
                  icon="share-nodes"
                  title="No suggestions for this period"
                  description="A channel shows up here once it has posted at least two of the same messages as your channels. Try a longer period or add more channels."
                />
              ) : (
                <SuggestedChannels channels={data.channels} />
              )}
              <p className="text-xs text-ink-muted">
                Sharing news is normal and says nothing bad about a channel.
              </p>
            </>
          )}
        </QueryState>
      </div>
    </AppShell>
  );
}
