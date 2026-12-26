import { useEffect, useState } from 'react';
import { Icon, Skeleton } from '../../../components/ui';
import type { ClusterDetailDto } from '../../../dtos/cluster.dto';
import type { IClusterService } from '../../../services/cluster.service';
import { formatDelay } from '../matchLabel';

export interface ChannelWordingProps {
  clusterId: string;
  service: IClusterService;
}

/** Each channel's own text, with the words that differ from the first post highlighted. */
export function ChannelWording({ clusterId, service }: ChannelWordingProps) {
  const [detail, setDetail] = useState<ClusterDetailDto | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isCurrent = true;
    service
      .getClusterDetail(clusterId)
      .then((result) => {
        if (isCurrent) setDetail(result);
      })
      .catch((err: unknown) => {
        if (isCurrent) setError(err instanceof Error ? err.message : 'Could not load the texts.');
      });
    return () => {
      isCurrent = false;
    };
  }, [clusterId, service]);

  if (error) {
    return (
      <p role="alert" className="text-xs font-medium text-status-dangerText">
        {error}
      </p>
    );
  }
  if (!detail) {
    return <Skeleton variant="block" className="h-24 w-full" />;
  }

  return (
    <div>
      <p className="mb-2 text-xs text-ink-muted">
        <mark className="rounded bg-status-warningBg px-1 font-bold text-status-warningText">
          Highlighted
        </mark>{' '}
        words differ from the first post.
      </p>
      <ol className="space-y-3">
        {detail.posts.map((post, index) => (
          <li key={post.id} className="rounded-badge border border-brand-100 p-3.5">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-bold text-ink-primary">{post.handle}</span>
              <span className="flex items-center gap-3 text-ink-muted">
                <span>{post.postedAt}</span>
                <span>{formatDelay(index === 0 ? 0 : post.delaySeconds)}</span>
                {post.originalUrl && !post.isDeletedAtSource ? (
                  <a
                    href={post.originalUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
                  >
                    <Icon name="telegram" className="text-[11px]" />
                    <span>Open in Telegram</span>
                  </a>
                ) : null}
              </span>
            </div>
            {post.isDeletedAtSource ? (
              <p className="text-xs italic text-ink-muted">
                The original post was deleted. Only a fingerprint of the text is kept.
              </p>
            ) : (
              <p className="text-sm leading-relaxed text-ink-primary">
                {post.diffTokens.length > 0
                  ? post.diffTokens.map((token, i) =>
                      token.isChanged ? (
                        <mark
                          key={i}
                          className="rounded bg-status-warningBg px-0.5 font-semibold text-status-warningText"
                        >
                          {token.text}
                        </mark>
                      ) : (
                        <span key={i}>{token.text}</span>
                      ),
                    )
                  : (post.rawText ?? post.normalizedText)}
              </p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
