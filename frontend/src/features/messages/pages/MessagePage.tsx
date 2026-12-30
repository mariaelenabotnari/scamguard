import { useQuery } from '@tanstack/react-query';
import { Link, useLocation, useParams } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Badge, Card, Icon } from '../../../components/ui';
import type { GroupPostDto } from '../../../dtos/group.dto';
import { groupService } from '../../../services/group.service';
import { NarrativeBadge } from '../components/NarrativeBadge';
import { formatDuration, MATCH_TEXT, plural } from '../wording';

function PostCard({ post, isFirst }: { post: GroupPostDto; isFirst: boolean }) {
  const match = post.matchKind ? MATCH_TEXT[post.matchKind] : null;
  return (
    <Card padding="none" className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2.5">
          {post.followed ? (
            <Link
              to={`/channels/${post.channelId}`}
              className="text-sm font-bold text-ink-primary hover:text-brand-700 hover:underline"
            >
              {post.handle}
            </Link>
          ) : (
            <span className="text-sm font-bold text-ink-secondary">{post.handle}</span>
          )}
          <Badge variant={isFirst ? 'brand' : 'neutral'}>
            {isFirst ? 'First' : `+${formatDuration(post.delaySeconds)}`}
          </Badge>
          {match ? (
            <span className="text-xs text-ink-muted" title={match.explanation}>
              {match.label}
            </span>
          ) : null}
        </div>
        <span className="text-xs text-ink-muted">{post.postedAt}</span>
      </div>
      <p className="mt-3 whitespace-pre-line break-words text-sm leading-relaxed text-ink-primary">
        {post.diff.length > 0
          ? post.diff.map((token, index) =>
              token.isChanged ? (
                <mark
                  key={index}
                  className="rounded bg-status-warningBg px-0.5 text-status-warningText"
                >
                  {token.text}
                </mark>
              ) : (
                <span key={index}>{token.text}</span>
              ),
            )
          : post.text || 'A post without text.'}
      </p>
      <div className="mt-3 text-xs">
        {post.isDeletedAtSource ? (
          <span className="font-semibold text-status-warningText">
            Deleted in Telegram; only a simplified copy of the text is kept.
          </span>
        ) : post.url ? (
          <a
            href={post.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline"
          >
            <Icon name="telegram" />
            Open in Telegram
          </a>
        ) : null}
      </div>
    </Card>
  );
}

export function MessagePage() {
  const { groupId = '' } = useParams<{ groupId: string }>();
  const from = useLocation().state as { list?: string } | null;
  const group = useQuery({
    queryKey: ['groups', 'detail', groupId],
    queryFn: () => groupService.detail(groupId),
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-5">
        <Link
          to={`/messages${from?.list ?? ''}`}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted hover:text-brand-700"
        >
          <Icon name="chevron-left" className="text-[10px]" />
          Repeated messages
        </Link>
        <QueryState query={group} what="this message">
          {(data) => (
            <>
              <PageHeader
                title={`${plural(data.channelsCount, 'channel')} within ${formatDuration(data.spanSeconds)}`}
                actions={<NarrativeBadge label={data.label} />}
              />
              {data.posts.some((p) => p.diff.some((t) => t.isChanged)) ? (
                <p className="text-xs text-ink-muted">
                  <mark className="rounded bg-status-warningBg px-1 text-status-warningText">
                    Marked
                  </mark>{' '}
                  words differ from the first post.
                </p>
              ) : null}
              <ol className="space-y-4">
                {data.posts.map((post, index) => (
                  <li key={post.id}>
                    <PostCard post={post} isFirst={index === 0} />
                  </li>
                ))}
              </ol>
            </>
          )}
        </QueryState>
      </div>
    </AppShell>
  );
}
