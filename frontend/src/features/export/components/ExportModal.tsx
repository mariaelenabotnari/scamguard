import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button, Modal, Select } from '../../../components/ui';
import type { ExportFormat, ExportScope } from '../../../dtos/export.dto';
import { errorText } from '../../../lib/errors';
import { exportService } from '../../../services/export.service';

export function ExportModal({ defaultScope }: { defaultScope: ExportScope }) {
  const client = useQueryClient();
  const [isOpen, setIsOpen] = useState(false);
  const [scope, setScope] = useState<ExportScope>(defaultScope);
  const [format, setFormat] = useState<ExportFormat>('csv');
  const quota = useQuery({
    queryKey: ['export-quota'],
    queryFn: exportService.quota,
    enabled: isOpen,
  });
  const download = useMutation({
    mutationFn: () => exportService.download(scope, format),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['export-quota'] }),
  });

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        leftIcon="download"
        onClick={() => {
          download.reset();
          setIsOpen(true);
        }}
      >
        Export
      </Button>
      <Modal
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        title="Export"
        footer={
          <Button
            size="sm"
            leftIcon="download"
            isLoading={download.isPending}
            onClick={() => download.mutate()}
          >
            Download
          </Button>
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Select
              label="What"
              value={scope}
              onChange={(e) => setScope(e.target.value as ExportScope)}
              options={[
                { value: 'groups', label: 'Repeated messages' },
                { value: 'channels', label: 'Channels and risk scores' },
              ]}
            />
            <Select
              label="File type"
              value={format}
              onChange={(e) => setFormat(e.target.value as ExportFormat)}
              options={[
                { value: 'csv', label: 'CSV (Excel)' },
                { value: 'json', label: 'JSON' },
              ]}
            />
          </div>
          {quota.data ? (
            <p className="text-xs text-ink-muted">
              {quota.data.dailyExportsLimit - quota.data.dailyExportsUsed} of{' '}
              {quota.data.dailyExportsLimit} exports left today.
            </p>
          ) : null}
          {download.isError ? (
            <p role="alert" className="text-xs font-semibold text-status-dangerText">
              {errorText(download.error)}
            </p>
          ) : null}
          {download.data ? (
            <p role="status" className="text-xs font-semibold text-status-successText">
              Saved as {download.data}
            </p>
          ) : null}
        </div>
      </Modal>
    </>
  );
}
