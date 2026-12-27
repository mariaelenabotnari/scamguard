import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Icon } from '../../../components/ui';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';

/** Adds a channel seen in the results to the account's list. */
export function FollowButton({ handle }: { handle: string }) {
  const client = useQueryClient();
  const { mutate, error, isPending } = useMutation({
    mutationFn: channelService.add,
    onSuccess: () => void client.invalidateQueries(),
  });
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={() => mutate(handle)}
        disabled={isPending}
        aria-label={`Add ${handle} to your channels`}
        className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 px-3 py-1 text-xs font-semibold text-brand-700 hover:bg-surface-panel disabled:opacity-60"
      >
        <Icon name="plus" className="text-[10px]" /> {isPending ? 'Adding…' : 'Add'}
      </button>
      {error ? (
        <span role="alert" className="text-xs text-status-dangerText">
          {errorText(error)}
        </span>
      ) : null}
    </span>
  );
}
