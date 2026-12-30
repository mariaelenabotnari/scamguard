import { Link, useLocation } from 'react-router-dom';
import { Card, Icon } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { formatDuration, plural } from '../wording';
import { ChannelTimeline } from './ChannelTimeline';
import { NarrativeBadge } from './NarrativeBadge';

/** One message, shown once: the text on the left, every channel that posted it on the right. */
export function GroupCard({ group }: { group: PostGroupDto }) {
  const { pathname, search } = useLocation();
  return (
    <Card padding="none">
      <article aria-label={`Message posted by ${plural(group.channelsCount, 'channel')}`}>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-brand-100 px-5 py-3">
          <h3 className="text-sm font-bold text-ink-primary">
            {plural(group.channelsCount, 'channel')} posted this within{' '}
            {formatDuration(group.spanSeconds)}
          </h3>
          <NarrativeBadge label={group.label} />
        </div>
        <div className="grid gap-5 px-5 py-4 md:grid-cols-2">
          <div>
            <p className="line-clamp-6 whitespace-pre-line break-words text-sm leading-relaxed text-ink-primary">
              {group.text || 'A post without text.'}
            </p>
            <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
              <Link
                to={`/messages/${group.id}`}
                // Lets the message's own back link return to this page of the list.
                state={pathname === '/messages' ? { list: search } : undefined}
                className="inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline"
              >
                Compare the posts
                <Icon name="arrow-right" className="text-[10px]" />
              </Link>
              <span className="text-ink-muted">{group.firstPostedAt.slice(0, 16)}</span>
            </p>
          </div>
          <ChannelTimeline channels={group.channels} limit={6} />
        </div>
      </article>
    </Card>
  );
}
