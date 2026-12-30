import { Link } from 'react-router-dom';
import { PeriodPicker } from '../../../components/PeriodPicker';
import { QueryState } from '../../../components/QueryState';
import { EmptyState, Icon } from '../../../components/ui';
import { usePeriod } from '../../../lib/usePeriod';
import { CheckProgress } from '../../messages/components/CheckProgress';
import { SinglePostCard } from '../../messages/components/SinglePostCard';
import { useSinglePosts } from '../../messages/useSinglePosts';

const SHOWN = 3;

/** The newest possible disinformation that this channel posted and nobody repeated. */
export function OnlyThisChannel({ channelId }: { channelId: string }) {
  const [period] = usePeriod();
  const posts = useSinglePosts({ period, channelId, flaggedOnly: true, page: 1, perPage: SHOWN });
  const link = `/single-posts?from=${encodeURIComponent(channelId)}`;
  return (
    <section aria-label="Posted only by this channel" className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-bold text-ink-primary">Posted only by this channel</h2>
        <Link
          to={`${link}&show=all`}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
        >
          See all these posts <Icon name="arrow-right" className="text-[10px]" />
        </Link>
      </div>
      <PeriodPicker />
      <QueryState query={posts} what="posts of this channel">
        {(data) => (
          <>
            <CheckProgress data={data} />
            {data.posts.map((post) => (
              <SinglePostCard key={post.id} post={post} />
            ))}
            {data.total > SHOWN ? (
              <Link to={link} className="text-xs font-semibold text-brand-700 hover:underline">
                See all {data.total} marked as possible disinformation
              </Link>
            ) : null}
            {data.total === 0 ? (
              <EmptyState
                icon="circle-check"
                title="No possible disinformation found"
                description="None of the checked posts in the chosen period were marked."
              />
            ) : null}
          </>
        )}
      </QueryState>
    </section>
  );
}
