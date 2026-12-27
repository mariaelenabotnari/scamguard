import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { labelText, plural } from '../../features/messages/wording';
import { errorText } from '../../lib/errors';
import { useClickOutside } from '../../lib/useClickOutside';
import { groupService } from '../../services/group.service';
import { layoutService } from '../../services/layout.service';
import { Button, Icon } from '../ui';

/** The bell with the number of notifications; pressing it lists them, newest first. */
export function NotificationBell() {
  const client = useQueryClient();
  const [isOpen, setIsOpen] = useState(false);
  const ref = useClickOutside<HTMLDivElement>(isOpen, () => setIsOpen(false));
  const summary = useQuery({
    queryKey: ['summary'],
    queryFn: layoutService.summary,
    refetchInterval: 60_000,
  });
  const alerts = useQuery({
    queryKey: ['alerts'],
    queryFn: groupService.alerts,
    enabled: isOpen,
  });
  const refresh = () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['alerts'] }),
      client.invalidateQueries({ queryKey: ['summary'] }),
    ]);
  const remove = useMutation({ mutationFn: groupService.dismissAlert, onSuccess: refresh });
  const removeAll = useMutation({ mutationFn: groupService.dismissAllAlerts, onSuccess: refresh });
  const count = summary.data?.unreadAlertsCount ?? 0;
  const error = alerts.error ?? remove.error ?? removeAll.error;

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => {
          if (!isOpen) void refresh();
          setIsOpen(!isOpen);
        }}
        aria-label={`Notifications (${count})`}
        aria-expanded={isOpen}
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-full bg-surface-card text-ink-primary shadow-card transition-colors hover:bg-surface-banner"
      >
        <Icon name="bell" className="text-sm" />
        {count > 0 ? (
          <span
            aria-hidden="true"
            className="absolute -right-1.5 -top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-status-dangerText px-1 text-[10px] font-bold text-white ring-2 ring-surface-app"
          >
            {count > 99 ? '99+' : count}
          </span>
        ) : null}
      </button>

      {isOpen ? (
        <section
          aria-label="Notifications"
          className="fixed inset-x-3 top-20 z-40 rounded-card border border-brand-100 bg-surface-card shadow-shell sm:absolute sm:inset-x-auto sm:right-0 sm:top-11 sm:w-96"
        >
          <div className="flex items-center justify-between border-b border-brand-100 px-4 py-2.5">
            <h2 className="text-sm font-bold text-ink-primary">Notifications</h2>
            {alerts.data && alerts.data.length > 1 ? (
              <Button
                variant="ghost"
                size="sm"
                isLoading={removeAll.isPending}
                onClick={() => removeAll.mutate()}
              >
                Delete all
              </Button>
            ) : null}
          </div>
          {error ? (
            <p role="alert" className="px-4 py-3 text-xs font-medium text-status-dangerText">
              {errorText(error)}
            </p>
          ) : null}
          {alerts.isPending ? (
            <p role="status" className="px-4 py-6 text-center text-xs text-ink-muted">
              Loading…
            </p>
          ) : null}
          {alerts.data?.length === 0 ? (
            <p className="px-4 py-6 text-center text-xs text-ink-muted">
              Nothing new. Possible disinformation posted by several channels appears here.
            </p>
          ) : null}
          <ul className="max-h-96 divide-y divide-brand-100 overflow-y-auto">
            {alerts.data?.map(({ id, group }) => (
              <li key={id} className="flex items-start gap-2 px-4 py-3">
                <Link
                  to={`/messages/${group.id}`}
                  onClick={() => setIsOpen(false)}
                  className="group min-w-0 flex-1 text-xs"
                >
                  <span className="font-bold text-status-dangerText">{labelText(group.label)}</span>
                  <span className="mt-1 line-clamp-2 break-words text-ink-primary group-hover:underline">
                    {group.text}
                  </span>
                  <span className="mt-1 block text-ink-muted">
                    {plural(group.channelsCount, 'channel')} · {group.lastPostedAt.slice(0, 16)}
                  </span>
                </Link>
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label="Delete this notification"
                  title="Delete"
                  isLoading={remove.isPending && remove.variables === id}
                  onClick={() => remove.mutate(id)}
                >
                  <Icon name="trash" />
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
