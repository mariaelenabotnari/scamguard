import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React, { useEffect, useRef } from 'react';
import { useCurrentUser } from '../features/auth/useSession';

const defaultQueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

export interface AppProvidersProps {
  children: React.ReactNode;
}

export function AppProviders({ children }: AppProvidersProps) {
  const userId = useCurrentUser()?.id;
  const previousUserId = useRef(userId);

  // Never show one account's cached data to the next one on the same computer.
  useEffect(() => {
    if (previousUserId.current !== userId) {
      previousUserId.current = userId;
      defaultQueryClient.clear();
    }
  }, [userId]);

  return <QueryClientProvider client={defaultQueryClient}>{children}</QueryClientProvider>;
}
