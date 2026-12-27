import type { UseQueryResult } from '@tanstack/react-query';
import React from 'react';
import { errorText } from '../lib/errors';
import { Button, EmptyState, Skeleton } from './ui';

export interface QueryStateProps<TData> {
  query: UseQueryResult<TData>;
  /** What is being loaded, e.g. "your channels". */
  what: string;
  children: (data: TData) => React.ReactNode;
}

/** Loading, error with a retry button, or the loaded data. */
export function QueryState<TData>({ query, what, children }: QueryStateProps<TData>) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.isError) {
    return (
      <EmptyState
        icon="triangle-exclamation"
        title={`Could not load ${what}`}
        description={errorText(query.error)}
        action={
          <Button size="sm" leftIcon="rotate-right" onClick={() => void query.refetch()}>
            Try again
          </Button>
        }
      />
    );
  }
  return (
    <div aria-label={`Loading ${what}`} className="space-y-4">
      <Skeleton variant="block" className="h-36 w-full" />
      <Skeleton variant="block" className="h-36 w-full" />
    </div>
  );
}
