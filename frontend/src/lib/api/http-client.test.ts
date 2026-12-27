import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { signInForTest, TEST_SESSION } from '../../test/session';
import { ApiError, FetchHttpClient } from './http-client';
import { sessionStore } from './session';

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

const EXPIRED = { error: { code: 'TOKEN_EXPIRED', message: 'Your session has expired.' } };

describe('FetchHttpClient session handling', () => {
  const fetchMock = vi.fn<typeof fetch>();
  const client = new FetchHttpClient('http://api');

  beforeEach(() => {
    signInForTest();
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('renews an expired token once for all waiting requests, then repeats them', async () => {
    const renewed = { ...TEST_SESSION, accessToken: 'access-2', refreshToken: 'refresh-2' };
    fetchMock.mockImplementation((url, init) => {
      if (String(url).endsWith('/auth/refresh')) return Promise.resolve(json(200, renewed));
      const auth = (init?.headers as Record<string, string>).Authorization;
      return Promise.resolve(auth === 'Bearer access-2' ? json(200, 'ok') : json(401, EXPIRED));
    });

    await expect(Promise.all([client.get('/a'), client.get('/b')])).resolves.toEqual(['ok', 'ok']);
    const refreshCalls = fetchMock.mock.calls.filter(([u]) => String(u).endsWith('/refresh'));
    expect(refreshCalls).toHaveLength(1);
    expect(sessionStore.get()?.refreshToken).toBe('refresh-2');
  });

  it('logs out when the session cannot be renewed', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(json(401, EXPIRED)));
    await expect(client.get('/a')).rejects.toBeInstanceOf(ApiError);
    expect(sessionStore.get()).toBeNull();
  });

  it('stays logged in when the server is only unreachable', async () => {
    fetchMock.mockRejectedValue(new TypeError('network'));
    await expect(client.get('/a')).rejects.toMatchObject({ code: 'NETWORK' });
    expect(sessionStore.get()).not.toBeNull();
  });
});
