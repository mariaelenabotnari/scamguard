import { Link } from 'react-router-dom';
import { Card, Icon } from '../../../components/ui';
import type { SinglePostDto } from '../../../dtos/group.dto';
import { NarrativeBadge } from './NarrativeBadge';

/** A post that no other collected channel repeated. */
export function SinglePostCard({ post }: { post: SinglePostDto }) {
  return (
    <Card padding="none">
      <article aria-label={`Post of ${post.handle}`}>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-brand-100 px-5 py-3">
          <h3 className="text-sm font-bold text-ink-primary">
            {post.followed ? (
              <Link
                to={`/channels/${post.channelId}`}
                className="hover:text-brand-700 hover:underline"
              >
                {post.handle}
              </Link>
            ) : (
              <>
                {post.handle}{' '}
                <span className="text-xs font-medium text-ink-muted">not on your list</span>
              </>
            )}
          </h3>
          <NarrativeBadge label={post.label} />
        </div>
        <div className="px-5 py-4">
          <p className="line-clamp-6 whitespace-pre-line break-words text-sm leading-relaxed text-ink-primary">
            {post.text}
          </p>
          <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
            {post.url ? (
              <a
                href={post.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline"
              >
                Open in Telegram
                <Icon name="arrow-right" className="text-[10px]" />
              </a>
            ) : null}
            <span className="text-ink-muted">{post.postedAt.slice(0, 16)}</span>
          </p>
        </div>
      </article>
    </Card>
  );
}
