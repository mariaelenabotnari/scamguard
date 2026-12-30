import { useQuery } from '@tanstack/react-query';
import { useDeferredValue, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { PeriodPicker } from '../../../components/PeriodPicker';
import { QueryState } from '../../../components/QueryState';
import { Card, EmptyState, Input, Pagination, Select } from '../../../components/ui';
import { usePeriod } from '../../../lib/usePeriod';
import { channelService } from '../../../services/channel.service';
import { groupService } from '../../../services/group.service';
import { CheckProgress } from '../components/CheckProgress';
import { SinglePostCard } from '../components/SinglePostCard';
import { useSinglePosts } from '../useSinglePosts';

const PER_PAGE = 10;

/** Posts that only one channel published, from all collected channels. */
export function SinglePostsPage() {
  const [period] = usePeriod();
  const [params, setParams] = useSearchParams();
  const top = useRef<HTMLDivElement>(null);

  const show = params.get('show') ?? 'flagged';
  const from = params.get('from') ?? 'all'; // "all", "mine" or the id of one channel
  const search = params.get('q') ?? '';
  const query = useDeferredValue(search);
  const page = Math.max(1, Math.floor(Number(params.get('page'))) || 1);

  /** Changes filters and goes back to the first page. An empty value removes the filter. */
  const update = (changes: Record<string, string>, options?: { replace: boolean }) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.delete('page');
      Object.entries(changes).forEach(([key, value]) =>
        value ? next.set(key, value) : next.delete(key),
      );
      return next;
    }, options);

  const topics = useQuery({ queryKey: ['narratives'], queryFn: groupService.narratives });
  const channels = useQuery({ queryKey: ['channels'], queryFn: channelService.list });
  const posts = useSinglePosts({
    period,
    channelId: from === 'all' || from === 'mine' ? undefined : from,
    followedOnly: from === 'mine',
    flaggedOnly: show !== 'all',
    narrative: show === 'all' || show === 'flagged' ? undefined : show,
    query,
    page,
    perPage: PER_PAGE,
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Posted by one channel"
          description="Posts that no other collected channel repeated. Each one is checked on its own."
        />
        <PeriodPicker onChange={() => update({}, { replace: true })} />
        <Card padding="sm" className="grid grid-cols-1 gap-3 lg:grid-cols-3">
          <Input
            aria-label="Search posts"
            placeholder="Search text or channel"
            leftIcon="magnifying-glass"
            value={search}
            onChange={(e) => update({ q: e.target.value }, { replace: true })}
          />
          <Select
            aria-label="Which channels"
            value={from}
            onChange={(e) => update({ from: e.target.value === 'all' ? '' : e.target.value })}
            options={[
              { value: 'all', label: 'All collected channels' },
              { value: 'mine', label: 'All channels on my list' },
              {
                label: 'Only this channel',
                options: (channels.data ?? []).map((c) => ({ value: c.id, label: c.handle })),
              },
            ]}
          />
          <Select
            aria-label="Which posts"
            value={show}
            onChange={(e) => update({ show: e.target.value === 'flagged' ? '' : e.target.value })}
            options={[
              { value: 'flagged', label: 'Possible disinformation, any topic' },
              {
                label: 'Possible disinformation about',
                options: Object.entries(topics.data ?? {}).map(([value, label]) => ({
                  value,
                  label,
                })),
              },
              { value: 'all', label: 'All posts' },
            ]}
          />
        </Card>
        <p className="text-xs text-ink-muted">
          Read each post before you trust the label: on single posts it is wrong more often than on
          repeated messages.
        </p>
        <QueryState query={posts} what="posts">
          {(data) => {
            const pages = Math.max(1, Math.ceil(data.total / PER_PAGE));
            return (
              <div ref={top} className="scroll-mt-8 space-y-4">
                <CheckProgress data={data} />
                {data.posts.map((post) => (
                  <SinglePostCard key={post.id} post={post} />
                ))}
                {data.posts.length === 0 ? (
                  <EmptyState
                    icon="circle-check"
                    title={page > 1 && data.total > 0 ? 'This page is empty' : 'No posts found'}
                    description="Nothing matches. Try a longer period or other filters."
                  />
                ) : null}
                <Pagination
                  page={Math.min(page, pages)}
                  pages={pages}
                  onChange={(next) => {
                    update({ page: next > 1 ? String(next) : '' });
                    top.current?.scrollIntoView?.({ block: 'start' });
                  }}
                />
                {data.total > 0 ? (
                  <p className="text-center text-xs text-ink-muted">
                    {data.total.toLocaleString('en-US')} {data.total === 1 ? 'post' : 'posts'}
                  </p>
                ) : null}
              </div>
            );
          }}
        </QueryState>
      </div>
    </AppShell>
  );
}
