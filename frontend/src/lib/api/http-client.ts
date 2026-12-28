import type { AuthSessionDto } from '../../dtos/auth.dto';
import { sessionStore } from './session';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';
const LOOPBACK = ['localhost', '127.0.0.1'];

/**
 * Browsers treat localhost and 127.0.0.1 as different sites and then hold back the refresh
 * cookie, so on this computer the API is called by the same name as the page.
 */
export function sameSiteUrl(apiUrl: string, pageHost: string): string {
  const url = new URL(apiUrl);
  if (LOOPBACK.includes(url.hostname) && LOOPBACK.includes(pageHost)) url.hostname = pageHost;
  return url.href.replace(/\/$/, '');
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string = 'UNKNOWN',
    /** Messages for single form fields, e.g. `{ email: 'This email already has an account.' }`. */
    readonly fields: Readonly<Record<string, string>> = {},
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export interface IHttpClient {
  get<TResponse>(path: string): Promise<TResponse>;
  post<TRequest, TResponse>(path: string, body: TRequest): Promise<TResponse>;
  delete(path: string): Promise<void>;
  download(path: string): Promise<Blob>;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const { error } = (await response.json()) as {
      error?: { code?: string; message?: string; details?: { fields?: Record<string, string> } };
    };
    if (error?.message) {
      return new ApiError(error.message, response.status, error.code, error.details?.fields);
    }
  } catch {
    // Not one of our JSON errors.
  }
  return new ApiError(`Something went wrong (${response.status}).`, response.status);
}

export class FetchHttpClient implements IHttpClient {
  private refreshing: Promise<boolean> | null = null;

  constructor(
    private readonly baseUrl: string = sameSiteUrl(API_BASE_URL, window.location.hostname),
  ) {}

  get<TResponse>(path: string): Promise<TResponse> {
    return this.request<TResponse>(path, { method: 'GET' });
  }

  post<TRequest, TResponse>(path: string, body: TRequest): Promise<TResponse> {
    return this.request<TResponse>(path, { method: 'POST', body: JSON.stringify(body) });
  }

  delete(path: string): Promise<void> {
    return this.request<void>(path, { method: 'DELETE' });
  }

  async download(path: string): Promise<Blob> {
    return (await this.sendWithSession(path, { method: 'GET' })).blob();
  }

  private async request<TResponse>(path: string, init: RequestInit): Promise<TResponse> {
    const response = await this.sendWithSession(path, init);
    return (response.status === 204 ? undefined : await response.json()) as TResponse;
  }

  private async sendWithSession(path: string, init: RequestInit): Promise<Response> {
    const isAuthPath = path.startsWith('/auth/');
    // After a reload the user is known, but the access token has to be fetched again.
    const isReloaded = sessionStore.get()?.accessToken === null;
    if (isReloaded && !isAuthPath && !(await this.refresh())) {
      throw new ApiError('Please log in again.', 401, 'SESSION_REVOKED');
    }

    const tokenUsed = sessionStore.get()?.accessToken;
    let response = await this.send(path, init, tokenUsed);

    // The access token is short-lived: renew it once and repeat the request.
    if (response.status === 401 && tokenUsed && !isAuthPath) {
      const alreadyRenewed = sessionStore.get()?.accessToken !== tokenUsed;
      if (alreadyRenewed || (await this.refresh())) {
        response = await this.send(path, init, sessionStore.get()?.accessToken);
      }
    }
    if (!response.ok) {
      throw await toApiError(response);
    }
    return response;
  }

  private async send(path: string, init: RequestInit, token?: string | null): Promise<Response> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (init.body) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;
    try {
      return await fetch(`${this.baseUrl}${path}`, {
        ...init,
        headers,
        credentials: 'include', // the refresh cookie
      });
    } catch {
      throw new ApiError('Cannot reach the server. Is the backend running?', 0, 'NETWORK');
    }
  }

  /** Renews the session once, however many requests are waiting for it. */
  private refresh(): Promise<boolean> {
    this.refreshing ??= this.doRefresh().finally(() => {
      this.refreshing = null;
    });
    return this.refreshing;
  }

  private async doRefresh(): Promise<boolean> {
    const userId = sessionStore.get()?.user.id;
    if (!userId) return false;
    const response = await this.send('/auth/refresh', { method: 'POST' });
    if (response.ok) {
      const renewed = (await response.json()) as AuthSessionDto;
      if (sessionStore.get() === null) return false; // logged out in the meantime
      // Tabs share the cookie: another tab may have logged in with a different account.
      const isSameUser = renewed.user.id === userId;
      sessionStore.set(isSameUser ? renewed : null);
      return isSameUser;
    }
    if (response.status === 401) {
      sessionStore.set(null);
    }
    return false;
  }
}

export const httpClient: IHttpClient = new FetchHttpClient();
