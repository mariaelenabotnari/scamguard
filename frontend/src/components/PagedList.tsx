import { useRef, type ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Pagination } from './ui';

export interface PagedListProps<T> {
  items: readonly T[];
  perPage: number;
  children: (visible: readonly T[]) => ReactNode;
}

/** One page of a long list. The page is in the address, so Back returns to the same place. */
export function PagedList<T>({ items, perPage, children }: PagedListProps<T>) {
  const [params, setParams] = useSearchParams();
  const top = useRef<HTMLDivElement>(null);
  const pages = Math.max(1, Math.ceil(items.length / perPage));
  // An old link can ask for a page that no longer exists.
  const page = Math.min(pages, Math.max(1, Math.floor(Number(params.get('page'))) || 1));
  const start = (page - 1) * perPage;

  const open = (next: number) => {
    setParams((current) => {
      const changed = new URLSearchParams(current);
      if (next > 1) changed.set('page', String(next));
      else changed.delete('page');
      return changed;
    });
    top.current?.scrollIntoView?.({ block: 'start' });
  };

  return (
    <div ref={top} className="scroll-mt-8 space-y-4">
      {children(items.slice(start, start + perPage))}
      {pages > 1 ? (
        <div className="space-y-2">
          <Pagination page={page} pages={pages} onChange={open} />
          <p className="text-center text-xs text-ink-muted">
            {start + 1} to {Math.min(start + perPage, items.length)} of {items.length}
          </p>
        </div>
      ) : null}
    </div>
  );
}
