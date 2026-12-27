import React from 'react';
import { Link } from 'react-router-dom';
import { Card, Icon } from '../../../components/ui';
import type { PostGroupDto } from '../../../dtos/group.dto';
import { formatDuration, plural } from '../wording';
import { ChannelTimeline } from './ChannelTimeline';
import { NarrativeBadge } from './NarrativeBadge';

export interface GroupCardProps {
  group: PostGroupDto;
  /** Extra buttons, e.g. dismissing an alert. */
  actions?: React.ReactNode;
}

/** One message, shown once, with every channel that posted it. */
export function GroupCard({ group, actions }: GroupCardProps) {
  return (
    <Card padding="none" className="p-5">
      <article aria-label={`Message posted by ${plural(group.channelsCount, 'channel')}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <NarrativeBadge label={group.label} />
          <span className="text-xs text-ink-muted">{group.firstPostedAt.slice(0, 16)}</span>
        </div>
        <p className="mt-3 line-clamp-4 whitespace-pre-line break-words text-sm leading-relaxed text-ink-primary">
          {group.text || 'A post without text.'}
        </p>
        <p className="mb-1.5 mt-4 text-xs font-bold text-ink-primary">
          {plural(group.channelsCount, 'channel')} within {formatDuration(group.spanSeconds)}
        </p>
        <ChannelTimeline channels={group.channels} limit={5} />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <Link
            to={`/messages/${group.id}`}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
          >
            Compare the posts
            <Icon name="arrow-right" className="text-[10px]" />
          </Link>
          {actions}
        </div>
      </article>
    </Card>
  );
}
