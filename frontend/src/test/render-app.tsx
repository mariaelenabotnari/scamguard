import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AppRoutes } from '../app/router';
import recorded from './api-responses.json';
import { signInForTest } from './session';

/** Real backend responses; a backend test fails when they no longer match its API. */
export const API = recorded;

export interface FakeReply {
  status: number;
  body?: unknown;
}

/** Renders the app's pages at `path`; the test supplies `fetch` and the session. */
export function renderRoutes(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/**
 * Renders the signed-in app at `path` against recorded backend responses.
 * `replies` overrides single requests, e.g. `{ 'GET /groups': { status: 200, body: [] } }`.
 */
export function renderApp(path: string, replies: Record<string, FakeReply> = {}) {
  signInForTest();
  const recordedReplies: Record<string, unknown> = {
    ...API,
    [`/groups/${API['/groups/:id'].id}`]: API['/groups/:id'],
  };
  const requests: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>((input, init) => {
      const url = new URL(String(input));
      const route = url.pathname.replace('/api/v1', '');
      const key = `${init?.method ?? 'GET'} ${route}`;
      requests.push(`${key}${url.search}`);
      const reply = replies[key] ?? {
        status: route in recordedReplies ? 200 : 404,
        body: recordedReplies[route] ?? { error: { code: 'NOT_FOUND', message: `No ${key}` } },
      };
      return Promise.resolve(
        new Response(reply.status === 204 ? null : JSON.stringify(reply.body), {
          status: reply.status,
        }),
      );
    }),
  );
  renderRoutes(path);
  return { requests };
}
