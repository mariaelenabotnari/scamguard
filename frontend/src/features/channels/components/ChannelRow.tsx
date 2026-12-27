import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Icon } from '../../../components/ui';
import type { FollowedChannelDto } from '../../../dtos/channel.dto';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';
import { plural } from '../../messages/wording';
import { RiskBadge } from './RiskBadge';

export interface ChannelRowProps {
  channel: FollowedChannelDto;
  days: number;
  /** Messages of this channel in the chosen period that other channels posted too. */
  repeated: { total: number; flagged: number } | undefined;
}

export function ChannelRow({ channel, days, repeated }: ChannelRowProps) {
  const client = useQueryClient();
  const [isConfirming, setIsConfirming] = useState(false);
  const refresh = () => void client.invalidateQueries();
  const toggle = useMutation({ mutationFn: channelService.toggle, onSuccess: refresh });
  const remove = useMutation({ mutationFn: channelService.remove, onSuccess: refresh });
  const isActive = channel.status === 'active';
  const error = toggle.error ?? remove.error;

  return (
    <li className="px-5 py-3.5">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="min-w-0 flex-1 basis-44">
          <Link
            to={`/channels/${channel.id}`}
            className="block truncate text-sm font-bold text-ink-primary hover:text-brand-700 hover:underline"
          >
            {channel.title}
          </Link>
          <p className="truncate text-xs text-ink-muted">
            {channel.handle}
            {isActive ? '' : ' · paused'}
          </p>
        </div>
        <div className="basis-44 text-xs">
          {repeated && repeated.total > 0 ? (
            <Link
              to={`/messages?days=${days}&channels=${channel.id}`}
              className="font-semibold text-brand-700 hover:underline"
            >
              {plural(repeated.total, 'repeated message')}
              {repeated.flagged > 0 ? (
                <span className="block font-medium text-status-dangerText">
                  {repeated.flagged} marked as possible disinformation
                </span>
              ) : null}
            </Link>
          ) : repeated ? (
            <span className="text-ink-muted">No repeated messages</span>
          ) : null}
        </div>
        <div className="w-24">
          <RiskBadge risk={channel.risk} />
        </div>
        <div className="flex items-center gap-1">
          {isConfirming ? (
            <>
              <Button
                variant="danger"
                size="sm"
                isLoading={remove.isPending}
                onClick={() => remove.mutate(channel.id)}
              >
                Remove
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setIsConfirming(false)}>
                Keep
              </Button>
            </>
          ) : (
            <>
              <Button
                variant="ghost"
                size="sm"
                isLoading={toggle.isPending}
                aria-label={`${isActive ? 'Pause' : 'Resume'} ${channel.handle}`}
                title={isActive ? 'Stop downloading new posts' : 'Download new posts again'}
                onClick={() => toggle.mutate(channel.id)}
              >
                <Icon name={isActive ? 'pause' : 'play'} />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Remove ${channel.handle}`}
                title="Remove from your list"
                onClick={() => setIsConfirming(true)}
              >
                <Icon name="trash" />
              </Button>
            </>
          )}
        </div>
      </div>
      {channel.lastError ? (
        <p className="mt-1.5 text-xs font-medium text-status-warningText">
          Last download failed: {channel.lastError}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-1.5 text-xs font-medium text-status-dangerText">
          {errorText(error)}
        </p>
      ) : null}
    </li>
  );
}
