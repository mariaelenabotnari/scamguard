import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { AppShell } from '../../../components/layout';
import { PageHeader } from '../../../components/PageHeader';
import { QueryState } from '../../../components/QueryState';
import { Button, EmptyState, Tabs } from '../../../components/ui';
import type { AlertDto, AlertSeverity } from '../../../dtos/group.dto';
import { errorText } from '../../../lib/errors';
import { groupService } from '../../../services/group.service';
import { GroupCard } from '../../messages/components/GroupCard';

const TABS: readonly { value: AlertSeverity | 'all'; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
];

function AlertItem({ alert }: { alert: AlertDto }) {
  const client = useQueryClient();
  const dismiss = useMutation({
    mutationFn: groupService.dismissAlert,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['alerts'] });
      void client.invalidateQueries({ queryKey: ['summary'] });
    },
  });
  return (
    <GroupCard
      group={alert.group}
      actions={
        <div className="flex items-center gap-3">
          {dismiss.isError ? (
            <span role="alert" className="text-xs text-status-dangerText">
              {errorText(dismiss.error)}
            </span>
          ) : null}
          <Button
            variant="ghost"
            size="sm"
            leftIcon="check"
            isLoading={dismiss.isPending}
            onClick={() => dismiss.mutate(alert.id)}
          >
            Dismiss
          </Button>
        </div>
      }
    />
  );
}

export function AlertsPage() {
  const [severity, setSeverity] = useState<AlertSeverity | 'all'>('all');
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: groupService.alerts });
  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Alerts"
          description="Possible narratives posted by several channels. High: 4 or more channels, or 3 within half an hour."
          actions={
            <Tabs
              ariaLabel="Alert level"
              variant="soft"
              items={TABS}
              value={severity}
              onChange={setSeverity}
            />
          }
        />
        <QueryState query={alerts} what="alerts">
          {(all) => {
            const shown = all.filter((a) => severity === 'all' || a.severity === severity);
            return shown.length > 0 ? (
              <div className="space-y-4">
                {shown.map((alert) => (
                  <AlertItem key={alert.id} alert={alert} />
                ))}
              </div>
            ) : (
              <EmptyState
                icon="circle-check"
                title="No alerts"
                description="Nothing here needs your attention."
              />
            );
          }}
        </QueryState>
      </div>
    </AppShell>
  );
}
