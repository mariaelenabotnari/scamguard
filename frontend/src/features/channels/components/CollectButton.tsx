import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button } from '../../../components/ui';
import { errorText } from '../../../lib/errors';
import { channelService } from '../../../services/channel.service';
import { plural } from '../../messages/wording';

/** Downloads new posts of the active channels and says how many there were. */
export function CollectButton() {
  const client = useQueryClient();
  const { mutate, data, error, isPending } = useMutation({
    mutationFn: channelService.collect,
    onSuccess: () => void client.invalidateQueries(),
  });
  let message: string | null = null;
  if (error) message = errorText(error);
  else if (data?.errorMessage) message = data.errorMessage;
  else if (data) {
    message = data.messagesSaved
      ? `${plural(data.messagesSaved, 'new post')} downloaded.`
      : 'No new posts.';
  }
  return (
    <>
      {message ? (
        <span role="status" className="text-xs text-ink-muted">
          {message}
        </span>
      ) : null}
      <Button
        variant="outline"
        size="sm"
        leftIcon="rotate-right"
        isLoading={isPending}
        onClick={() => mutate()}
      >
        Get new posts
      </Button>
    </>
  );
}
