import { useQuery } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Icon } from '../../../components/ui';
import { groupService } from '../../../services/group.service';
import { RiskBadge } from '../../channels/components/RiskBadge';
import { GroupList } from '../../messages/components/GroupList';

export function SearchPage() {
  const query = (useSearchParams()[0].get('q') ?? '').trim();
  const results = useQuery({
    queryKey: ['search', query],
    queryFn: () => groupService.search(query),
    enabled: query !== '',
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader title={query ? `Results for “${query}”` : 'Search'} />
        {query === '' ? (
          <EmptyState
            icon="magnifying-glass"
            title="Search your channels"
            description="Type a word or a channel name in the search box above."
          />
        ) : (
          <QueryState query={results} what="results">
            {({ channels, messages, groups }) =>
              channels.length + messages.length + groups.length === 0 ? (
                <EmptyState
                  icon="magnifying-glass"
                  title="Nothing found"
                  description="Only the channels on your list are searched."
                />
              ) : (
                <>
                  {channels.length > 0 ? (
                    <section aria-label="Channels found" className="space-y-3">
                      <h2 className="text-sm font-bold text-ink-primary">Channels</h2>
                      <Card padding="none">
                        <ul className="divide-y divide-brand-100">
                          {channels.map((channel) => (
                            <li
                              key={channel.id}
                              className="flex items-center justify-between gap-3 px-5 py-3"
                            >
                              <Link
                                to={`/channels/${channel.id}`}
                                className="text-sm font-semibold text-ink-primary hover:underline"
                              >
                                {channel.title}{' '}
                                <span className="text-xs text-ink-muted">{channel.handle}</span>
                              </Link>
                              <RiskBadge risk={channel.risk} />
                            </li>
                          ))}
                        </ul>
                      </Card>
                    </section>
                  ) : null}
                  {groups.length > 0 ? (
                    <section aria-label="Repeated messages found" className="space-y-3">
                      <h2 className="text-sm font-bold text-ink-primary">Repeated messages</h2>
                      <GroupList key={query} groups={groups} />
                    </section>
                  ) : null}
                  {messages.length > 0 ? (
                    <section aria-label="Posts found" className="space-y-3">
                      <h2 className="text-sm font-bold text-ink-primary">
                        {messages.length === 50 ? 'Newest 50 posts' : 'Posts'}
                      </h2>
                      <Card padding="none">
                        <ul className="divide-y divide-brand-100">
                          {messages.map((message) => (
                            <li key={message.id} className="space-y-1 px-5 py-3.5 text-xs">
                              <div className="flex flex-wrap items-center gap-3 text-ink-muted">
                                <Link
                                  to={`/channels/${message.channelId}`}
                                  className="font-bold text-ink-primary hover:underline"
                                >
                                  {message.handle}
                                </Link>
                                <span>{message.postedAt.slice(0, 16)}</span>
                                {message.groupId ? (
                                  <Link
                                    to={`/messages/${message.groupId}`}
                                    className="font-semibold text-brand-700 hover:underline"
                                  >
                                    Other channels posted it too
                                  </Link>
                                ) : null}
                                {message.url ? (
                                  <a
                                    href={message.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    aria-label="Open in Telegram"
                                    className="ml-auto text-brand-600 hover:text-brand-800"
                                  >
                                    <Icon name="telegram" />
                                  </a>
                                ) : null}
                              </div>
                              <p className="break-words text-sm text-ink-primary">
                                {message.snippet}
                              </p>
                            </li>
                          ))}
                        </ul>
                      </Card>
                    </section>
                  ) : null}
                </>
              )
            }
          </QueryState>
        )}
      </div>
    </AppShell>
  );
}
