import type { SinglePostsDto } from '../../../dtos/group.dto';

/** Says when some posts have no label yet, so a short list isn't taken for the final result. */
export function CheckProgress({ data }: { data: SinglePostsDto }) {
  if (data.unchecked === 0) return null;
  const count = `${data.unchecked.toLocaleString('en-US')} ${data.unchecked === 1 ? 'post' : 'posts'}`;
  return (
    <p role="status" className="text-xs font-semibold text-brand-700">
      {data.checking
        ? `Still checking ${count}. Results appear here by themselves.`
        : `${count} not checked yet.`}
    </p>
  );
}
