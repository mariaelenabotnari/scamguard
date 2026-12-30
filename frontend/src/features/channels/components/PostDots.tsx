import { toDots, type PostMix } from '../postMix';

const KINDS = [
  { key: 'flagged', label: 'possible disinformation', color: 'bg-status-dangerText' },
  { key: 'shared', label: 'also in other channels', color: 'bg-brand-500' },
  { key: 'alone', label: 'only in this channel', color: 'bg-brand-200' },
] as const;

/** 100 dots stand for all posts of a channel, coloured by kind. */
export function PostDots({ mix }: { mix: PostMix }) {
  const dots = toDots(mix);
  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row">
      <div aria-hidden="true" className="grid shrink-0 grid-cols-10 gap-1.5">
        {KINDS.flatMap(({ key, color }) =>
          Array.from({ length: dots[key] }, (_, i) => (
            <span key={`${key}-${i}`} className={`h-2.5 w-2.5 rounded-full ${color}`} />
          )),
        )}
      </div>
      <ul aria-label="Kinds of posts" className="space-y-3">
        {KINDS.map(({ key, label, color }) => (
          <li key={key} className="flex items-center gap-2.5 text-xs text-ink-secondary">
            <span aria-hidden="true" className={`h-3 w-3 shrink-0 rounded-full ${color}`} />
            <span>
              <strong className="text-base font-extrabold text-ink-primary">
                {mix[key].toLocaleString('en-US')}
              </strong>{' '}
              {label}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
