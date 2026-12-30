import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { signInForTest, TEST_SESSION } from '../../test/session';
import { ApiError, FetchHttpClient, sameSiteUrl } from './http-client';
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
    const renewed = { ...TEST_SESSION, accessToken: 'access-2' };
    fetchMock.mockImplementation((url, init) => {
      if (String(url).endsWith('/auth/refresh')) return Promise.resolve(json(200, renewed));
      const auth = (init?.headers as Record<string, string>).Authorization;
      return Promise.resolve(auth === 'Bearer access-2' ? json(200, 'ok') : json(401, EXPIRED));
    });

    await expect(Promise.all([client.get('/a'), client.get('/b')])).resolves.toEqual(['ok', 'ok']);
    const refreshCalls = fetchMock.mock.calls.filter(([u]) => String(u).endsWith('/refresh'));
    expect(refreshCalls).toHaveLength(1);
    expect(sessionStore.get()?.accessToken).toBe('access-2');
  });

  it('gets a new access token after a reload, before the first request', async () => {
    sessionStore.reload();
    expect(sessionStore.get()).toMatchObject({ accessToken: null, user: TEST_SESSION.user });
    fetchMock.mockImplementation((url) =>
      Promise.resolve(json(200, String(url).endsWith('/auth/refresh') ? TEST_SESSION : 'ok')),
    );
    await expect(Promise.all([client.get('/a'), client.get('/b')])).resolves.toEqual(['ok', 'ok']);
    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual([
      'http://api/auth/refresh',
      'http://api/a',
      'http://api/b',
    ]);
    expect(fetchMock.mock.calls[0][1]?.credentials).toBe('include');
  });

  it('never writes a token to browser storage', () => {
    const stored = JSON.stringify({ ...sessionStorage, ...localStorage });
    expect(stored).toContain('maria');
    expect(stored).not.toContain(TEST_SESSION.accessToken);
  });

  it('logs this tab out when another tab logged in with a different account', async () => {
    const other = { ...TEST_SESSION, user: { ...TEST_SESSION.user, id: 'usr-2' } };
    sessionStore.reload();
    fetchMock.mockResolvedValue(json(200, other));
    await expect(client.get('/a')).rejects.toMatchObject({ status: 401 });
    expect(sessionStore.get()).toBeNull();
  });

  it('calls the API on this computer by the same name as the page', () => {
    const api = 'http://localhost:8000/api/v1';
    expect(sameSiteUrl(api, 'localhost')).toBe(api);
    expect(sameSiteUrl(api, '127.0.0.1')).toBe('http://127.0.0.1:8000/api/v1');
    expect(sameSiteUrl('https://api.example.com/v1', 'localhost')).toBe(
      'https://api.example.com/v1',
    );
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
