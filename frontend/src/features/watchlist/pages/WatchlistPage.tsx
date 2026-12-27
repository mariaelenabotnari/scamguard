import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Button, Card, EmptyState, Icon, Input } from '../../../components/ui';
import type { FollowedChannelDto } from '../../../dtos/channel.dto';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';
import { RiskBadge } from '../../channels/components/RiskBadge';
import { ScoreTrend } from '../../channels/components/ScoreTrend';
import { ExportModal } from '../../export/components/ExportModal';

function AddChannelForm() {
  const client = useQueryClient();
  const [handle, setHandle] = useState('');
  const add = useMutation({
    mutationFn: channelService.add,
    onSuccess: () => {
      setHandle('');
      void client.invalidateQueries();
    },
  });

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (handle.trim()) add.mutate(handle.trim());
  };

  return (
    <Card padding="none" className="p-5">
      <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row sm:items-start" noValidate>
        <div className="flex-1">
          <Input
            aria-label="Telegram channel"
            placeholder="@channel or https://t.me/channel"
            leftIcon="telegram"
            value={handle}
            onChange={(e) => {
              setHandle(e.target.value);
              add.reset();
            }}
            error={add.isError ? errorText(add.error) : undefined}
          />
        </div>
        <Button type="submit" leftIcon="plus" isLoading={add.isPending} disabled={!handle.trim()}>
          Add channel
        </Button>
      </form>
      {add.isPending ? (
        <p role="status" className="mt-2 text-xs text-ink-muted">
          Finding it on Telegram and downloading its last 30 days…
        </p>
      ) : null}
    </Card>
  );
}

function ChannelRow({ channel }: { channel: FollowedChannelDto }) {
  const client = useQueryClient();
  const [isConfirming, setIsConfirming] = useState(false);
  const refresh = () => void client.invalidateQueries();
  const toggle = useMutation({ mutationFn: channelService.toggle, onSuccess: refresh });
  const remove = useMutation({ mutationFn: channelService.remove, onSuccess: refresh });
  const isActive = channel.status === 'active';
  const error = toggle.error ?? remove.error;

  return (
    <li className="space-y-2 px-5 py-4">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
        <div className="min-w-0 flex-1 basis-52">
          <Link
            to={`/channels/${channel.id}`}
            className="block truncate text-sm font-bold text-ink-primary hover:text-brand-700 hover:underline"
          >
            {channel.title}
          </Link>
          <p className="text-xs text-ink-muted">
            {channel.handle}
            {channel.subscribersCount > 0
              ? ` · ${channel.subscribersCount.toLocaleString('en-US')} subscribers`
              : ''}
            {isActive ? '' : ' · paused'}
          </p>
        </div>
        <ScoreTrend scores={channel.scoreHistory} label={`Risk of ${channel.handle}`} />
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
      <p className="text-xs text-ink-secondary">{channel.risk.summary}</p>
      {channel.lastError ? (
        <p className="text-xs font-medium text-status-warningText">
          Last download failed: {channel.lastError}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs font-medium text-status-dangerText">
          {errorText(error)}
        </p>
      ) : null}
    </li>
  );
}

export function WatchlistPage() {
  const channels = useQuery({ queryKey: ['channels'], queryFn: channelService.list });
  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Channels"
          description="Your public Telegram channels, riskiest first."
          actions={<ExportModal defaultScope="channels" />}
        />
        <AddChannelForm />
        <QueryState query={channels} what="your channels">
          {(list) =>
            list.length > 0 ? (
              <Card padding="none">
                <ul aria-label="Your channels" className="divide-y divide-brand-100">
                  {[...list]
                    .sort((a, b) => b.risk.score - a.risk.score)
                    .map((channel) => (
                      <ChannelRow key={channel.id} channel={channel} />
                    ))}
                </ul>
              </Card>
            ) : (
              <EmptyState
                icon="tower-broadcast"
                title="No channels yet"
                description="Add at least two channels to see which messages they share."
              />
            )
          }
        </QueryState>
      </div>
    </AppShell>
  );
}
