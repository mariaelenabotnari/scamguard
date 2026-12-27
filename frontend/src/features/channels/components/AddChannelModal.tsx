import { useMutation, useQueryClient } from '@tanstack/react-query';
import React, { useState } from 'react';
import { Button, Input, Modal } from '../../../components/ui';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';

export function AddChannelModal() {
  const client = useQueryClient();
  const [isOpen, setIsOpen] = useState(false);
  const [handle, setHandle] = useState('');
  const add = useMutation({
    mutationFn: channelService.add,
    onSuccess: () => {
      setHandle('');
      setIsOpen(false);
      void client.invalidateQueries();
    },
  });

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (handle.trim()) add.mutate(handle.trim());
  };

  return (
    <>
      <Button leftIcon="plus" size="sm" onClick={() => setIsOpen(true)}>
        Add channel
      </Button>
      <Modal isOpen={isOpen} onClose={() => setIsOpen(false)} title="Add a Telegram channel">
        <form onSubmit={submit} className="space-y-4" noValidate>
          <Input
            aria-label="Telegram channel"
            placeholder="@channel or https://t.me/channel"
            leftIcon="telegram"
            autoFocus
            value={handle}
            onChange={(e) => {
              setHandle(e.target.value);
              add.reset();
            }}
            error={add.isError ? errorText(add.error) : undefined}
            hint={
              add.isPending
                ? 'Finding it on Telegram and downloading its last 30 days…'
                : 'Only public channels can be added.'
            }
          />
          <Button
            type="submit"
            isLoading={add.isPending}
            disabled={!handle.trim()}
            className="w-full"
          >
            Add
          </Button>
        </form>
      </Modal>
    </>
  );
}
