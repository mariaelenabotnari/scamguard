import { Button } from './Button';

export interface PaginationProps {
  page: number;
  pages: number;
  onChange: (page: number) => void;
}

/** First, last and the pages around the current one; `null` where numbers are left out. */
function visiblePages(page: number, pages: number): (number | null)[] {
  const shown: (number | null)[] = [];
  for (let n = 1; n <= pages; n += 1) {
    if (n === 1 || n === pages || Math.abs(n - page) <= 1) shown.push(n);
    else if (shown[shown.length - 1] !== null) shown.push(null);
  }
  return shown;
}

/** Previous, page numbers, next. Nothing when everything fits on one page. */
export function Pagination({ page, pages, onChange }: PaginationProps) {
  if (pages < 2) return null;
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-center gap-1.5">
      <Button
        variant="ghost"
        size="sm"
        leftIcon="chevron-left"
        aria-label="Previous"
        disabled={page === 1}
        onClick={() => onChange(page - 1)}
      >
        <span className="hidden sm:inline">Previous</span>
      </Button>
      {visiblePages(page, pages).map((n, i) =>
        n === null ? (
          <span key={`gap-${i}`} aria-hidden="true" className="px-1 text-xs text-ink-muted">
            …
          </span>
        ) : (
          <Button
            key={n}
            variant={n === page ? 'primary' : 'ghost'}
            size="sm"
            aria-label={`Page ${n}`}
            aria-current={n === page ? 'page' : undefined}
            onClick={() => onChange(n)}
          >
            {n}
          </Button>
        ),
      )}
      <Button
        variant="ghost"
        size="sm"
        rightIcon="chevron-right"
        aria-label="Next"
        disabled={page === pages}
        onClick={() => onChange(page + 1)}
      >
        <span className="hidden sm:inline">Next</span>
      </Button>
    </nav>
  );
}
